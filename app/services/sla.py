from datetime import datetime, timedelta, timezone

# Standard Iranian business hours (Python weekday: Mon=0 .. Thu=3, Fri=4, Sat=5, Sun=6)
WORK_SCHEDULE: dict[int, tuple[int, int]] = {
    5: (9, 17),  # Saturday
    6: (9, 17),  # Sunday
    0: (9, 17),  # Monday
    1: (9, 17),  # Tuesday
    2: (9, 17),  # Wednesday
    3: (9, 13),  # Thursday (half day)
}


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def calculate_working_hours(start: datetime, end: datetime) -> float:
    """Calculate elapsed working hours between two timestamps based on WORK_SCHEDULE."""
    start_utc = _ensure_utc(start)
    end_utc = _ensure_utc(end)
    if end_utc <= start_utc:
        return 0.0

    total_seconds = 0.0
    cursor = start_utc.replace(hour=0, minute=0, second=0, microsecond=0)
    last_day = end_utc.replace(hour=0, minute=0, second=0, microsecond=0)

    while cursor <= last_day:
        hours = WORK_SCHEDULE.get(cursor.weekday())
        if hours:
            day_start = cursor.replace(hour=hours[0])
            day_end = cursor.replace(hour=hours[1])
            window_start = max(start_utc, day_start)
            window_end = min(end_utc, day_end)
            if window_end > window_start:
                total_seconds += (window_end - window_start).total_seconds()
        cursor += timedelta(days=1)

    return round(total_seconds / 3600.0, 2)
