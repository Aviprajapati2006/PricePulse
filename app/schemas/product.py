from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class ProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    source: str = Field(default="DummyJSON Store", max_length=255)
    external_id: str = Field(
        default="1",
        description="DummyJSON product ID (1-194) or custom SKU like 'sku-101'",
    )
    target_price: float = Field(gt=0)


class ProductResponse(BaseModel):
    id: int
    name: str
    source: str
    external_id: str
    current_price: float
    target_price: float
    is_active: bool
    alert_sent_for_drop: bool
    last_checked_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PricePointResponse(BaseModel):
    price: float
    recorded_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CollectionLogResponse(BaseModel):
    id: int
    run_timestamp: datetime
    total_attempted: int
    success_count: int
    failure_count: int
    error_details: str | None

    model_config = ConfigDict(from_attributes=True)