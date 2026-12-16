from pydantic import BaseModel

from app.models.enums import CaseCategory, CaseChannel, CaseStatus, Department


class OverdueCaseItem(BaseModel):
    case_id: int
    tracking_code: str
    category: CaseCategory
    status: CaseStatus
    current_department: Department
    assigned_agent_id: int | None
    sla_target_hours: float
    elapsed_working_hours: float


class BreakdownBucket(BaseModel):
    key: str
    count: int


class PerformanceReportOut(BaseModel):
    total_cases: int
    open_cases: int
    overdue_open_cases: int
    overdue_ratio: float
    closed_cases: int
    reopen_rate: float
    avg_first_response_working_hours: float | None
    avg_resolution_working_hours: float | None
    avg_customer_wait_minutes: float
    avg_department_wait_minutes: float
    by_category: list[BreakdownBucket]
    by_channel: list[BreakdownBucket]
