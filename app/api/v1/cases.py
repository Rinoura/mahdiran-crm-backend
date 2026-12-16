from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.case import Case, CaseInteraction, CaseReferral
from app.models.customer import CustomerProfile, Order
from app.models.enums import (
    CaseCategory,
    CaseStatus,
    Department,
    InteractionVisibility,
    UserRole,
)
from app.models.user import User
from app.schemas.case import (
    CaseAssignRequest,
    CaseCreateRequest,
    CaseDetailOut,
    CaseInteractionOut,
    CaseOut,
    CaseReferralOut,
    CaseStatusUpdateRequest,
    InteractionCreateRequest,
    ReferralCompleteRequest,
    ReferralCreateRequest,
)
from app.services.audit import write_audit_log
from app.services.case_service import (
    ROLE_TO_DEPARTMENT,
    add_interaction,
    create_case,
    ensure_case_access,
    refer_case,
    update_case_status,
)

router = APIRouter(prefix="/cases", tags=["Cases & Interactions (CRM-02, CRM-07, CRM-08)"])


@router.post("", response_model=CaseOut, status_code=status.HTTP_201_CREATED)
def open_case(
    payload: CaseCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Case:
    return create_case(db, payload, current_user)


@router.get("", response_model=list[CaseOut])
def list_cases(
    status_filter: CaseStatus | None = Query(default=None, alias="status"),
    category: CaseCategory | None = Query(default=None),
    department: Department | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Case]:
    stmt = select(Case).order_by(Case.created_at.desc())

    if current_user.role == UserRole.CUSTOMER:
        profile = db.scalar(select(CustomerProfile).where(CustomerProfile.user_id == current_user.id))
        if not profile:
            return []
        stmt = stmt.where(Case.customer_id == profile.id)
    elif current_user.role == UserRole.AGENT:
        stmt = stmt.where(
            (Case.assigned_agent_id == current_user.id)
            | (Case.assigned_agent_id.is_(None))
            | (Case.current_department == Department.CRM)
        )
    elif current_user.role not in (UserRole.SUPERVISOR, UserRole.ADMIN):
        dept = current_user.department or ROLE_TO_DEPARTMENT.get(current_user.role)
        stmt = stmt.where(Case.current_department == dept)

    if status_filter:
        stmt = stmt.where(Case.status == status_filter)
    if category:
        stmt = stmt.where(Case.category == category)
    if department:
        stmt = stmt.where(Case.current_department == department)

    return list(db.scalars(stmt).all())


@router.get("/{case_id}", response_model=CaseDetailOut)
def get_case_detail(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CaseDetailOut:
    case = db.scalar(
        select(Case)
        .options(selectinload(Case.interactions), selectinload(Case.referrals))
        .where(Case.id == case_id)
    )
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    ensure_case_access(db, case, current_user)

    # PRD CRM-02 & CRM-10: Strip internal notes & internal referrals for customer view
    if current_user.role == UserRole.CUSTOMER:
        visible_interactions = [
            i for i in case.interactions if i.visibility == InteractionVisibility.PUBLIC_CUSTOMER
        ]
        visible_referrals: list[CaseReferral] = []
    else:
        visible_interactions = case.interactions
        visible_referrals = case.referrals

    last_shipment_event = None
    if case.order_id:
        order = db.get(Order, case.order_id)
        if order:
            last_shipment_event = order.last_shipment_event

    data = CaseOut.model_validate(case).model_dump()
    return CaseDetailOut(
        **data,
        interactions=[CaseInteractionOut.model_validate(i) for i in visible_interactions],
        referrals=[CaseReferralOut.model_validate(r) for r in visible_referrals],
        last_shipment_event=last_shipment_event,
    )


@router.post("/{case_id}/interactions", response_model=CaseInteractionOut, status_code=status.HTTP_201_CREATED)
def post_interaction(
    case_id: int,
    payload: InteractionCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CaseInteraction:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return add_interaction(db, case, payload, current_user)


@router.patch("/{case_id}/assign", response_model=CaseOut)
def assign_case(
    case_id: int,
    payload: CaseAssignRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERVISOR, UserRole.ADMIN)),
) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    agent = db.get(User, payload.assigned_agent_id)
    if not agent or agent.role not in (UserRole.AGENT, UserRole.SUPERVISOR):
        raise HTTPException(status_code=400, detail="Target user must be an active CRM agent or supervisor")

    old_agent = str(case.assigned_agent_id)
    case.assigned_agent_id = agent.id
    if case.status == CaseStatus.NEW:
        case.status = CaseStatus.TRIAGED
    if payload.next_action:
        case.next_action = payload.next_action

    write_audit_log(
        db,
        actor_id=current_user.id,
        entity_type="case",
        entity_id=case.id,
        action="agent_assigned",
        old_value=old_agent,
        new_value=str(agent.id),
    )
    db.commit()
    db.refresh(case)
    return case


@router.patch("/{case_id}/status", response_model=CaseOut)
def change_status(
    case_id: int,
    payload: CaseStatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Case:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return update_case_status(db, case, payload, current_user)


@router.post("/{case_id}/referrals", response_model=CaseReferralOut, status_code=status.HTTP_201_CREATED)
def create_referral(
    case_id: int,
    payload: ReferralCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CaseReferral:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return refer_case(db, case, payload, current_user)


@router.patch("/{case_id}/referrals/{referral_id}/complete", response_model=CaseReferralOut)
def complete_referral(
    case_id: int,
    referral_id: int,
    payload: ReferralCompleteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CaseReferral:
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    ensure_case_access(db, case, current_user)

    referral = db.get(CaseReferral, referral_id)
    if not referral or referral.case_id != case.id:
        raise HTTPException(status_code=404, detail="Referral not found for this case")

    now = datetime.now(timezone.utc)
    started = referral.wait_started_at
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    waited_minutes = max(0, int((now - started).total_seconds() // 60))

    referral.outcome = payload.outcome
    referral.completed_at = now
    case.department_wait_minutes += waited_minutes
    case.current_department = Department.CRM
    case.status = CaseStatus.IN_PROGRESS

    write_audit_log(
        db,
        actor_id=current_user.id,
        entity_type="case_referral",
        entity_id=referral.id,
        action="referral_completed",
        new_value=payload.outcome,
    )
    db.commit()
    db.refresh(referral)
    return referral
