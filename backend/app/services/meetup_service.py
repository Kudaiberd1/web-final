from datetime import datetime, timezone
from typing import Literal

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models import Meetup, Participant, User, WaitlistEntry
from app.schemas.meetup import MeetupDetailOut, MeetupIn, MeetupOut, ParticipantOut, PlayerOut, WaitlistOut
from app.services import events
from app.services.notify import describe, local_time, meetup_link, queue
from app.services.errors import Conflict, Forbidden, NotFound

When = Literal["upcoming", "past", "all"]
Scope = Literal["all", "organizing", "joined", "played"]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _can_manage(meetup: Meetup, user: User | None) -> bool:
    return user is not None and (meetup.organizer_id == user.id or user.role == "admin")


def _to_out(meetup: Meetup, count: int, user: User | None, joined: bool) -> dict:
    return dict(
        id=meetup.id,
        title=meetup.title,
        game=meetup.game,
        location=meetup.location,
        description=meetup.description,
        starts_at=meetup.starts_at,
        max_players=meetup.max_players,
        organizer=PlayerOut(id=meetup.organizer.id, username=meetup.organizer.username),
        players_count=count,
        spots_left=max(meetup.max_players - count, 0),
        is_full=count >= meetup.max_players,
        is_past=meetup.starts_at <= _now(),
        joined=joined,
        can_manage=_can_manage(meetup, user),
        created_at=meetup.created_at,
    )


def _detail(db: Session, meetup_id: int, user: User | None) -> MeetupDetailOut:
    meetup = db.scalar(
        select(Meetup)
        .where(Meetup.id == meetup_id)
        .options(
            selectinload(Meetup.organizer),
            selectinload(Meetup.participants).selectinload(Participant.user),
            selectinload(Meetup.waitlist).selectinload(WaitlistEntry.user),
        )
        .execution_options(populate_existing=True)
    )
    if meetup is None:
        raise NotFound("Meetup not found")
    joined = user is not None and any(p.user_id == user.id for p in meetup.participants)
    position = next((i for i, w in enumerate(meetup.waitlist, 1) if user is not None and w.user_id == user.id), None)
    return MeetupDetailOut(
        **_to_out(meetup, len(meetup.participants), user, joined),
        participants=[
            ParticipantOut(
                user=PlayerOut(id=p.user.id, username=p.user.username),
                joined_at=p.joined_at,
                is_organizer=p.user_id == meetup.organizer_id,
            )
            for p in meetup.participants
        ],
        waitlist=[
            WaitlistOut(user=PlayerOut(id=w.user.id, username=w.user.username), position=i, joined_at=w.created_at)
            for i, w in enumerate(meetup.waitlist, 1)
        ],
        waitlist_position=position,
    )


def _lock(db: Session, meetup_id: int) -> Meetup:
    meetup = db.scalar(select(Meetup).where(Meetup.id == meetup_id).with_for_update())
    if meetup is None:
        raise NotFound("Meetup not found")
    return meetup


def _count(db: Session, meetup_id: int) -> int:
    return db.scalar(select(func.count()).where(Participant.meetup_id == meetup_id))


def _waitlist_entry(db: Session, meetup_id: int, user_id: int) -> WaitlistEntry | None:
    return db.scalar(select(WaitlistEntry).where(WaitlistEntry.meetup_id == meetup_id, WaitlistEntry.user_id == user_id))


def _promote(db: Session, meetup: Meetup) -> list[int]:
    free = meetup.max_players - _count(db, meetup.id)
    if free <= 0:
        return []
    line = db.scalars(
        select(WaitlistEntry).where(WaitlistEntry.meetup_id == meetup.id).order_by(WaitlistEntry.id).limit(free)
    ).all()
    for entry in line:
        db.add(Participant(meetup_id=meetup.id, user_id=entry.user_id))
        db.delete(entry)
    db.flush()
    promoted = [entry.user_id for entry in line]
    _queue_promoted(db, meetup, promoted)
    return promoted


def _queue_promoted(db: Session, meetup: Meetup, user_ids: list[int]) -> None:
    queue(
        db,
        user_ids,
        f"\U0001F389 A seat opened up in {describe(meetup)} and it's yours!\n"
        f"\U0001F552 {local_time(meetup.starts_at)} \u00b7 \U0001F4CD {meetup.location}\n{meetup_link(meetup.id)}",
    )


