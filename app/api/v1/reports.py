from collections import Counter
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.models.case import Case
from app.models.enums import CaseStatus, UserRole
from app.models.user import User
from app.schemas.report import BreakdownBucket, OverdueCaseItem, PerformanceReportOut
from app.services.sla import calculate_working_hours

router = APIRouter(prefix="/reports", tags=["Supervisor SLA & Reports (CRM-09)"])

CLOSED_STATUSES = {CaseStatus.RESOLVED, CaseStatus.CLOSED}


@router.get("/overdue", response_model=list[OverdueCaseItem])
def list_overdue_cases(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.SUPERVISOR, UserRole.ADMIN)),
) -> list[OverdueCaseItem]:
    now = datetime.now(timezone.utc)
    open_cases = list(
        db.scalars(select(Case).where(Case.status.notin_(CLOSED_STATUSES))).all()
    )

    overdue: list[OverdueCaseItem] = []
    for c in open_cases:
        elapsed = calculate_working_hours(c.created_at, now)
        if elapsed > c.sla_target_hours:
            overdue.append(
                OverdueCaseItem(
                    case_id=c.id,
                    tracking_code=c.tracking_code,
                    category=c.category,
                    status=c.status,
                    current_department=c.current_department,
                    assigned_agent_id=c.assigned_agent_id,
                    sla_target_hours=c.sla_target_hours,
                    elapsed_working_hours=elapsed,
                )
            )
    return overdue


@router.get("/summary", response_model=PerformanceReportOut)
def get_performance_summary(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.SUPERVISOR, UserRole.ADMIN)),
) -> PerformanceReportOut:
    now = datetime.now(timezone.utc)
    cases = list(db.scalars(select(Case)).all())
    total = len(cases)

    open_cases = [c for c in cases if c.status not in CLOSED_STATUSES]
    closed_cases = [c for c in cases if c.status == CaseStatus.CLOSED]

    overdue_open = sum(
        1 for c in open_cases if calculate_working_hours(c.created_at, now) > c.sla_target_hours
    )
    overdue_ratio = round(overdue_open / len(open_cases), 3) if open_cases else 0.0

    reopened_any = sum(1 for c in cases if c.reopen_count > 0)
    reopen_rate = round(reopened_any / len(closed_cases), 3) if closed_cases else 0.0

    first_responses = [
        calculate_working_hours(c.created_at, c.first_response_at)
        for c in cases
        if c.first_response_at is not None
    ]
    resolutions = [
        calculate_working_hours(c.created_at, c.resolved_at)
        for c in cases
        if c.resolved_at is not None
    ]

    cat_counts = Counter(c.category.value for c in cases)
    chan_counts = Counter(c.channel.value for c in cases)

    return PerformanceReportOut(
        total_cases=total,
        open_cases=len(open_cases),
        overdue_open_cases=overdue_open,
        overdue_ratio=overdue_ratio,
        closed_cases=len(closed_cases),
        reopen_rate=reopen_rate,
        avg_first_response_working_hours=(
            round(sum(first_responses) / len(first_responses), 2) if first_responses else None
        ),
        avg_resolution_working_hours=(
            round(sum(resolutions) / len(resolutions), 2) if resolutions else None
        ),
        avg_customer_wait_minutes=round(
            sum(c.customer_wait_minutes for c in cases) / total, 1
        ) if total else 0.0,
        avg_department_wait_minutes=round(
            sum(c.department_wait_minutes for c in cases) / total, 1
        ) if total else 0.0,
        by_category=[BreakdownBucket(key=k, count=v) for k, v in cat_counts.items()],
        by_channel=[BreakdownBucket(key=k, count=v) for k, v in chan_counts.items()],
    )
