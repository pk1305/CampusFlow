from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Callable, Optional

import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import decode_access_token
from app.models import FacultyProfile, StudentProfile, User, UserRole
from app.schemas import FacultyProfileOut, StudentProfileOut, UserOut

settings = get_settings()

# Lightweight in-memory sliding window rate limiter (suitable for single-instance dev/pilot)
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def rate_limit(max_requests: int, window_seconds: int = 60, scope: str = "general") -> Callable:
    def _dependency(request: Request) -> None:
        if settings.APP_ENV == "testing":
            return
        client_ip = request.client.host if request.client else "unknown"
        key = f"{scope}:{client_ip}"
        now = time.monotonic()
        bucket = _RATE_BUCKETS[key]
        while bucket and now - bucket[0] > window_seconds:
            bucket.popleft()
        if len(bucket) >= max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests right now. Please wait a moment and try again.",
            )
        bucket.append(now)

    return _dependency


def serialize_user(user: User, db: Optional[Session] = None) -> UserOut:
    student_out = None
    if user.student_profile:
        sp = user.student_profile
        advisor_name = sp.academic_advisor.full_name if sp.academic_advisor else None
        student_out = StudentProfileOut(
            id=sp.id,
            registration_number=sp.registration_number,
            department_id=sp.department_id,
            department_name=sp.department.name if sp.department else None,
            department_code=sp.department.code if sp.department else None,
            degree_programme=sp.degree_programme,
            year=sp.year,
            semester=sp.semester,
            section=sp.section,
            batch=sp.batch,
            academic_advisor_id=sp.academic_advisor_id,
            academic_advisor_name=advisor_name,
            hostel_name=sp.hostel_name,
        )

    faculty_out = None
    if user.faculty_profile:
        fp = user.faculty_profile
        faculty_out = FacultyProfileOut(
            id=fp.id,
            employee_id=fp.employee_id,
            department_id=fp.department_id,
            department_name=fp.department.name if fp.department else None,
            designation=fp.designation,
            office_room=fp.office_room,
            responsibilities=fp.responsibilities or [],
        )

    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_email_verified=user.is_email_verified,
        phone=user.phone,
        roles=user.role_codes,
        primary_role=user.primary_role,
        notification_preferences=user.notification_preferences or {},
        student_profile=student_out,
        faculty_profile=faculty_out,
        last_login_at=user.last_login_at,
    )


def _extract_token(request: Request) -> Optional[str]:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    cookie_token = request.cookies.get("campusflow_token")
    if cookie_token:
        return cookie_token
    return None


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    token = _extract_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Please sign in to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Your session has expired. Please sign in again.")
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Your session has expired. Please sign in again.")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid authentication session. Please sign in again.")

    user = db.execute(
        select(User)
        .options(
            joinedload(User.user_roles).joinedload(UserRole.role),
            joinedload(User.student_profile).joinedload(StudentProfile.department),
            joinedload(User.student_profile).joinedload(StudentProfile.academic_advisor),
            joinedload(User.faculty_profile).joinedload(FacultyProfile.department),
        )
        .where(User.id == user_id)
    ).unique().scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=401, detail="Account not found. Please sign in again.")
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Please contact the administrative office.",
        )
    return user


def require_roles(*allowed_roles: str) -> Callable:
    def _checker(user: User = Depends(get_current_user)) -> User:
        user_roles = set(user.role_codes)
        if not (user_roles & set(allowed_roles)):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to access this area.",
            )
        return user

    return _checker
