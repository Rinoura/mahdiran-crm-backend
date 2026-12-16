from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import OrderStatus, PaymentType


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    product_name: str
    category_group: str
    quantity: int
    unit_price: int
    return_eligible: bool


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_number: str
    customer_id: int
    status: OrderStatus
    payment_type: PaymentType
    total_amount: int
    last_shipment_event: str | None
    last_shipment_event_at: datetime | None
    created_at: datetime
    items: list[OrderItemOut] = []


class CustomerCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=10, max_length=20)
    email: EmailStr | None = None
    is_b2b: bool = False
    company_name: str | None = None


class CustomerProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    customer_code: str
    full_name: str
    phone: str
    email: str | None
    is_b2b: bool
    company_name: str | None
    needs_identity_verification: bool
    created_at: datetime


class CustomerDossierOut(BaseModel):
    customer: CustomerProfileOut
    orders: list[OrderOut]
    recent_case_ids: list[int]
    requires_human_confirmation: bool = False
