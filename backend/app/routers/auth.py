from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, rate_limit, serialize_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    generate_secure_token,
    hash_password,
    utcnow,
    verify_password,
)
from app.models import Department, Role, StudentProfile, User, UserRole
from app.schemas import (
    ForgotPasswordIn,
    LoginIn,
    ProfileUpdateIn,
    RegisterStudentIn,
    ResetPasswordIn,
    TokenOut,
    UserOut,
    VerifyEmailIn,
)
from app.services.audit_service import record_audit
from app.services.email_service import send_email

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key="campusflow_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )


@router.post("/login", response_model=TokenOut, dependencies=[Depends(rate_limit(30, 60, "login"))])
def login(payload: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    email_norm = payload.email.strip().lower()
    user = db.execute(
        select(User)
        .options(
            joinedload(User.user_roles).joinedload(UserRole.role),
            joinedload(User.student_profile).joinedload(StudentProfile.department),
            joinedload(User.student_profile).joinedload(StudentProfile.academic_advisor),
            joinedload(User.faculty_profile),
        )
        .where(User.email == email_norm)
    ).unique().scalar_one_or_none()

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password. Please check your credentials and try again.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Please reach out to Student Services.",
        )

    user.last_login_at = utcnow()
    token = create_access_token(
        subject=user.id,
        extra_claims={"roles": user.role_codes, "email": user.email},
    )
    record_audit(
        db,
        actor=user,
        action="auth.login",
        entity_type="user",
        entity_id=user.id,
        summary=f"Signed in as {user.primary_role}.",
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    _set_auth_cookie(response, token)
    return TokenOut(
        access_token=token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=serialize_user(user, db),
    )


@router.post("/register", response_model=dict, status_code=status.HTTP_201_CREATED, dependencies=[Depends(rate_limit(15, 60, "register"))])
def register_student(payload: RegisterStudentIn, db: Session = Depends(get_db)):
    """Self-registration is strictly restricted to Student accounts.

    Faculty, department authority, and admin accounts must be provisioned by administrators.
    """
    email_norm = payload.email.strip().lower()
    if db.execute(select(User.id).where(User.email == email_norm)).scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this institutional email already exists.",
        )

    reg_norm = payload.registration_number.strip().upper()
    if db.execute(select(StudentProfile.id).where(StudentProfile.registration_number == reg_norm)).scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This registration number is already linked to an account.",
        )

    dept = db.get(Department, payload.department_id)
    if not dept or not dept.is_active:
        raise HTTPException(status_code=400, detail="Please select a valid academic department.")

    student_role = db.execute(select(Role).where(Role.code == "student")).scalar_one_or_none()
    if not student_role:
        student_role = Role(code="student", name="Student", description="Student applicant")
        db.add(student_role)
        db.flush()

    verify_token = generate_secure_token(24)
    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
        is_email_verified=False,
        email_verification_token=verify_token,
        email_verification_expires_at=utcnow() + timedelta(hours=24),
        phone=payload.phone,
    )
    db.add(user)
    db.flush()

    db.add(UserRole(user_id=user.id, role_id=student_role.id))
    # Resolve a dedicated active academic advisor for this department rather than defaulting to the HOD
    from app.services.workflow_engine import _find_faculty_with_responsibility
    advisor = _find_faculty_with_responsibility(db, "academic_advisor", dept.id)
    default_advisor_id = advisor.id if advisor else dept.hod_user_id
    db.add(
        StudentProfile(
            user_id=user.id,
            registration_number=reg_norm,
            department_id=dept.id,
            degree_programme=payload.degree_programme.strip(),
            year=payload.year,
            semester=payload.semester,
            section=payload.section,
            academic_advisor_id=default_advisor_id,
        )
    )
    record_audit(
        db,
        actor=user,
        action="auth.register_student",
        entity_type="user",
        entity_id=user.id,
        summary=f"Registered student account {reg_norm}.",
    )
    db.commit()

    verify_link = f"{settings.FRONTEND_URL.rstrip('/')}/verify-email?token={verify_token}"
    mail_res = send_email(
        email_norm,
        "Verify your CampusFlow email",
        f"Welcome to CampusFlow, {user.full_name}!\n\nPlease verify your institutional email by visiting:\n{verify_link}",
    )

    resp = {
        "message": "Account created! Please check your institutional email to verify your address before signing in.",
        "email": email_norm,
        "email_delivery": mail_res.backend,
    }
    if settings.APP_ENV != "production":
        resp["dev_verification_token"] = verify_token
        resp["dev_note"] = "Development mode: external SMTP is not configured, so the verification link is returned here."
    return resp


@router.post("/verify-email")
def verify_email(payload: VerifyEmailIn, db: Session = Depends(get_db)):
    user = db.execute(
        select(User).where(User.email_verification_token == payload.token)
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=400, detail="This verification link is invalid or has already been used.")
    if user.email_verification_expires_at:
        exp = user.email_verification_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=utcnow().tzinfo)
        if exp < utcnow():
            raise HTTPException(status_code=400, detail="This verification link has expired. Please request a new one.")

    user.is_email_verified = True
    user.email_verification_token = None
    user.email_verification_expires_at = None
    db.commit()
    return {"message": "Your email has been verified. You can now sign in to CampusFlow."}


@router.post("/forgot-password", dependencies=[Depends(rate_limit(10, 60, "forgot"))])
def forgot_password(payload: ForgotPasswordIn, db: Session = Depends(get_db)):
    email_norm = payload.email.strip().lower()
    user = db.execute(select(User).where(User.email == email_norm)).scalar_one_or_none()
    dev_token = None
    if user and user.is_active:
        token = generate_secure_token(24)
        user.password_reset_token = token
        user.password_reset_expires_at = utcnow() + timedelta(hours=1)
        db.commit()
        reset_link = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={token}"
        send_email(
            email_norm,
            "Reset your CampusFlow password",
            f"We received a request to reset your CampusFlow password.\n\nUse this link within 1 hour:\n{reset_link}",
        )
        if settings.APP_ENV != "production":
            dev_token = token

    resp = {
        "message": "If an account exists for that email address, we've prepared password reset instructions.",
    }
    if dev_token:
        resp["dev_reset_token"] = dev_token
        resp["dev_note"] = "Development mode only: no external SMTP is configured."
    return resp


@router.post("/reset-password")
def reset_password(payload: ResetPasswordIn, db: Session = Depends(get_db)):
    user = db.execute(
        select(User).where(User.password_reset_token == payload.token)
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=400, detail="This password reset link is invalid or has already been used.")
    if user.password_reset_expires_at:
        exp = user.password_reset_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=utcnow().tzinfo)
        if exp < utcnow():
            raise HTTPException(status_code=400, detail="This reset link has expired. Please request a new one.")

    user.password_hash = hash_password(payload.new_password)
    user.password_reset_token = None
    user.password_reset_expires_at = None
    record_audit(
        db,
        actor=user,
        action="auth.password_reset",
        entity_type="user",
        entity_id=user.id,
        summary="Reset account password via token.",
    )
    db.commit()
    return {"message": "Your password has been updated. You can now sign in with your new password."}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("campusflow_token", path="/")
    return {"message": "You have been signed out safely."}


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return serialize_user(user, db)


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: ProfileUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        user.phone = payload.phone.strip()
    if payload.notification_preferences is not None:
        merged = dict(user.notification_preferences or {})
        merged.update(payload.notification_preferences)
        user.notification_preferences = merged
    if payload.hostel_name is not None and user.student_profile:
        user.student_profile.hostel_name = payload.hostel_name.strip()
    db.commit()
    db.refresh(user)
    return serialize_user(user, db)
