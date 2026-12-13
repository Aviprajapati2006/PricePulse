from datetime import datetime
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.alert import Alert
from app.models.product import Product
from app.models.user import User

router = APIRouter(prefix="/alerts", tags=["Alerts"])


class AlertResponse(BaseModel):
    id: int
    product_id: int
    product_name: str
    triggered_price: float
    target_price: float
    email_sent: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


@router.get("/", response_model=list[AlertResponse])
async def list_user_alerts(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Alert, Product.name)
        .join(Product, Alert.product_id == Product.id)
        .where(Product.user_id == current_user.id)
        .order_by(desc(Alert.created_at))
        .limit(50)
    )
    rows = result.all()
    return [
        AlertResponse(
            id=alert.id,
            product_id=alert.product_id,
            product_name=product_name,
            triggered_price=alert.triggered_price,
            target_price=alert.target_price,
            email_sent=alert.email_sent,
            created_at=alert.created_at,
        )
        for alert, product_name in rows
    ]