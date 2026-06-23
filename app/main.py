from datetime import datetime
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.cursor import CursorData, InvalidCursor, decode_cursor, encode_cursor
from app.database import Base, engine, get_db
from app.models import Product
from app.schemas import HealthResponse, ProductPage

app = FastAPI(
    title="CodeVector Product Browser",
    version="1.0.0",
    description="Stable keyset pagination over a changing product catalogue.",
)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.on_event("startup")
def create_tables() -> None:
    Base.metadata.create_all(bind=engine)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@app.get("/", include_in_schema=False)
def catalogue() -> FileResponse:
    return FileResponse("app/static/index.html")


@app.get("/products", response_model=ProductPage)
def list_products(
    db: Annotated[Session, Depends(get_db)],
    category: Annotated[str | None, Query(max_length=80)] = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ProductPage:
    settings = get_settings()

    if cursor:
        try:
            cursor_data = decode_cursor(cursor, settings.cursor_secret)
        except InvalidCursor as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if cursor_data.category != category:
            raise HTTPException(
                status_code=400,
                detail="Category must match the category stored in the cursor",
            )
        snapshot_at = cursor_data.snapshot_at
    else:
        # Use the database clock so application/DB clock skew cannot change the boundary.
        snapshot_at = db.scalar(select(func.current_timestamp()))
        cursor_data = None

    statement = select(Product).where(Product.created_at <= snapshot_at)

    if category is not None:
        statement = statement.where(Product.category == category)

    if cursor_data is not None:
        statement = statement.where(
            or_(
                Product.created_at < cursor_data.last_created_at,
                and_(
                    Product.created_at == cursor_data.last_created_at,
                    Product.id < cursor_data.last_id,
                ),
            )
        )

    statement = statement.order_by(Product.created_at.desc(), Product.id.desc()).limit(
        limit + 1
    )
    products = list(db.scalars(statement))
    has_more = len(products) > limit
    items = products[:limit]

    next_cursor = None
    if has_more and items:
        last = items[-1]
        next_cursor = encode_cursor(
            CursorData(
                snapshot_at=snapshot_at,
                last_created_at=last.created_at,
                last_id=last.id,
                category=category,
            ),
            settings.cursor_secret,
        )

    return ProductPage(items=items, next_cursor=next_cursor, has_more=has_more)
