import asyncio
import json
import statistics
from google import genai

from app.core.config import settings
from app.models.price_history import PriceHistory
from app.models.product import Product


def compute_price_stats(product: Product, history: list[PriceHistory]) -> dict:
    prices = [round(row.price, 2) for row in history]
    if not prices:
        prices = [round(product.current_price, 2)]

    first_price = prices[0]
    latest_price = prices[-1]
    min_price = min(prices)
    max_price = max(prices)
    avg_price = round(statistics.mean(prices), 2)
    pct_change = round(((latest_price - first_price) / first_price) * 100, 2) if first_price else 0.0
    distance_to_target = round(latest_price - product.target_price, 2)

    recent_sample = [
        {"date": row.recorded_at.strftime("%Y-%m-%d %H:%M"), "price": round(row.price, 2)}
        for row in history[-15:]
    ]

    return {
        "product_name": product.name,
        "source": product.source,
        "observation_count": len(prices),
        "starting_price": first_price,
        "current_price": latest_price,
        "target_price": round(product.target_price, 2),
        "lowest_recorded": min_price,
        "highest_recorded": max_price,
        "average_price": avg_price,
        "overall_percent_change": pct_change,
        "difference_from_target": distance_to_target,
        "recent_observations": recent_sample,
    }


async def generate_trend_explanation(product: Product, history: list[PriceHistory]) -> dict:
    stats = compute_price_stats(product, history)

    if not settings.GEMINI_API_KEY:
        direction = "down" if stats["overall_percent_change"] < 0 else "up"
        target_status = (
            "at or below your target price—a strong time to buy."
            if stats["current_price"] <= stats["target_price"]
            else f"${stats['difference_from_target']:.2f} above your target price."
        )
        fallback_text = (
            f"Over {stats['observation_count']} recorded observations, {product.name} moved "
            f"{direction} by {abs(stats['overall_percent_change'])}% (range: ${stats['lowest_recorded']:.2f}–"
            f"${stats['highest_recorded']:.2f}, average: ${stats['average_price']:.2f}). "
            f"At ${stats['current_price']:.2f}, it is currently {target_status}"
        )
        return {"stats": stats, "explanation": fallback_text, "ai_powered": False}

    prompt = (
        "You are a concise, data-driven shopping and pricing analyst for PricePulse. "
        "Using ONLY the verified historical price metrics below, write a clear 3-to-4 sentence "
        "explanation of the price trend, volatility, how close the current price is to the user's "
        "target, and a practical buy-or-wait recommendation. Do not invent numbers.\n\n"
        f"DATA:\n{json.dumps(stats, indent=2)}"
    )

    def _call_gemini() -> str:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )
        return (response.text or "").strip()

    try:
        explanation = await asyncio.to_thread(_call_gemini)
        return {"stats": stats, "explanation": explanation, "ai_powered": True}
    except Exception as exc:
        return {
            "stats": stats,
            "explanation": f"Gemini analysis temporarily unavailable ({exc}). Current price is ${stats['current_price']:.2f} vs target ${stats['target_price']:.2f}.",
            "ai_powered": False,
        }