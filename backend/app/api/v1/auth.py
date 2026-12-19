from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import (
    AcceptInviteRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    TwoFactorCodeRequest,
    TwoFactorLoginVerifyRequest,
    TwoFactorSetupResponse,
    TwoFactorStatusResponse,
    UserResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest, db: Session = Depends(get_db)
) -> UserResponse:
    """Register a new user account."""
    user = AuthService(db).register(
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
    )
    return UserResponse.model_validate(user)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest, db: Session = Depends(get_db)
) -> TokenResponse:
    """Authenticate with email and password (returns MFA challenge if 2FA is enabled)."""
    return AuthService(db).login(email=payload.email, password=payload.password)


@router.post("/2fa/verify-login", response_model=TokenResponse)
def verify_2fa_login(
    payload: TwoFactorLoginVerifyRequest, db: Session = Depends(get_db)
) -> TokenResponse:
    """Complete login by verifying a 6-digit TOTP authenticator code."""
    return AuthService(db).verify_2fa_login(
        mfa_token=payload.mfa_token, code=payload.code
    )


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the authenticated user's profile and 2FA status."""
    return UserResponse.model_validate(current_user)


@router.post("/2fa/setup", response_model=TwoFactorSetupResponse)
def setup_2fa(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TwoFactorSetupResponse:
    """Generate a new TOTP secret and otpauth URI for authenticator enrollment."""
    return AuthService(db).setup_2fa(current_user)


@router.post("/2fa/enable", response_model=TwoFactorStatusResponse)
def enable_2fa(
    payload: TwoFactorCodeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TwoFactorStatusResponse:
    """Enable 2FA after verifying a 6-digit code from the authenticator app."""
    enabled = AuthService(db).enable_2fa(current_user, payload.code)
    return TwoFactorStatusResponse(totp_enabled=enabled)


@router.post("/2fa/disable", response_model=TwoFactorStatusResponse)
def disable_2fa(
    payload: TwoFactorCodeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TwoFactorStatusResponse:
    """Disable 2FA after verifying a current 6-digit authenticator code."""
    enabled = AuthService(db).disable_2fa(current_user, payload.code)
    return TwoFactorStatusResponse(totp_enabled=enabled)


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    payload: RefreshRequest, db: Session = Depends(get_db)
) -> TokenResponse:
    """Rotate a refresh token for a fresh access/refresh token pair."""
    return AuthService(db).refresh(payload.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: LogoutRequest, db: Session = Depends(get_db)
) -> None:
    """Revoke the provided refresh token."""
    AuthService(db).logout(payload.refresh_token)


@router.post("/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest, db: Session = Depends(get_db)
) -> dict:
    """Send a password reset link via SMTP (or dev outbox when SMTP is unconfigured)."""
    return AuthService(db).request_password_reset(payload.email)


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(
    payload: ResetPasswordRequest, db: Session = Depends(get_db)
) -> None:
    """Complete password reset using a signed reset token."""
    AuthService(db).reset_password(payload.token, payload.new_password)


@router.post("/accept-invite", response_model=TokenResponse)
def accept_invite(
    payload: AcceptInviteRequest, db: Session = Depends(get_db)
) -> TokenResponse:
    """Accept an organization invitation and issue session tokens."""
    return AuthService(db).accept_invite(
        token=payload.token,
        full_name=payload.full_name,
        password=payload.password,
    )
