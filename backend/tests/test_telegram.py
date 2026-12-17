from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, update

from app.bot import TelegramError, flush_outbox, handle_update, queue_reminders
from app.config import settings
from app.models import Notification, User
from app.services.notify import issue_link_code
from tests.test_meetups import create


class FakeTelegram:
    def __init__(self, blocked=()):
        self.sent = []
        self.blocked = set(blocked)

    def send(self, chat_id, text):
        if chat_id in self.blocked:
            raise TelegramError(403, "Forbidden: bot was blocked by the user")
        self.sent.append((chat_id, text))


def message(chat_id, text, chat_type="private"):
    return {"update_id": 1, "message": {"chat": {"id": chat_id, "type": chat_type}, "text": text}}


def user_id(db, name):
    return db.scalar(select(User.id).where(User.username == name))


def code_for(db, name):
    return issue_link_code(db, db.get(User, user_id(db, name)))


def link(db, name, chat_id):
    handle_update(db, FakeTelegram(), message(chat_id, f"/start {code_for(db, name)}"))


def pending(db, name):
    return [n.text for n in db.scalars(select(Notification).where(Notification.user_id == user_id(db, name)))]


def test_link_code_is_single_use(client, register, db):
    register("alice")
    code = code_for(db, "alice")
    tg = FakeTelegram()
    handle_update(db, tg, message(111, f"/start {code}"))
    assert "Connected" in tg.sent[-1][1]
    handle_update(db, tg, message(999, f"/start {code}"))
    assert "already used" in tg.sent[-1][1]
    db.expire_all()
    assert db.scalar(select(User.telegram_chat_id).where(User.username == "alice")) == 111


def test_expired_code_group_chat_and_takeover_are_rejected(client, register, db):
    register("alice")
    tg = FakeTelegram()
    code = code_for(db, "alice")
    db.execute(update(User).where(User.username == "alice").values(telegram_link_expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)))
    db.commit()
    handle_update(db, tg, message(111, f"/start {code}"))
    assert "expired" in tg.sent[-1][1]

    handle_update(db, tg, message(-500, f"/start {code_for(db, 'alice')}", chat_type="group"))
    assert "private chat" in tg.sent[-1][1]

    link(db, "alice", 111)
    handle_update(db, tg, message(222, f"/start {code_for(db, 'alice')}"))
    assert "already connected to another" in tg.sent[-1][1]
    db.expire_all()
    assert db.scalar(select(User.telegram_chat_id).where(User.username == "alice")) == 111


def test_link_endpoint(client, register, monkeypatch):
    alice = register("alice")
    assert client.post("/api/telegram/link").status_code == 401
    monkeypatch.setattr(settings, "telegram_bot_username", "")
    assert client.post("/api/telegram/link", headers=alice).status_code == 503
    monkeypatch.setattr(settings, "telegram_bot_username", "tabletop_test_bot")
    res = client.post("/api/telegram/link", headers=alice)
    assert res.status_code == 200
    assert res.json()["url"].startswith("https://t.me/tabletop_test_bot?start=")
    first = res.json()["url"]
    assert client.post("/api/telegram/link", headers=alice).json()["url"] != first


def test_start_my_and_stop_commands(client, register, db):
    alice = register("alice")
    create(client, alice, title="Azul evening")
    tg = FakeTelegram()
    handle_update(db, tg, message(555, f"/start {code_for(db, 'alice')}"))
    assert "Connected to TabletopMeet as alice" in tg.sent[-1][1]
    assert client.get("/api/auth/me", headers=alice).json()["telegram_linked"] is True

    handle_update(db, tg, message(555, "/my"))
    assert "Azul evening" in tg.sent[-1][1]

    handle_update(db, tg, message(555, "/stop"))
    db.expire_all()
    assert client.get("/api/auth/me", headers=alice).json()["telegram_linked"] is False


def test_invalid_start_link_is_rejected(client, register, db):
    register("alice")
    tg = FakeTelegram()
    handle_update(db, tg, message(555, "/start forged-code"))
    assert "expired or was already used" in tg.sent[-1][1]
    assert db.scalar(select(User.telegram_chat_id).where(User.username == "alice")) is None


def test_promotion_and_join_queue_messages_in_the_same_transaction(client, register, db):
    alice, bob, carol = register("alice"), register("bob"), register("carol")
    link(db, "alice", 100)
    link(db, "carol", 300)
    m = create(client, alice, max_players=2)
    client.post(f"/api/meetups/{m['id']}/join", headers=bob)
    client.post(f"/api/meetups/{m['id']}/waitlist", headers=carol)
    client.delete(f"/api/meetups/{m['id']}/join", headers=bob)

    assert any("bob joined" in t for t in pending(db, "alice"))
    assert any("bob left" in t and "carol took the seat" in t for t in pending(db, "alice"))
    assert any("A seat opened up" in t for t in pending(db, "carol"))
    assert pending(db, "bob") == []


def test_reminders_are_queued_once_and_sent(client, register, db):
    alice, bob = register("alice"), register("bob")
    soon = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
    m = create(client, alice, starts_at=soon, title="Quick chess")
    client.post(f"/api/meetups/{m['id']}/join", headers=bob)
    link(db, "bob", 200)

    assert queue_reminders(db) == 1
    assert queue_reminders(db) == 0
    tg = FakeTelegram()
    assert flush_outbox(db, tg) == 1
    assert tg.sent[0][0] == 200 and "Reminder" in tg.sent[0][1] and "Quick chess" in tg.sent[0][1]
    assert flush_outbox(db, tg) == 0


def test_blocked_bot_unlinks_the_user(client, register, db):
    alice, bob = register("alice"), register("bob")
    link(db, "alice", 100)
    m = create(client, alice)
    client.post(f"/api/meetups/{m['id']}/join", headers=bob)

    assert flush_outbox(db, FakeTelegram(blocked={100})) == 0
    db.expire_all()
    assert db.scalar(select(User.telegram_chat_id).where(User.username == "alice")) is None
    assert db.scalar(select(Notification.sent_at).where(Notification.user_id == user_id(db, "alice"))) is not None
