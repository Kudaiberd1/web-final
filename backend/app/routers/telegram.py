from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas.auth import UserOut
from app.services.errors import ServiceError
from app.services.notify import issue_link_code

router = APIRouter(prefix="/api/telegram", tags=["telegram"])


class BotUnavailable(ServiceError):
    status_code = 503


class TelegramLinkOut(BaseModel):
    url: str
    bot_username: str


@router.post("/link", response_model=TelegramLinkOut)
def create_link(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not settings.telegram_bot_username:
        raise BotUnavailable("Telegram reminders are not configured on this server")
    username = settings.telegram_bot_username.lstrip("@")
    return TelegramLinkOut(url=f"https://t.me/{username}?start={issue_link_code(db, user)}", bot_username=username)


@router.delete("/link", response_model=UserOut)
def unlink(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    user.telegram_chat_id = None
    user.telegram_link_code = None
    user.telegram_link_expires_at = None
    db.commit()
    return user
