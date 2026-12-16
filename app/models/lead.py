from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum as SAEnum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.enums import CreditCheckStatus, LeadOutcome


class SalesLead(Base):
    __tablename__ = "sales_leads"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    case_id: Mapped[int | None] = mapped_column(ForeignKey("cases.id"), index=True, nullable=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer_profiles.id"), index=True, nullable=False)
    assigned_agent_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)

    topic: Mapped[str] = mapped_column(String(200), nullable=False)
    product_interest: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_installment: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Read-only reference synced from external credit authority (CRM does not approve credit directly)
    credit_check_status: Mapped[CreditCheckStatus] = mapped_column(
        SAEnum(CreditCheckStatus, native_enum=False),
        default=CreditCheckStatus.NOT_REQUIRED,
        nullable=False,
    )
    is_b2b_qualified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    referred_to_b2b: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    next_action: Mapped[str] = mapped_column(String(255), nullable=False)
    outcome: Mapped[LeadOutcome] = mapped_column(
        SAEnum(LeadOutcome, native_enum=False),
        default=LeadOutcome.OPEN,
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
