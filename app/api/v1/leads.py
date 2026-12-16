from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.models.customer import CustomerProfile
from app.models.enums import LeadOutcome, UserRole
from app.models.lead import SalesLead
from app.models.user import User
from app.schemas.lead import LeadCreateRequest, LeadOut, LeadUpdateRequest
from app.services.audit import write_audit_log

router = APIRouter(prefix="/leads", tags=["Pre-Sales & Leads (CRM-03)"])

LEAD_ROLES = (UserRole.AGENT, UserRole.SUPERVISOR, UserRole.SALES, UserRole.ADMIN)


@router.post("", response_model=LeadOut, status_code=status.HTTP_201_CREATED)
def create_lead(
    payload: LeadCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*LEAD_ROLES)),
) -> SalesLead:
    customer = db.get(CustomerProfile, payload.customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer profile not found")

    lead = SalesLead(
        case_id=payload.case_id,
        customer_id=payload.customer_id,
        assigned_agent_id=payload.assigned_agent_id or current_user.id,
        topic=payload.topic,
        product_interest=payload.product_interest,
        is_installment=payload.is_installment,
        credit_check_status=payload.credit_check_status,
        is_b2b_qualified=payload.is_b2b_qualified,
        referred_to_b2b=payload.is_b2b_qualified,
        outcome=LeadOutcome.REFERRED_B2B if payload.is_b2b_qualified else LeadOutcome.OPEN,
        next_action=payload.next_action,
        notes=payload.notes,
    )
    db.add(lead)
    db.flush()

    write_audit_log(
        db,
        actor_id=current_user.id,
        entity_type="sales_lead",
        entity_id=lead.id,
        action="lead_created",
        new_value=f"topic={lead.topic}, installment={lead.is_installment}",
    )
    db.commit()
    db.refresh(lead)
    return lead


@router.get("", response_model=list[LeadOut])
def list_leads(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*LEAD_ROLES)),
) -> list[SalesLead]:
    return list(db.scalars(select(SalesLead).order_by(SalesLead.created_at.desc())).all())


@router.patch("/{lead_id}", response_model=LeadOut)
def update_lead(
    lead_id: int,
    payload: LeadUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*LEAD_ROLES)),
) -> SalesLead:
    lead = db.get(SalesLead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Sales lead not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(lead, field, value)

    if payload.referred_to_b2b:
        lead.outcome = LeadOutcome.REFERRED_B2B

    write_audit_log(
        db,
        actor_id=current_user.id,
        entity_type="sales_lead",
        entity_id=lead.id,
        action="lead_updated",
        new_value=lead.outcome.value,
    )
    db.commit()
    db.refresh(lead)
    return lead
