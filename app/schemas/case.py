from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    CaseCategory,
    CaseChannel,
    CasePriority,
    CaseStatus,
    Department,
    InteractionType,
    InteractionVisibility,
)


class CaseCreateRequest(BaseModel):
    customer_id: int | None = None
    order_id: int | None = None
    channel: CaseChannel = CaseChannel.WEB
    category: CaseCategory
    priority: CasePriority = CasePriority.NORMAL
    subject: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=5)
    next_action: str | None = None


class CaseAssignRequest(BaseModel):
    assigned_agent_id: int
    next_action: str | None = None


class CaseStatusUpdateRequest(BaseModel):
    status: CaseStatus
    resolution_summary: str | None = None
    next_action: str | None = None
    reopen_reason: str | None = None
    customer_wait_minutes_delta: int = Field(default=0, ge=0)
    department_wait_minutes_delta: int = Field(default=0, ge=0)


class InteractionCreateRequest(BaseModel):
    visibility: InteractionVisibility = InteractionVisibility.PUBLIC_CUSTOMER
    interaction_type: InteractionType = InteractionType.MESSAGE
    body: str = Field(..., min_length=1)


class ReferralCreateRequest(BaseModel):
    to_department: Department
    target_user_id: int | None = None
    reason: str = Field(..., min_length=3, max_length=255)
    task_summary: str = Field(..., min_length=3)
    next_action: str | None = None


class ReferralCompleteRequest(BaseModel):
    outcome: str = Field(..., min_length=3)


class CaseInteractionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    case_id: int
    author_id: int
    visibility: InteractionVisibility
    interaction_type: InteractionType
    body: str
    created_at: datetime


class CaseReferralOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    case_id: int
    from_department: Department
    to_department: Department
    referred_by_id: int
    target_user_id: int | None
    reason: str
    task_summary: str
    outcome: str | None
    wait_started_at: datetime
    completed_at: datetime | None


class CaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tracking_code: str
    customer_id: int
    order_id: int | None
    assigned_agent_id: int | None
    channel: CaseChannel
    category: CaseCategory
    priority: CasePriority
    status: CaseStatus
    current_department: Department
    subject: str
    description: str
    next_action: str | None
    next_action_due_at: datetime | None
    resolution_summary: str | None
    sla_target_hours: float
    first_response_at: datetime | None
    resolved_at: datetime | None
    closed_at: datetime | None
    reopen_count: int
    customer_wait_minutes: int
    department_wait_minutes: int
    created_at: datetime
    updated_at: datetime


class CaseDetailOut(CaseOut):
    interactions: list[CaseInteractionOut] = []
    referrals: list[CaseReferralOut] = []
    last_shipment_event: str | None = None
