from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.cursor import CursorData, InvalidCursor, decode_cursor, encode_cursor


def test_cursor_round_trip() -> None:
    now = datetime.now(UTC)
    original = CursorData(now, now, uuid4(), "books")

    token = encode_cursor(original, "secret")

    assert decode_cursor(token, "secret") == original


def test_tampered_cursor_is_rejected() -> None:
    now = datetime.now(UTC)
    token = encode_cursor(CursorData(now, now, uuid4(), None), "secret")
    payload, signature = token.split(".")
    replacement = "A" if signature[-1] != "A" else "B"
    tampered = f"{payload}.{signature[:-1]}{replacement}"

    with pytest.raises(InvalidCursor):
        decode_cursor(tampered, "secret")
