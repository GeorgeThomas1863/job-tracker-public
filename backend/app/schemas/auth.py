from typing import Annotated
from uuid import UUID

from pydantic import EmailStr, Field

from app.schemas.common import Schema

Username = Annotated[str, Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")]
Password = Annotated[str, Field(min_length=10)]


class User(Schema):
    id: UUID
    email: EmailStr
    username: str
    is_verified: bool
    is_admin: bool
    has_confirmed_profile: bool


class SignupRequest(Schema):
    email: EmailStr
    username: Username
    password: Password


class TokenRequest(Schema):
    token: str


class LoginRequest(Schema):
    identifier: str
    password: str


class ForgotPasswordRequest(Schema):
    email: EmailStr


class ResetPasswordRequest(TokenRequest):
    password: Password


class ChangePasswordRequest(Schema):
    current_password: str
    new_password: Password
