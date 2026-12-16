from datetime import datetime, timedelta, timezone

import pytest
from alembic import command
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Meetup, Participant, User
from tests.conftest import alembic_config


def make_user(db, name: str) -> User:
    user = User(email=f"{name}@example.com", username=name, password_hash="$argon2id$fake")
    db.add(user)
    db.commit()
    return user


def make_meetup(db, organizer: User, **kw) -> Meetup:
    meetup = Meetup(
        title="Game night",
        game="Catan",
        location="Room 1",
        starts_at=datetime.now(timezone.utc) + timedelta(days=1),
        max_players=kw.pop("max_players", 4),
        organizer_id=organizer.id,
        **kw,
    )
    db.add(meetup)
    db.commit()
    return meetup


def test_migrations_match_models():
    command.check(alembic_config())


def test_duplicate_participation_rejected_by_database(db):
    alice = make_user(db, "alice")
    m = make_meetup(db, alice)
    db.add(Participant(meetup_id=m.id, user_id=alice.id))
    db.commit()
    db.add(Participant(meetup_id=m.id, user_id=alice.id))
    with pytest.raises(IntegrityError):
        db.commit()


def test_player_limit_check_constraint(db):
    alice = make_user(db, "alice")
    with pytest.raises(IntegrityError):
        make_meetup(db, alice, max_players=1)


def test_unique_email(db):
    make_user(db, "alice")
    db.add(User(email="alice@example.com", username="other", password_hash="x"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_deleting_meetup_cascades_to_participants(db):
    alice = make_user(db, "alice")
    m = make_meetup(db, alice)
    db.add(Participant(meetup_id=m.id, user_id=alice.id))
    db.commit()
    db.delete(m)
    db.commit()
    assert db.scalars(select(Participant)).all() == []


def test_role_check_constraint(db):
    db.add(User(email="x@example.com", username="x", password_hash="x", role="superuser"))
    with pytest.raises(IntegrityError):
        db.commit()
