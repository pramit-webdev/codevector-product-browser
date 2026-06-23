import base64
import hashlib
import hmac
import json
from dataclasses import asdict, dataclass
from datetime import datetime
from uuid import UUID


class InvalidCursor(ValueError):
    pass


@dataclass(frozen=True)
class CursorData:
    snapshot_at: datetime
    last_created_at: datetime
    last_id: UUID
    category: str | None


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def encode_cursor(data: CursorData, secret: str) -> str:
    payload_dict = asdict(data)
    payload_dict["snapshot_at"] = data.snapshot_at.isoformat()
    payload_dict["last_created_at"] = data.last_created_at.isoformat()
    payload_dict["last_id"] = str(data.last_id)
    payload = json.dumps(payload_dict, separators=(",", ":"), sort_keys=True).encode()
    signature = hmac.new(secret.encode(), payload, hashlib.sha256).digest()
    return f"{_b64encode(payload)}.{_b64encode(signature)}"


def decode_cursor(token: str, secret: str) -> CursorData:
    try:
        payload_part, signature_part = token.split(".", 1)
        payload = _b64decode(payload_part)
        signature = _b64decode(signature_part)
        expected = hmac.new(secret.encode(), payload, hashlib.sha256).digest()
        if not hmac.compare_digest(signature, expected):
            raise InvalidCursor("Cursor signature is invalid")
        data = json.loads(payload)
        return CursorData(
            snapshot_at=datetime.fromisoformat(data["snapshot_at"]),
            last_created_at=datetime.fromisoformat(data["last_created_at"]),
            last_id=UUID(data["last_id"]),
            category=data.get("category"),
        )
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        if isinstance(exc, InvalidCursor):
            raise
        raise InvalidCursor("Cursor is malformed") from exc

