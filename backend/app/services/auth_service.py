"""Registration, login and token resolution."""

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AuthenticationError, ConflictError, PermissionDeniedError
from app.core.permissions import Role
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest

# Used to keep login timing similar whether or not the email exists.
_DUMMY_HASH = hash_password("timing-equalizer-0")


class AuthService:
    def __init__(self, db: Session, settings: Settings):
        self.db = db
        self.settings = settings
        self.users = UserRepository(db)

    def register(self, data: RegisterRequest) -> User:
        if self.users.get_by_email(data.email):
            raise ConflictError("An account with this email already exists")
        # The very first account bootstraps the workspace as Admin; everyone after gets
        # DEFAULT_SIGNUP_ROLE (Viewer unless configured) until an admin changes it.
        role = Role.ADMIN if self.users.count() == 0 else Role(self.settings.default_signup_role)
        user = User(
            email=data.email,
            full_name=data.full_name,
            hashed_password=hash_password(data.password),
            role=role,
        )
        try:
            self.users.add(user)
            self.db.commit()
        except IntegrityError as exc:  # concurrent registration with the same email
            self.db.rollback()
            raise ConflictError("An account with this email already exists") from exc
        self.db.refresh(user)
        return user

    def authenticate(self, data: LoginRequest) -> User:
        user = self.users.get_by_email(data.email)
        if user is None:
            verify_password(data.password, _DUMMY_HASH)
            raise AuthenticationError("Incorrect email or password")
        if not verify_password(data.password, user.hashed_password):
            raise AuthenticationError("Incorrect email or password")
        if not user.is_active:
            raise PermissionDeniedError("This account is disabled")
        return user

    def issue_token(self, user: User) -> tuple[str, int]:
        return create_access_token(user.id, self.settings)

    def resolve_token(self, token: str) -> User:
        user_id: uuid.UUID | None = decode_access_token(token, self.settings)
        if user_id is None:
            raise AuthenticationError()
        user = self.users.get_by_id(user_id)
        if user is None:
            raise AuthenticationError()
        if not user.is_active:
            raise PermissionDeniedError("This account is disabled")
        return user
