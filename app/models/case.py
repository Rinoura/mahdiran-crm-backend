from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum as SAEnum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import (
    CaseCategory,
    CaseChannel,
    CasePriority,
    CaseStatus,
    Department,
    InteractionType,
    InteractionVisibility,
)


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    tracking_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer_profiles.id"), index=True, nullable=False)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), index=True, nullable=True)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    assigned_agent_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)

    channel: Mapped[CaseChannel] = mapped_column(SAEnum(CaseChannel, native_enum=False), nullable=False)
    category: Mapped[CaseCategory] = mapped_column(SAEnum(CaseCategory, native_enum=False), nullable=False)
    priority: Mapped[CasePriority] = mapped_column(
        SAEnum(CasePriority, native_enum=False),
        default=CasePriority.NORMAL,
        nullable=False,
    )
    status: Mapped[CaseStatus] = mapped_column(
        SAEnum(CaseStatus, native_enum=False),
        default=CaseStatus.NEW,
        index=True,
        nullable=False,
    )
    current_department: Mapped[Department] = mapped_column(
        SAEnum(Department, native_enum=False),
        default=Department.CRM,
        index=True,
        nullable=False,
    )

    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    next_action: Mapped[str | None] = mapped_column(String(255), nullable=True)
    next_action_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    sla_target_hours: Mapped[float] = mapped_column(Float, default=8.0, nullable=False)
    first_response_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reopen_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    customer_wait_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    department_wait_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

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

    interactions: Mapped[list["CaseInteraction"]] = relationship(
        "CaseInteraction",
        back_populates="case",
        cascade="all, delete-orphan",
        order_by="CaseInteraction.created_at",
    )
    referrals: Mapped[list["CaseReferral"]] = relationship(
        "CaseReferral",
        back_populates="case",
        cascade="all, delete-orphan",
        order_by="CaseReferral.wait_started_at",
    )
class CaseInteraction(Base):
    __tablename__ = "case_interactions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True, nullable=False)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    visibility: Mapped[InteractionVisibility] = mapped_column(
        SAEnum(InteractionVisibility, native_enum=False),
        nullable=False,
    )
    interaction_type: Mapped[InteractionType] = mapped_column(
        SAEnum(InteractionType, native_enum=False),
        default=InteractionType.MESSAGE,
        nullable=False,
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    case: Mapped["Case"] = relationship("Case", back_populates="interactions")


class CaseReferral(Base):
    __tablename__ = "case_referrals"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True, nullable=False)
    from_department: Mapped[Department] = mapped_column(SAEnum(Department, native_enum=False), nullable=False)
    to_department: Mapped[Department] = mapped_column(SAEnum(Department, native_enum=False), nullable=False)
    referred_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    target_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    task_summary: Mapped[str] = mapped_column(Text, nullable=False)
    outcome: Mapped[str | None] = mapped_column(Text, nullable=True)
    wait_started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    case: Mapped["Case"] = relationship("Case", back_populates="referrals")