def _player_ids(db: Session, meetup_id: int) -> list[int]:
    return list(db.scalars(select(Participant.user_id).where(Participant.meetup_id == meetup_id)))


def _waiting_ids(db: Session, meetup_id: int) -> list[int]:
    return list(db.scalars(select(WaitlistEntry.user_id).where(WaitlistEntry.meetup_id == meetup_id)))


def list_meetups(
    db: Session,
    user: User | None,
    q: str | None = None,
    game: str | None = None,
    location: str | None = None,
    when: When = "upcoming",
    only_open: bool = False,
    scope: Scope = "all",
) -> list[MeetupOut]:
    count = (
        select(func.count(Participant.id))
        .where(Participant.meetup_id == Meetup.id)
        .correlate(Meetup)
        .scalar_subquery()
    )
    stmt = select(Meetup, count.label("players")).options(selectinload(Meetup.organizer))
    now = _now()

    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(Meetup.title.ilike(like) | Meetup.game.ilike(like) | Meetup.description.ilike(like))
    if game:
        stmt = stmt.where(Meetup.game.ilike(game.strip()))
    if location:
        stmt = stmt.where(Meetup.location.ilike(f"%{location.strip()}%"))
    if when == "upcoming":
        stmt = stmt.where(Meetup.starts_at > now).order_by(Meetup.starts_at.asc())
    elif when == "past":
        stmt = stmt.where(Meetup.starts_at <= now).order_by(Meetup.starts_at.desc())
    else:
        stmt = stmt.order_by(Meetup.starts_at.desc())
    if only_open:
        stmt = stmt.where(count < Meetup.max_players, Meetup.starts_at > now)

    joined_ids: set[int] = set()
    if user is not None:
        joined_ids = set(db.scalars(select(Participant.meetup_id).where(Participant.user_id == user.id)))
        if scope == "organizing":
            stmt = stmt.where(Meetup.organizer_id == user.id)
        elif scope == "joined":
            stmt = stmt.where(Meetup.id.in_(joined_ids or {-1}), Meetup.organizer_id != user.id)
        elif scope == "played":
            stmt = stmt.where(Meetup.id.in_(joined_ids or {-1}))

    return [MeetupOut(**_to_out(m, players, user, m.id in joined_ids)) for m, players in db.execute(stmt)]


def list_games(db: Session) -> list[str]:
    return list(db.scalars(select(Meetup.game).distinct().order_by(Meetup.game)))


def get_meetup(db: Session, meetup_id: int, user: User | None) -> MeetupDetailOut:
    return _detail(db, meetup_id, user)


def create_meetup(db: Session, user: User, data: MeetupIn) -> MeetupDetailOut:
    meetup = Meetup(**data.model_dump(), organizer_id=user.id)
    db.add(meetup)
    db.flush()
    db.add(Participant(meetup_id=meetup.id, user_id=user.id))
    db.commit()
    events.publish(meetup.id, "created")
    return _detail(db, meetup.id, user)


def update_meetup(db: Session, user: User, meetup_id: int, data: MeetupIn) -> MeetupDetailOut:
    meetup = _lock(db, meetup_id)
    if not _can_manage(meetup, user):
        raise Forbidden("Only the organiser can edit this meetup")
    if meetup.starts_at <= _now():
        raise Conflict("A meetup that has already started cannot be edited")
    players = _count(db, meetup_id)
    if data.max_players < players:
        raise Conflict(f"Player limit cannot be lower than the {players} players already joined")
    old_start = meetup.starts_at
    for field, value in data.model_dump().items():
        setattr(meetup, field, value)
    db.flush()
    if meetup.starts_at != old_start:
        db.execute(update(Participant).where(Participant.meetup_id == meetup_id).values(reminded_at=None))
    others = [uid for uid in _player_ids(db, meetup_id) if uid != user.id]
    queue(
        db,
        others,
        f"\u270F\uFE0F {describe(meetup)} was updated by the organiser.\n"
        f"\U0001F552 {local_time(meetup.starts_at)} \u00b7 \U0001F4CD {meetup.location}\n{meetup_link(meetup_id)}",
    )
    _promote(db, meetup)
    db.commit()
    events.publish(meetup_id, "updated")
    return _detail(db, meetup_id, user)


