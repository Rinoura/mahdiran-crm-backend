from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import CreditCheckStatus, LeadOutcome


class LeadCreateRequest(BaseModel):
    customer_id: int
    case_id: int | None = None
    assigned_agent_id: int | None = None
    topic: str = Field(..., min_length=3, max_length=200)
    product_interest: str | None = None
    is_installment: bool = False
    credit_check_status: CreditCheckStatus = CreditCheckStatus.NOT_REQUIRED
    is_b2b_qualified: bool = False
    next_action: str = Field(..., min_length=3, max_length=255)
    notes: str | None = None


class LeadUpdateRequest(BaseModel):
    assigned_agent_id: int | None = None
    credit_check_status: CreditCheckStatus | None = None
    referred_to_b2b: bool | None = None
    next_action: str | None = None
    outcome: LeadOutcome | None = None
    notes: str | None = None


class LeadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    case_id: int | None
    customer_id: int
    assigned_agent_id: int | None
    topic: str
    product_interest: str | None
    is_installment: bool
    credit_check_status: CreditCheckStatus
    is_b2b_qualified: bool
    referred_to_b2b: bool
    next_action: str
    outcome: LeadOutcome
    notes: str | None
    created_at: datetime
    updated_at: datetime
