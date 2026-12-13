# PricePulse — Intelligent Product Price Monitoring System

Full-stack asynchronous price-tracking and alerting platform built by **Avi Prajapati** using **FastAPI**, **PostgreSQL**, **SQLAlchemy (Async)**, **APScheduler**, **Chart.js**, and **Google Gemini API**.

## Recruiter Live Demo
- Click **1-Click Recruiter Demo Login** on the landing page (or sign in with `demo@pricepulse.dev` / `DemoUser@2026`) to explore a pre-seeded 10-day dataset with interactive charts, triggered alerts, and AI trend insights.

## Architecture & Engineering Highlights
- **Authentication:** Stateless JWT (`PyJWT`) + `bcrypt` password hashing with a dedicated demo-seeding endpoint.
- **Concurrent Price Collector:** Semaphore-throttled `HTTPX` polling orchestrated by `APScheduler` (`AsyncIOScheduler`), validated across **110 product listings** per batch cycle (`100%` batch reliability) in `collection_logs`.
- **Deduplicated Alert Pipeline:** Cooldown-aware target-price evaluation with async HTML email notifications (`aiosmtplib`).
- **AI Trend Explanation:** Python statistical aggregation (min, max, mean, percentage delta) passed to `google-genai` (`gemini-3.5-flash-lite`) to prevent numeric hallucinations.

## Tech Stack
- **Backend:** Python 3.12, FastAPI, SQLAlchemy (Async), Alembic, APScheduler, HTTPX, PyJWT, Bcrypt, aiosmtplib
- **Database:** PostgreSQL (`asyncpg`)
- **Frontend:** Jinja2, Tailwind CSS, Chart.js
- **AI Integration:** Google GenAI SDK (`gemini-3.5-flash-lite`)

## Local Setup
```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
createdb pricepulse_db
alembic upgrade head
uvicorn app.main:app --reload
