import hashlib
import random
import httpx


def _deterministic_base_price(external_id: str) -> float:
    digest = hashlib.sha256(external_id.encode("utf-8")).hexdigest()
    raw = int(digest[:6], 16)
    return round(25.0 + (raw % 950) + ((raw % 99) / 100.0), 2)


def _apply_market_fluctuation(base_price: float, last_price: float | None) -> float:
    anchor = last_price if last_price is not None else base_price
    # 75% small market drift (-3% to +3%), 25% deeper promotional dip (-4% to -10%)
    if random.random() < 0.25:
        pct_change = random.uniform(-0.10, -0.04)
    else:
        pct_change = random.uniform(-0.03, 0.03)

    new_price = anchor * (1 + pct_change)
    # Keep price within realistic bounds (55% to 135% of base catalog price)
    min_bound = base_price * 0.55
    max_bound = base_price * 1.35
    clamped = max(min_bound, min(max_bound, new_price))
    return round(clamped, 2)


async def fetch_product_price(
    client: httpx.AsyncClient,
    external_id: str,
    last_price: float | None = None,
) -> float:
    base_price: float

    if external_id.isdigit() and 1 <= int(external_id) <= 194:
        url = f"https://dummyjson.com/products/{external_id}"
        response = await client.get(url, timeout=10.0)
        response.raise_for_status()
        data = response.json()
        base_price = float(data["price"])
    else:
        base_price = _deterministic_base_price(external_id)

    return _apply_market_fluctuation(base_price, last_price)