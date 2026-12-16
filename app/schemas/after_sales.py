from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    CancellationStatus,
    OrderStatus,
    RefundStatus,
    ReturnApprovalStatus,
    WarehouseInspectionStatus,
)


class CancellationCreateRequest(BaseModel):
    case_id: int
    order_id: int
    reason: str = Field(..., min_length=5)


class CancellationDecisionRequest(BaseModel):
    approved: bool
    sales_decision_note: str = Field(..., min_length=3)


class CancellationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    case_id: int
    order_id: int
    reason: str
    order_status_at_request: OrderStatus
    crm_status: CancellationStatus
    sales_decision_note: str | None
    decided_by_id: int | None
    created_at: datetime
    updated_at: datetime


class ReturnItemCreate(BaseModel):
    order_item_id: int
    quantity: int = Field(..., ge=1)
    reason: str = Field(..., min_length=3, max_length=255)
    evidence_ref: str | None = None
    category_policy_checked: bool = False


class ReturnCreateRequest(BaseModel):
    case_id: int
    order_id: int
    items: list[ReturnItemCreate] = Field(..., min_length=1)


class ReturnApprovalUpdate(BaseModel):
    request_status: ReturnApprovalStatus


class WarehouseInspectionUpdate(BaseModel):
    warehouse_inspection_status: WarehouseInspectionStatus
    warehouse_note: str | None = None


class RefundStatusUpdate(BaseModel):
    refund_status: RefundStatus
    refund_note: str | None = None


class ReturnItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_item_id: int
    quantity: int
    reason: str
    evidence_ref: str | None
    category_policy_checked: bool


class ReturnOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    case_id: int
    order_id: int
    request_status: ReturnApprovalStatus
    warehouse_inspection_status: WarehouseInspectionStatus
    warehouse_note: str | None
    refund_status: RefundStatus
    refund_note: str | None
    created_at: datetime
    updated_at: datetime
    items: list[ReturnItemOut] = []
