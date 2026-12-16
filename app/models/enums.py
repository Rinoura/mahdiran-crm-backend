from enum import Enum


class UserRole(str, Enum):
    CUSTOMER = "customer"
    AGENT = "agent"
    SUPERVISOR = "supervisor"
    SALES = "sales"
    WAREHOUSE = "warehouse"
    LOGISTICS = "logistics"
    FINANCE = "finance"
    ADMIN = "admin"


class Department(str, Enum):
    CRM = "crm"
    SALES = "sales"
    B2B_SALES = "b2b_sales"
    WAREHOUSE = "warehouse"
    LOGISTICS = "logistics"
    FINANCE = "finance"


class CaseChannel(str, Enum):
    WEB = "web"
    PHONE = "phone"


class CaseCategory(str, Enum):
    PRESALE_INQUIRY = "presale_inquiry"
    ORDER_TRACKING = "order_tracking"
    CANCELLATION = "cancellation"
    RETURN_REQUEST = "return_request"
    DELIVERY_COMPLAINT = "delivery_complaint"
    OTHER = "other"


class CasePriority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class CaseStatus(str, Enum):
    NEW = "new"
    TRIAGED = "triaged"
    IN_PROGRESS = "in_progress"
    WAITING_CUSTOMER = "waiting_customer"
    WAITING_DEPARTMENT = "waiting_department"
    RESOLVED = "resolved"
    CLOSED = "closed"
    REOPENED = "reopened"


class InteractionVisibility(str, Enum):
    PUBLIC_CUSTOMER = "public_customer"
    INTERNAL_NOTE = "internal_note"


class InteractionType(str, Enum):
    MESSAGE = "message"
    CALL_LOG = "call_log"
    STATUS_UPDATE = "status_update"
    REOPEN_REASON = "reopen_reason"


class OrderStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PACKED = "packed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class PaymentType(str, Enum):
    CASH = "cash"
    INSTALLMENT = "installment"


class LeadOutcome(str, Enum):
    OPEN = "open"
    CONVERTED = "converted"
    LOST = "lost"
    REFERRED_B2B = "referred_b2b"


class CreditCheckStatus(str, Enum):
    NOT_REQUIRED = "not_required"
    PENDING_EXTERNAL = "pending_external"
    APPROVED = "approved"
    REJECTED = "rejected"


class CancellationStatus(str, Enum):
    SUBMITTED = "submitted"
    UNDER_REVIEW_SHIPPED = "under_review_shipped"
    APPROVED_BY_SALES = "approved_by_sales"
    REJECTED_BY_SALES = "rejected_by_sales"


class ReturnApprovalStatus(str, Enum):
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"


class WarehouseInspectionStatus(str, Enum):
    PENDING = "pending"
    RECEIVED = "received"
    INSPECTED_PASSED = "inspected_passed"
    INSPECTED_FAILED = "inspected_failed"


class RefundStatus(str, Enum):
    NOT_STARTED = "not_started"
    PENDING_FINANCE = "pending_finance"
    REFUNDED_CASH = "refunded_cash"
    REFUNDED_INSTALLMENT = "refunded_installment"
    REJECTED = "rejected"
