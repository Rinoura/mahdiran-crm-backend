import secrets
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import require_roles
from app.models.case import Case
from app.models.customer import CustomerProfile, Order
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.customer import (
    CustomerCreateRequest,
    CustomerDossierOut,
    CustomerProfileOut,
    OrderOut,
)

router = APIRouter(prefix="/customers", tags=["Customers (CRM-01)"])

STAFF_ROLES = (
    UserRole.AGENT,
    UserRole.SUPERVISOR,
    UserRole.SALES,
    UserRole.WAREHOUSE,
    UserRole.LOGISTICS,
    UserRole.FINANCE,
    UserRole.ADMIN,
)


@router.post("", response_model=CustomerProfileOut, status_code=status.HTTP_201_CREATED)
def create_phone_customer(
    payload: CustomerCreateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.AGENT, UserRole.SUPERVISOR, UserRole.ADMIN)),
) -> CustomerProfile:
    # Flag ambiguous duplicate phone numbers for human verification (CRM-01)
    existing_same_phone = db.scalars(
        select(CustomerProfile).where(CustomerProfile.phone == payload.phone)
    ).all()

    profile = CustomerProfile(
        customer_code=f"CUS-{secrets.token_hex(3).upper()}",
        full_name=payload.full_name,
        phone=payload.phone,
        email=payload.email,
        is_b2b=payload.is_b2b,
        company_name=payload.company_name,
        needs_identity_verification=len(existing_same_phone) > 0,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@router.get("/lookup", response_model=list[CustomerDossierOut])
def lookup_customer(
    phone: str | None = Query(default=None),
    order_number: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*STAFF_ROLES)),
) -> list[CustomerDossierOut]:
    if not phone and not order_number:
        raise HTTPException(status_code=422, detail="Provide phone or order_number to search")

    profiles: list[CustomerProfile] = []
    if order_number:
        order = db.scalar(
            select(Order)
            .options(selectinload(Order.customer))
            .where(Order.order_number == order_number)
        )
        if order:
            profiles = [order.customer]
    elif phone:
        profiles = list(
            db.scalars(select(CustomerProfile).where(CustomerProfile.phone == phone)).all()
        )

    ambiguous = len(profiles) > 1
    results: list[CustomerDossierOut] = []
    for p in profiles:
        orders = list(
            db.scalars(
                select(Order)
                .options(selectinload(Order.items))
                .where(Order.customer_id == p.id)
                .order_by(Order.created_at.desc())
            ).all()
        )
        case_ids = list(
            db.scalars(
                select(Case.id)
                .where(Case.customer_id == p.id)
                .order_by(Case.created_at.desc())
                .limit(10)
            ).all()
        )
        results.append(
            CustomerDossierOut(
                customer=CustomerProfileOut.model_validate(p),
                orders=[OrderOut.model_validate(o) for o in orders],
                recent_case_ids=case_ids,
                requires_human_confirmation=ambiguous or p.needs_identity_verification,
            )
        )
    return results
