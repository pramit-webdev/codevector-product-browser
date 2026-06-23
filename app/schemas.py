from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ProductOut(BaseModel):
    id: UUID
    name: str
    category: str
    price: Decimal
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProductPage(BaseModel):
    items: list[ProductOut]
    next_cursor: str | None
    has_more: bool


class HealthResponse(BaseModel):
    status: str

