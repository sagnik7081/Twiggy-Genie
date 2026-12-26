"""Twiggy Genie FastAPI application entry point."""
from fastapi import FastAPI, status
from sqlalchemy import text

from app.api.auth import router as auth_router
from app.api.cart import router as cart_router
from app.api.eval import router as eval_router
from app.api.genie import router as genie_router
from app.api.orders import router as orders_router
from app.api.restaurants import router as restaurants_router
from app.db.session import engine

from pathlib import Path
from fastapi.staticfiles import StaticFiles

app = FastAPI(
    title="Twiggy Genie API",
    description="Food commerce API and MCP-backed AI ordering platform.",
    version="0.1.0",
)

app.include_router(auth_router, prefix="/api/auth", tags=["Authentication"])
app.include_router(eval_router, prefix="/api/eval", tags=["Competition Evaluation"])
app.include_router(restaurants_router, prefix="/api/restaurants", tags=["Restaurants and Menus"])
app.include_router(cart_router, prefix="/api/cart", tags=["Cart"])
app.include_router(orders_router, prefix="/api/orders", tags=["Orders"])
app.include_router(
    genie_router,
    prefix="/api/genie",
    tags=["Genie Assistant"],
)


@app.get("/health", tags=["Health"], status_code=status.HTTP_200_OK)
def health_check() -> dict[str, str]:
    """Check both application availability and the PostgreSQL connection."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


# Serve the Twiggy Genie frontend.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"

if FRONTEND_DIR.is_dir():
    app.mount(
        "/",
        StaticFiles(directory=str(FRONTEND_DIR), html=True),
        name="frontend",
    )