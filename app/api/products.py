from app.services.ai_insights import generate_trend_explanation
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
import httpx
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.collection_log import CollectionLog
from app.models.price_history import PriceHistory
from app.models.product import Product
from app.models.user import User
from app.schemas.product import (
    CollectionLogResponse,
    PricePointResponse,
    ProductCreate,
    ProductResponse,
)
from app.services.collector import run_price_collection
from app.services.price_fetcher import fetch_product_price

router = APIRouter(prefix="/products", tags=["Products & Monitoring"])


@router.post("/", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def add_product(
    product_in: ProductCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    async with httpx.AsyncClient() as client:
        initial_price = await fetch_product_price(client, product_in.external_id)

    now = datetime.now(timezone.utc)
    product = Product(
        user_id=current_user.id,
        name=product_in.name,
        source=product_in.source,
        external_id=product_in.external_id,
        current_price=initial_price,
        target_price=product_in.target_price,
        is_active=True,
        alert_sent_for_drop=initial_price <= product_in.target_price,
        last_checked_at=now,
    )
    db.add(product)
    await db.flush()

    db.add(PriceHistory(product_id=product.id, price=initial_price, recorded_at=now))
    await db.commit()
    await db.refresh(product)
    return product


@router.get("/", response_model=list[ProductResponse])
async def list_products(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Product)
        .where(Product.user_id == current_user.id)
        .order_by(desc(Product.created_at))
    )
    return result.scalars().all()


@router.get("/{product_id}/history", response_model=list[PricePointResponse])
async def get_product_history(
    product_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    product_res = await db.execute(
        select(Product).where(Product.id == product_id, Product.user_id == current_user.id)
    )
    if product_res.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Product not found")

    history_res = await db.execute(
        select(PriceHistory)
        .where(PriceHistory.product_id == product_id)
        .order_by(PriceHistory.recorded_at.asc())
    )
    return history_res.scalars().all()


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Product).where(Product.id == product_id, Product.user_id == current_user.id)
    )
    product = result.scalar_one_or_none()
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    await db.delete(product)
    await db.commit()


@router.post("/collect-now", tags=["Scheduler"])
async def trigger_manual_collection(current_user: User = Depends(get_current_user)):
    """Manually triggers an immediate price collection cycle."""
    summary = await run_price_collection()
    return {"message": "Collection cycle completed", **summary}


@router.get("/logs/recent", response_model=list[CollectionLogResponse], tags=["Scheduler"])
async def get_recent_collection_logs(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(CollectionLog).order_by(desc(CollectionLog.run_timestamp)).limit(20)
    )
    return result.scalars().all()

@router.get("/{product_id}/insights")
async def get_product_ai_insights(
    product_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    product_res = await db.execute(
        select(Product).where(Product.id == product_id, Product.user_id == current_user.id)
    )
    product = product_res.scalar_one_or_none()
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    history_res = await db.execute(
        select(PriceHistory)
        .where(PriceHistory.product_id == product_id)
        .order_by(PriceHistory.recorded_at.asc())
    )
    history = history_res.scalars().all()
    return await generate_trend_explanation(product, history)