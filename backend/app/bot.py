import time
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.models import Meetup, Notification, Participant, User
from app.services.notify import claim_link_code, describe, local_time, meetup_link, queue

HELP = (
    "\U0001F3B2 TabletopMeet bot\n\n"
    "I remind you before your board game meetups and tell you when a seat opens up.\n\n"
    "/my – your upcoming meetups\n"
    "/stop – disconnect this chat\n\n"
    "To connect, open TabletopMeet → My meetups → Connect Telegram."
)
COMMANDS = [
    {"command": "my", "description": "My upcoming meetups"},
    {"command": "stop", "description": "Disconnect this chat"},
    {"command": "help", "description": "What this bot does"},
]


class TelegramError(Exception):
    def __init__(self, code: int | None, description: str):
        super().__init__(f"{code}: {description}")
        self.code = code


class Telegram:
    def __init__(self, token: str, client: httpx.Client | None = None):
        self.base = f"https://api.telegram.org/bot{token}"
        self.client = client or httpx.Client(timeout=40)

    def call(self, method: str, **params):
        data = self.client.post(f"{self.base}/{method}", json=params).json()
        if not data.get("ok"):
            raise TelegramError(data.get("error_code"), data.get("description", "unknown error"))
        return data["result"]

    def send(self, chat_id: int, text: str) -> None:
        self.call("sendMessage", chat_id=chat_id, text=text, disable_web_page_preview=True)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _user_by_chat(db: Session, chat_id: int) -> User | None:
    return db.scalar(select(User).where(User.telegram_chat_id == chat_id))


def handle_update(db: Session, tg: Telegram, update_: dict) -> None:
    message = update_.get("message") or {}
    chat_id = (message.get("chat") or {}).get("id")
    text = (message.get("text") or "").strip()
    if chat_id is None:
        return
    command, _, argument = text.partition(" ")
    command = command.split("@")[0].lower()

    if command == "/start" and argument.strip():
        if (message.get("chat") or {}).get("type") != "private":
            tg.send(chat_id, "🔒 Please open me in a private chat to connect your account.")
            return
        user = claim_link_code(db, argument.strip())
        if user is None:
            db.commit()
            tg.send(chat_id, "⚠️ This link has expired or was already used. Open My meetups on the website and press Connect Telegram again.")
            return
        if user.telegram_chat_id is not None and user.telegram_chat_id != chat_id:
            db.commit()
            tg.send(chat_id, "🔒 This account is already connected to another Telegram chat. Disconnect it on the website first.")
            return
        db.execute(update(User).where(User.telegram_chat_id == chat_id, User.id != user.id).values(telegram_chat_id=None))
        user.telegram_chat_id = chat_id
        db.commit()
        tg.send(
            chat_id,
            f"✅ Connected to TabletopMeet as {user.username}.\n\n"
            f"I'll remind you {settings.reminder_minutes} minutes before each meetup, and message you when "
            "someone joins your meetup or a seat opens up for you.\n\n/my – your upcoming meetups",
        )
        return

    if command == "/my":
        user = _user_by_chat(db, chat_id)
        if user is None:
            tg.send(chat_id, HELP)
            return
        players = (
            select(func.count(Participant.id))
            .where(Participant.meetup_id == Meetup.id)
            .correlate(Meetup)
            .scalar_subquery()
        )
        rows = db.execute(
            select(Meetup, players)
            .join(Participant, Participant.meetup_id == Meetup.id)
            .where(Participant.user_id == user.id, Meetup.starts_at > _now())
            .order_by(Meetup.starts_at)
            .limit(10)
        ).all()
        if not rows:
            tg.send(chat_id, f"You have no upcoming meetups, {user.username}.\n{settings.public_url.rstrip('/')}")
            return
        lines = [f"\U0001F3B2 Your upcoming meetups, {user.username}:"]
        for meetup, count in rows:
            lines.append(
                f"\n• {meetup.title} ({meetup.game})\n  \U0001F552 {local_time(meetup.starts_at)} · "
                f"\U0001F4CD {meetup.location} · {count}/{meetup.max_players}\n  {meetup_link(meetup.id)}"
            )
        tg.send(chat_id, "\n".join(lines))
        return

    if command == "/stop":
        user = _user_by_chat(db, chat_id)
        if user is not None:
            user.telegram_chat_id = None
            db.commit()
        tg.send(chat_id, "\U0001F44B Disconnected. You won't get reminders here any more.")
        return

    tg.send(chat_id, HELP)


def queue_reminders(db: Session, now: datetime | None = None) -> int:
    now = now or _now()
    rows = db.execute(
        select(Participant, Meetup)
        .join(Meetup, Meetup.id == Participant.meetup_id)
        .join(User, User.id == Participant.user_id)
        .where(
            Participant.reminded_at.is_(None),
            User.telegram_chat_id.is_not(None),
            Meetup.starts_at > now,
            Meetup.starts_at <= now + timedelta(minutes=settings.reminder_minutes),
        )
    ).all()
    for participant, meetup in rows:
        minutes = max(1, round((meetup.starts_at - now).total_seconds() / 60))
        queue(
            db,
            [participant.user_id],
            f"⏰ Reminder: {describe(meetup)} starts in {minutes} min.\n"
            f"\U0001F552 {local_time(meetup.starts_at)} · \U0001F4CD {meetup.location}\n{meetup_link(meetup.id)}",
        )
        participant.reminded_at = now
    db.commit()
    return len(rows)


def flush_outbox(db: Session, tg: Telegram, limit: int = 20) -> int:
    rows = db.execute(
        select(Notification, User)
        .join(User, User.id == Notification.user_id)
        .where(Notification.sent_at.is_(None))
        .order_by(Notification.id)
        .limit(limit)
    ).all()
    sent = 0
    for notification, user in rows:
        if user.telegram_chat_id is not None:
            try:
                tg.send(user.telegram_chat_id, notification.text)
                sent += 1
            except TelegramError as err:
                if err.code == 429 or err.code is None or err.code >= 500:
                    break
                if err.code in (400, 403):
                    user.telegram_chat_id = None
        notification.sent_at = _now()
        db.commit()
    return sent


def run() -> None:
    if not settings.telegram_bot_token:
        print("TELEGRAM_BOT_TOKEN is not set: the Telegram bot is disabled.", flush=True)
        while True:
            time.sleep(3600)
    tg = Telegram(settings.telegram_bot_token)
    offset = None
    ready = False
    while True:
        try:
            if not ready:
                me = tg.call("getMe")
                tg.call("setMyCommands", commands=COMMANDS)
                print(f"Telegram bot @{me['username']} is running.", flush=True)
                ready = True
            updates = tg.call("getUpdates", offset=offset, timeout=3, allowed_updates=["message"])
            with SessionLocal() as db:
                for item in updates:
                    offset = item["update_id"] + 1
                    try:
                        handle_update(db, tg, item)
                    except Exception as err:
                        db.rollback()
                        print(f"Could not handle update {item.get('update_id')}: {err}", flush=True)
                queue_reminders(db)
                flush_outbox(db, tg)
        except (httpx.HTTPError, TelegramError) as err:
            print(f"Telegram error: {err}", flush=True)
            time.sleep(5)
        except Exception as err:
            print(f"Bot loop error: {err}", flush=True)
            time.sleep(5)


if __name__ == "__main__":
    run()
