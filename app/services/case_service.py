import secrets
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.case import Case, CaseInteraction, CaseReferral
from app.models.customer import CustomerProfile, Order
from app.models.enums import (
    CasePriority,
    CaseStatus,
    Department,
    InteractionType,
    InteractionVisibility,
    UserRole,
)
from app.models.user import User
from app.schemas.case import (
    CaseCreateRequest,
    CaseStatusUpdateRequest,
    InteractionCreateRequest,
    ReferralCreateRequest,
)
from app.services.audit import write_audit_log

SLA_HOURS_BY_PRIORITY: dict[CasePriority, float] = {
    CasePriority.URGENT: 2.0,
    CasePriority.HIGH: 4.0,
    CasePriority.NORMAL: 8.0,
    CasePriority.LOW: 16.0,
}

ROLE_TO_DEPARTMENT: dict[UserRole, Department] = {
    UserRole.AGENT: Department.CRM,
    UserRole.SUPERVISOR: Department.CRM,
    UserRole.SALES: Department.SALES,
    UserRole.WAREHOUSE: Department.WAREHOUSE,
    UserRole.LOGISTICS: Department.LOGISTICS,
    UserRole.FINANCE: Department.FINANCE,
}


def _generate_tracking_code(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    for _ in range(10):
        code = f"MH-{year}-{secrets.token_hex(3).upper()}"
        exists = db.scalar(select(Case.id).where(Case.tracking_code == code))
        if not exists:
            return code
    raise HTTPException(status_code=500, detail="Could not allocate unique tracking code")


def ensure_case_access(db: Session, case: Case, user: User) -> None:
    if user.role in (UserRole.ADMIN, UserRole.SUPERVISOR):
        return

    if user.role == UserRole.CUSTOMER:
        profile = db.scalar(select(CustomerProfile).where(CustomerProfile.user_id == user.id))
        if not profile or case.customer_id != profile.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this case")
        return

    if user.role == UserRole.AGENT:
        if (
            case.assigned_agent_id == user.id
            or case.assigned_agent_id is None
            or case.current_department == Department.CRM
        ):
            return
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Case is outside your queue scope")

    user_dept = user.department or ROLE_TO_DEPARTMENT.get(user.role)
    if user_dept and case.current_department == user_dept:
        return

    has_referral = db.scalar(
        select(CaseReferral.id).where(
            CaseReferral.case_id == case.id,
            CaseReferral.to_department == user_dept,
        )
    )
    if has_referral:
        return

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Case is outside your department scope")


def create_case(db: Session, payload: CaseCreateRequest, current_user: User) -> Case:
    if current_user.role == UserRole.CUSTOMER:
        profile = db.scalar(select(CustomerProfile).where(CustomerProfile.user_id == current_user.id))
        if not profile:
            raise HTTPException(status_code=400, detail="Customer profile not found for current user")
        customer_id = profile.id
    else:
        if not payload.customer_id:
            raise HTTPException(status_code=422, detail="customer_id is required when staff creates a case")
        profile = db.get(CustomerProfile, payload.customer_id)
        if not profile:
            raise HTTPException(status_code=404, detail="Customer profile not found")
        customer_id = profile.id

    if payload.order_id is not None:
        order = db.get(Order, payload.order_id)
        if not order:
            raise HTTPException(status_code=404, detail="Referenced order not found")
        if order.customer_id != customer_id:
            raise HTTPException(status_code=400, detail="Order does not belong to the specified customer")

    settings = get_settings()
    sla_hours = SLA_HOURS_BY_PRIORITY.get(payload.priority, settings.default_sla_hours)

    case = Case(
        tracking_code=_generate_tracking_code(db),
        customer_id=customer_id,
        order_id=payload.order_id,
        created_by_id=current_user.id,
        assigned_agent_id=current_user.id if current_user.role == UserRole.AGENT else None,
        channel=payload.channel,
        category=payload.category,
        priority=payload.priority,
        status=CaseStatus.TRIAGED if current_user.role == UserRole.AGENT else CaseStatus.NEW,
        current_department=Department.CRM,
        subject=payload.subject,
        description=payload.description,
        next_action=payload.next_action,
        sla_target_hours=sla_hours,
    )
    db.add(case)
    db.flush()

    write_audit_log(
        db,
        actor_id=current_user.id,
        entity_type="case",
        entity_id=case.id,
        action="case_created",
        new_value=f"tracking_code={case.tracking_code}, status={case.status.value}",
    )
    db.commit()
    db.refresh(case)
    return case


def add_interaction(
    db: Session,
    case: Case,
    payload: InteractionCreateRequest,
    current_user: User,
) -> CaseInteraction:
    ensure_case_access(db, case, current_user)

    if current_user.role == UserRole.CUSTOMER and payload.visibility == InteractionVisibility.INTERNAL_NOTE:
        raise HTTPException(status_code=403, detail="Customers cannot create internal notes")

    interaction = CaseInteraction(
        case_id=case.id,
        author_id=current_user.id,
        visibility=payload.visibility,
        interaction_type=payload.interaction_type,
        body=payload.body,
    )
    db.add(interaction)

    # Record first human agent response timestamp for SLA reporting
    if (
        current_user.role != UserRole.CUSTOMER
        and payload.visibility == InteractionVisibility.PUBLIC_CUSTOMER
        and case.first_response_at is None
    ):
        case.first_response_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(interaction)
    return interaction


def update_case_status(
    db: Session,
    case: Case,
    payload: CaseStatusUpdateRequest,
    current_user: User,
) -> Case:
    ensure_case_access(db, case, current_user)
    if current_user.role == UserRole.CUSTOMER:
        raise HTTPException(status_code=403, detail="Customers cannot change case status directly")

    old_status = case.status
    now = datetime.now(timezone.utc)

    if payload.status == CaseStatus.REOPENED:
        if old_status not in (CaseStatus.RESOLVED, CaseStatus.CLOSED):
            raise HTTPException(status_code=400, detail="Only resolved or closed cases can be reopened")
        if not payload.reopen_reason:
            raise HTTPException(status_code=422, detail="reopen_reason is mandatory when reopening a case")
        case.reopen_count += 1
        db.add(
            CaseInteraction(
                case_id=case.id,
                author_id=current_user.id,
                visibility=InteractionVisibility.INTERNAL_NOTE,
                interaction_type=InteractionType.REOPEN_REASON,
                body=payload.reopen_reason,
            )
        )

    if payload.status == CaseStatus.RESOLVED and case.resolved_at is None:
        case.resolved_at = now
    if payload.status == CaseStatus.CLOSED:
        case.closed_at = now

    case.status = payload.status
    if payload.resolution_summary is not None:
        case.resolution_summary = payload.resolution_summary
    if payload.next_action is not None:
        case.next_action = payload.next_action
    case.customer_wait_minutes += payload.customer_wait_minutes_delta
    case.department_wait_minutes += payload.department_wait_minutes_delta

    write_audit_log(
        db,
        actor_id=current_user.id,
        entity_type="case",
        entity_id=case.id,
        action="status_changed",
        old_value=old_status.value,
        new_value=payload.status.value,
    )
    db.commit()
    db.refresh(case)
    return case


def refer_case(
    db: Session,
    case: Case,
    payload: ReferralCreateRequest,
    current_user: User,
) -> CaseReferral:
    ensure_case_access(db, case, current_user)
    if current_user.role == UserRole.CUSTOMER:
        raise HTTPException(status_code=403, detail="Customers cannot refer cases")

    from_dept = case.current_department
    referral = CaseReferral(
        case_id=case.id,
        from_department=from_dept,
        to_department=payload.to_department,
        referred_by_id=current_user.id,
        target_user_id=payload.target_user_id,
        reason=payload.reason,
        task_summary=payload.task_summary,
    )
    db.add(referral)

    case.current_department = payload.to_department
    case.status = CaseStatus.WAITING_DEPARTMENT
    if payload.next_action:
        case.next_action = payload.next_action

    write_audit_log(
        db,
        actor_id=current_user.id,
        entity_type="case",
        entity_id=case.id,
        action="department_referred",
        old_value=from_dept.value,
        new_value=f"{payload.to_department.value}: {payload.reason}",
    )
    db.commit()
    db.refresh(referral)
    return referral
