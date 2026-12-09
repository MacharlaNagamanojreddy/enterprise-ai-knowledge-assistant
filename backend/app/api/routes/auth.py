from fastapi import APIRouter, Request, status

from app.api.deps import AuthServiceDep, CurrentUser, DbSession, RateLimiterDep
from app.core.exceptions import AppError, TooManyRequestsError
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserRead
from app.services import audit_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, auth: AuthServiceDep, db: DbSession) -> UserRead:
    user = auth.register(data)
    audit_service.record(
        db,
        user,
        "auth.register",
        f"{user.email} registered as {user.role.value}",
        target_type="user",
        target_id=user.id,
    )
    return UserRead.model_validate(user)


@router.post("/login", response_model=TokenResponse)
def login(
    data: LoginRequest,
    request: Request,
    auth: AuthServiceDep,
    limiter: RateLimiterDep,
    db: DbSession,
) -> TokenResponse:
    """Sign in. After 5 failed attempts for the same email and IP within 5 minutes,
    further attempts get 429 with Retry-After until the window passes.
    Successful, failed and throttled attempts are written to the audit log."""
    ip = request.client.host if request.client else None
    key = f"{data.email}|{ip or '-'}"
    wait = limiter.retry_after(key)
    if wait:
        audit_service.record(
            db,
            None,
            "auth.login_throttled",
            f"Sign-in throttled for {data.email}",
            actor_email=data.email,
            ip=ip,
        )
        raise TooManyRequestsError(
            f"Too many failed sign-in attempts. Try again in {wait} seconds.", retry_after=wait
        )
    try:
        user = auth.authenticate(data)
    except AppError as exc:
        if exc.status_code == 401:
            limiter.record_failure(key)
            audit_service.record(
                db,
                None,
                "auth.login_failed",
                f"Failed sign-in for {data.email}",
                actor_email=data.email,
                ip=ip,
            )
        raise
    limiter.reset(key)
    audit_service.record(db, user, "auth.login", f"{user.email} signed in", ip=ip)
    token, expires_in = auth.issue_token(user)
    return TokenResponse(
        access_token=token, expires_in=expires_in, user=UserRead.model_validate(user)
    )


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)
