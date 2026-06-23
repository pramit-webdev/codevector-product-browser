from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.main import list_products
from app.models import Product


def make_database() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return Session(engine)


def product(number: int, created_at: datetime, category: str = "books") -> Product:
    return Product(
        id=uuid4(),
        name=f"Product {number}",
        category=category,
        price=Decimal("19.99"),
        created_at=created_at,
        updated_at=created_at,
    )


def test_pages_are_stable_when_new_products_are_inserted_and_items_updated() -> None:
    db = make_database()
    now = datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=1)
    original = [product(i, now - timedelta(seconds=i)) for i in range(7)]
    db.add_all(original)
    db.commit()

    first = list_products(db=db, category=None, cursor=None, limit=3)

    db.add(product(99, datetime.now(UTC).replace(tzinfo=None)))
    original[4].name = "Updated while browsing"
    original[4].updated_at = datetime.now(UTC).replace(tzinfo=None)
    db.commit()

    second = list_products(
        db=db, category=None, cursor=first.next_cursor, limit=3
    )
    third = list_products(
        db=db, category=None, cursor=second.next_cursor, limit=3
    )

    seen = [item.id for page in (first, second, third) for item in page.items]
    expected = [item.id for item in original]
    assert seen == expected
    assert len(seen) == len(set(seen))
    assert second.items[1].name == "Updated while browsing"


def test_browse_does_not_duplicate_or_skip_when_50_products_change() -> None:
    db = make_database()
    now = datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=1)
    original = [product(i, now - timedelta(seconds=i)) for i in range(120)]
    db.add_all(original)
    db.commit()

    first = list_products(db=db, category=None, cursor=None, limit=25)

    newer_than_snapshot = [
        product(10_000 + i, datetime.now(UTC).replace(tzinfo=None) + timedelta(seconds=i))
        for i in range(50)
    ]
    db.add_all(newer_than_snapshot)
    for item in original[25:75]:
        item.name = f"Updated while browsing {item.name}"
        item.updated_at = datetime.now(UTC).replace(tzinfo=None)
    db.commit()

    pages = [first]
    while pages[-1].next_cursor:
        pages.append(
            list_products(db=db, category=None, cursor=pages[-1].next_cursor, limit=25)
        )

    seen = [item.id for page in pages for item in page.items]
    expected = [item.id for item in original]
    added_ids = {item.id for item in newer_than_snapshot}

    assert seen == expected
    assert len(seen) == len(set(seen))
    assert not added_ids.intersection(seen)
    assert any(item.name.startswith("Updated while browsing") for page in pages for item in page.items)


def test_category_cannot_change_between_pages() -> None:
    db = make_database()
    now = datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=1)
    db.add_all(product(i, now - timedelta(seconds=i)) for i in range(3))
    db.commit()

    first = list_products(db=db, category="books", cursor=None, limit=1)

    with pytest.raises(HTTPException) as exc_info:
        list_products(db=db, category="home", cursor=first.next_cursor, limit=1)

    assert exc_info.value.status_code == 400
