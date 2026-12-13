import asyncio
from datetime import datetime, timezone
import random
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.product import Product
from app.models.user import User
from app.services.collector import run_price_collection


async def seed_and_benchmark(total_products: int = 105):
    async with AsyncSessionLocal() as db:
        res = await db.execute(select(User).where(User.email == "benchmark@pricepulse.dev"))
        bench_user = res.scalar_one_or_none()
        if bench_user is None:
            bench_user = User(
                email="benchmark@pricepulse.dev",
                hashed_password=hash_password("BenchUser@2026"),
            )
            db.add(bench_user)
            await db.flush()

        existing = await db.execute(select(Product).where(Product.user_id == bench_user.id))
        current_count = len(existing.scalars().all())

        to_create = max(0, total_products - current_count)
        rng = random.Random(2026)

        for i in range(1, to_create + 1):
            ext_id = str((i % 190) + 1)
            base_price = round(rng.uniform(40.0, 600.0), 2)
            target_price = round(base_price * rng.uniform(0.85, 0.98), 2)
            db.add(
                Product(
                    user_id=bench_user.id,
                    name=f"Benchmark SKU #{current_count + i}",
                    source="DummyJSON Catalog API",
                    external_id=ext_id,
                    current_price=base_price,
                    target_price=target_price,
                    is_active=True,
                    last_checked_at=datetime.now(timezone.utc),
                )
            )

        await db.commit()
        print(f"Benchmark account ready with {total_products} monitored products.")

    summary = await run_price_collection()
    print("Collection Run Summary:", summary)


if __name__ == "__main__":
    asyncio.run(seed_and_benchmark(105))