def delete_meetup(db: Session, user: User, meetup_id: int) -> None:
    meetup = _lock(db, meetup_id)
    if not _can_manage(meetup, user):
        raise Forbidden("Only the organiser can delete this meetup")
    affected = [uid for uid in _player_ids(db, meetup_id) + _waiting_ids(db, meetup_id) if uid != user.id]
    queue(db, affected, f"\u274C {describe(meetup)} on {local_time(meetup.starts_at)} was cancelled by the organiser.")
    db.delete(meetup)
    db.commit()
    events.publish(meetup_id, "deleted")


def join_meetup(db: Session, user: User, meetup_id: int) -> MeetupDetailOut:
    meetup = _lock(db, meetup_id)
    if meetup.starts_at <= _now():
        raise Conflict("This meetup has already started")
    if db.scalar(select(Participant.id).where(Participant.meetup_id == meetup_id, Participant.user_id == user.id)):
        raise Conflict("You have already joined this meetup")
    players = _count(db, meetup_id)
    if players >= meetup.max_players:
        raise Conflict("This meetup is full")
    if meetup.organizer_id != user.id:
        queue(
            db,
            [meetup.organizer_id],
            f"\U0001F44B {user.username} joined {describe(meetup)} ({players + 1}/{meetup.max_players} players).\n{meetup_link(meetup_id)}",
        )
    entry = _waitlist_entry(db, meetup_id, user.id)
    if entry is not None:
        db.delete(entry)
    db.add(Participant(meetup_id=meetup_id, user_id=user.id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise Conflict("You have already joined this meetup")
    events.publish(meetup_id, "joined")
    return _detail(db, meetup_id, user)


def leave_meetup(db: Session, user: User, meetup_id: int) -> MeetupDetailOut:
    meetup = _lock(db, meetup_id)
    if meetup.organizer_id == user.id:
        raise Conflict("The organiser cannot leave; delete the meetup instead")
    if meetup.starts_at <= _now():
        raise Conflict("You cannot leave a meetup that has already started")
    seat = db.scalar(select(Participant).where(Participant.meetup_id == meetup_id, Participant.user_id == user.id))
    if seat is None:
        raise NotFound("You are not a participant of this meetup")
    db.delete(seat)
    db.flush()
    promoted = _promote(db, meetup)
    names = list(db.scalars(select(User.username).where(User.id.in_(promoted)))) if promoted else []
    queue(
        db,
        [meetup.organizer_id],
        f"\U0001F6AA {user.username} left {describe(meetup)}."
        + (f" {', '.join(names)} took the seat from the waitlist." if names else "")
        + f"\n{meetup_link(meetup_id)}",
    )
    db.commit()
    events.publish(meetup_id, "left")
    return _detail(db, meetup_id, user)


def join_waitlist(db: Session, user: User, meetup_id: int) -> MeetupDetailOut:
    meetup = _lock(db, meetup_id)
    if meetup.starts_at <= _now():
        raise Conflict("This meetup has already started")
    if db.scalar(select(Participant.id).where(Participant.meetup_id == meetup_id, Participant.user_id == user.id)):
        raise Conflict("You have already joined this meetup")
    if _count(db, meetup_id) < meetup.max_players:
        raise Conflict("There are free seats, join the meetup directly")
    if _waitlist_entry(db, meetup_id, user.id) is not None:
        raise Conflict("You are already on the waitlist")
    db.add(WaitlistEntry(meetup_id=meetup_id, user_id=user.id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise Conflict("You are already on the waitlist")
    events.publish(meetup_id, "waitlist")
    return _detail(db, meetup_id, user)


def leave_waitlist(db: Session, user: User, meetup_id: int) -> MeetupDetailOut:
    _lock(db, meetup_id)
    entry = _waitlist_entry(db, meetup_id, user.id)
    if entry is None:
        raise NotFound("You are not on the waitlist")
    db.delete(entry)
    db.commit()
    events.publish(meetup_id, "waitlist")
    return _detail(db, meetup_id, user)
