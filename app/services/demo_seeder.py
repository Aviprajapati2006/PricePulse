from datetime import datetime, timedelta, timezone
import random
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.alert import Alert
from app.models.price_history import PriceHistory
from app.models.product import Product
from app.models.user import User

DEMO_EMAIL = "demo@pricepulse.dev"
DEMO_PASSWORD = "DemoUser@2026"

SAMPLE_PRODUCTS = [
    ("Apple MacBook Air M2 (13-inch)", "TechStore API", "78", 999.00, 880.00),
    ("Sony WH-1000XM5 Noise Canceling Headphones", "AudioHub API", "105", 349.00, 295.00),
    ("Samsung 27-inch Odyssey QHD Gaming Monitor", "DisplayDirect", "112", 420.00, 360.00),
    ("Logitech MX Master 3S Wireless Mouse", "GearZone API", "84", 99.99, 82.00),
    ("Keychron K2 Pro Mechanical Keyboard", "KeyCraft Store", "91", 119.00, 95.00),
]


async def ensure_demo_account(db: AsyncSession) -> User:
    result = await db.execute(select(User).where(User.email == DEMO_EMAIL))
    demo_user = result.scalar_one_or_none()
    if demo_user is not None:
        return demo_user

    demo_user = User(
        email=DEMO_EMAIL,
        hashed_password=hash_password(DEMO_PASSWORD),
    )
    db.add(demo_user)
    await db.flush()

    now = datetime.now(timezone.utc)
    rng = random.Random(42)

    for name, source, ext_id, start_price, target_price in SAMPLE_PRODUCTS:
        price = start_price
        history_points: list[tuple[float, datetime]] = []

        # Generate 20 observations across the past 10 days (every 12 hours)
        for step in range(20, 0, -1):
            ts = now - timedelta(hours=step * 12)
            drift = rng.uniform(-0.035, 0.025)
            price = round(max(target_price * 0.92, price * (1 + drift)), 2)
            history_points.append((price, ts))

        # Make the first two products hit/beat their target price for instant alert showcase
        if ext_id in ("78", "84"):
            price = round(target_price - 5.0, 2)
            history_points.append((price, now))

        dropped = price <= target_price
        product = Product(
            user_id=demo_user.id,
            name=name,
            source=source,
            external_id=ext_id,
            current_price=price,
            target_price=target_price,
            is_active=True,
            alert_sent_for_drop=dropped,
            last_checked_at=now,
        )
        db.add(product)
        await db.flush()

        for hist_price, recorded_at in history_points:
            db.add(
                PriceHistory(
                    product_id=product.id,
                    price=hist_price,
                    recorded_at=recorded_at,
                )
            )

        if dropped:
            db.add(
                Alert(
                    product_id=product.id,
                    triggered_price=price,
                    target_price=target_price,
                    email_sent=True,
                    created_at=now,
                )
            )

    await db.commit()
    await db.refresh(demo_user)
    return demo_user