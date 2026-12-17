import hashlib
import hmac
import time
from datetime import datetime, timedelta, timezone
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Meetup, Notification, User

LINK_TTL_SECONDS = 15 * 60


def local_time(value: datetime) -> str:
    return value.astimezone(timezone(timedelta(hours=settings.utc_offset_hours))).strftime("%a %d %b, %H:%M")


def meetup_link(meetup_id: int) -> str:
    return f"{settings.public_url.rstrip('/')}/meetup.html?id={meetup_id}"


def describe(meetup: Meetup) -> str:
    return f"\u201c{meetup.title}\u201d"


def queue(db: Session, user_ids: Iterable[int], text: str) -> None:
    ids = set(user_ids)
    if not ids:
        return
    linked = db.scalars(select(User.id).where(User.id.in_(ids), User.telegram_chat_id.is_not(None)))
    for user_id in linked:
        db.add(Notification(user_id=user_id, text=text))


def _sign(body: str) -> str:
    return hmac.new(settings.jwt_secret.encode(), f"telegram:{body}".encode(), hashlib.sha256).hexdigest()[:24]


def make_link_token(user_id: int, now: float | None = None) -> str:
    body = f"{user_id}_{int((now or time.time()) + LINK_TTL_SECONDS)}"
    return f"{body}_{_sign(body)}"


def read_link_token(token: str, now: float | None = None) -> int | None:
    parts = token.split("_")
    if len(parts) != 3 or not all(parts):
        return None
    user_id, expires, signature = parts
    if not hmac.compare_digest(signature, _sign(f"{user_id}_{expires}")):
        return None
    if not (user_id.isdigit() and expires.isdigit()) or int(expires) < (now or time.time()):
        return None
    return int(user_id)
