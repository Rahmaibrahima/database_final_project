"""Common Pydantic base classes."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    """Base for response models that hydrate from SQLAlchemy."""

    model_config = ConfigDict(
        from_attributes=True,
        arbitrary_types_allowed=True,
        json_encoders={
            Decimal: lambda v: float(v) if v is not None else None,
            UUID: str,
            datetime: lambda v: v.isoformat(),
            date: lambda v: v.isoformat(),
        },
    )


class APIResponse(BaseModel):
    """Standard wrapper for non-list responses."""

    success: bool = True
    message: str | None = None
    data: Any = None
