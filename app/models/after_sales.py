from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import (
    CancellationStatus,
    OrderStatus,
    RefundStatus,
    ReturnApprovalStatus,
    WarehouseInspectionStatus,
)


class CancellationRequest(Base):
    __tablename__ = "cancellation_requests"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True, nullable=False)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    order_status_at_request: Mapped[OrderStatus] = mapped_column(
        SAEnum(OrderStatus, native_enum=False),
        nullable=False,
    )
    crm_status: Mapped[CancellationStatus] = mapped_column(
        SAEnum(CancellationStatus, native_enum=False),
        default=CancellationStatus.SUBMITTED,
        nullable=False,
    )
    sales_decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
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


class ReturnRequest(Base):
    """Separates request approval, warehouse inspection, and finance refund per PRD CRM-06."""

    __tablename__ = "return_requests"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True, nullable=False)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True, nullable=False)
    request_status: Mapped[ReturnApprovalStatus] = mapped_column(
        SAEnum(ReturnApprovalStatus, native_enum=False),
        default=ReturnApprovalStatus.SUBMITTED,
        nullable=False,
    )
    warehouse_inspection_status: Mapped[WarehouseInspectionStatus] = mapped_column(
        SAEnum(WarehouseInspectionStatus, native_enum=False),
        default=WarehouseInspectionStatus.PENDING,
        nullable=False,
    )
    warehouse_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    refund_status: Mapped[RefundStatus] = mapped_column(
        SAEnum(RefundStatus, native_enum=False),
        default=RefundStatus.NOT_STARTED,
        nullable=False,
    )
    refund_note: Mapped[str | None] = mapped_column(Text, nullable=True)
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

    items: Mapped[list["ReturnItem"]] = relationship(
        "ReturnItem",
        back_populates="return_request",
        cascade="all, delete-orphan",
    )


class ReturnItem(Base):
    __tablename__ = "return_items"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    return_request_id: Mapped[int] = mapped_column(ForeignKey("return_requests.id"), index=True, nullable=False)
    order_item_id: Mapped[int] = mapped_column(ForeignKey("order_items.id"), index=True, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    evidence_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    category_policy_checked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    return_request: Mapped["ReturnRequest"] = relationship("ReturnRequest", back_populates="items")
