from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Iterable, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import InstitutionalHoliday, InstitutionSettings


def get_working_days_config(db: Session) -> list[int]:
    settings = db.execute(select(InstitutionSettings).limit(1)).scalar_one_or_none()
    if settings and settings.working_days:
        return [int(d) for d in settings.working_days]
    return [0, 1, 2, 3, 4]  # Monday to Friday


def get_holiday_dates(db: Session, start_date: Optional[date] = None) -> set[date]:
    stmt = select(InstitutionalHoliday.holiday_date)
    if start_date:
        stmt = stmt.where(InstitutionalHoliday.holiday_date >= start_date)
    return set(db.execute(stmt).scalars().all())


def is_working_day(
    target_date: date,
    working_days: Iterable[int],
    holidays: set[date],
) -> bool:
    return target_date.weekday() in working_days and target_date not in holidays


def add_working_days(
    start_dt: datetime | date,
    days_to_add: int,
    db: Session,
) -> date:
    """Compute a target date adding N institutional working days."""
    current = start_dt.date() if isinstance(start_dt, datetime) else start_dt
    if days_to_add <= 0:
        return current

    working_days = set(get_working_days_config(db))
    holidays = get_holiday_dates(db, current)

    added = 0
    while added < days_to_add:
        current += timedelta(days=1)
        if is_working_day(current, working_days, holidays):
            added += 1
    return current


def working_day_deadline_datetime(start_dt: datetime, sla_days: int, db: Session) -> datetime:
    target_date = add_working_days(start_dt, sla_days, db)
    # End of institutional workday (17:00 UTC fallback for deterministic comparison)
    return datetime(
        target_date.year,
        target_date.month,
        target_date.day,
        17,
        0,
        0,
        tzinfo=timezone.utc,
    )


def calculate_working_days_between(start_date: date, end_date: date, db: Session) -> int:
    if end_date <= start_date:
        return 0
    working_days = set(get_working_days_config(db))
    holidays = get_holiday_dates(db, start_date)
    count = 0
    cursor = start_date
    while cursor < end_date:
        cursor += timedelta(days=1)
        if is_working_day(cursor, working_days, holidays):
            count += 1
    return count
