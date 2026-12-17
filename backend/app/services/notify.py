import secrets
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


def issue_link_code(db: Session, user: User) -> str:
    code = secrets.token_urlsafe(24)
    user.telegram_link_code = code
    user.telegram_link_expires_at = datetime.now(timezone.utc) + timedelta(seconds=LINK_TTL_SECONDS)
    db.commit()
    return code


def claim_link_code(db: Session, code: str) -> User | None:
    if not code or len(code) > 64:
        return None
    user = db.scalar(select(User).where(User.telegram_link_code == code).with_for_update())
    if user is None:
        return None
    expired = user.telegram_link_expires_at is None or user.telegram_link_expires_at < datetime.now(timezone.utc)
    user.telegram_link_code = None
    user.telegram_link_expires_at = None
    db.flush()
    return None if expired else user
