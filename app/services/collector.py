import asyncio
from datetime import datetime, timezone
import httpx
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.database import AsyncSessionLocal
from app.models.alert import Alert
from app.models.collection_log import CollectionLog
from app.models.price_history import PriceHistory
from app.models.product import Product
from app.services.email_service import send_price_drop_email
from app.services.price_fetcher import fetch_product_price


async def run_price_collection() -> dict:
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Product)
            .options(selectinload(Product.owner))
            .where(Product.is_active.is_(True))
        )
        products = result.scalars().all()

        total_attempted = len(products)
        if total_attempted == 0:
            return {"total_attempted": 0, "success_count": 0, "failure_count": 0}

        semaphore = asyncio.Semaphore(10)
        errors: list[str] = []

        async with httpx.AsyncClient() as client:
            async def fetch_one(product: Product):
                async with semaphore:
                    try:
                        price = await fetch_product_price(
                            client, product.external_id, product.current_price
                        )
                        return product, price, None
                    except Exception as exc:
                        return product, None, f"Product {product.id}: {exc}"

            results = await asyncio.gather(*(fetch_one(p) for p in products))

        now = datetime.now(timezone.utc)
        success_count = 0
        failure_count = 0

        for product, new_price, err in results:
            if err is not None or new_price is None:
                failure_count += 1
                if err:
                    errors.append(err)
                continue

            success_count += 1
            product.current_price = new_price
            product.last_checked_at = now

            db.add(
                PriceHistory(
                    product_id=product.id,
                    price=new_price,
                    recorded_at=now,
                )
            )

            # Target price evaluation with cooldown deduplication + email dispatch
            if new_price <= product.target_price and not product.alert_sent_for_drop:
                product.alert_sent_for_drop = True
                sent = await send_price_drop_email(
                    recipient_email=product.owner.email,
                    product_name=product.name,
                    source=product.source,
                    current_price=new_price,
                    target_price=product.target_price,
                )
                db.add(
                    Alert(
                        product_id=product.id,
                        triggered_price=new_price,
                        target_price=product.target_price,
                        email_sent=sent,
                        created_at=now,
                    )
                )
            elif new_price > product.target_price and product.alert_sent_for_drop:
                product.alert_sent_for_drop = False

        log_entry = CollectionLog(
            run_timestamp=now,
            total_attempted=total_attempted,
            success_count=success_count,
            failure_count=failure_count,
            error_details="\n".join(errors[:20]) if errors else None,
        )
        db.add(log_entry)
        await db.commit()

        return {
            "total_attempted": total_attempted,
            "success_count": success_count,
            "failure_count": failure_count,
        }