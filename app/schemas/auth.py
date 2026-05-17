"""Auth-related request and response schemas."""
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import UserRole
from app.schemas.common import ORMModel


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    username: str
    expires_in: int


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    email: EmailStr
    full_name: str | None = None
    password: str = Field(min_length=6)
    role: UserRole = UserRole.VIEWER
    branch_id: UUID | None = None


class UserOut(ORMModel):
    id: UUID
    username: str
    email: str
    full_name: str | None
    role: str
    branch_id: UUID | None
    is_active: bool
