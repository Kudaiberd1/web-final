from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Meetup, Participant, User
from app.security import hash_password

PASSWORD = "Password123!"
USERS = [("alice", "user"), ("bob", "user"), ("carol", "user"), ("dan", "user"), ("admin", "admin")]

MEETUPS = [
    ("Catan for beginners", "Catan", "Library, room 204", "We explain the rules. Snacks provided!", 26, 4, "alice", ["bob"]),
    ("Ticket to Ride: Europe", "Ticket to Ride", "Student Centre, 2nd floor", "Long game, ~2 hours.", 50, 5, "bob", ["carol"]),
    ("Chess blitz evening", "Chess", "Dormitory B lounge", "5-minute games, any level.", 74, 2, "carol", ["alice"]),
    ("Codenames party", "Codenames", "Main building, hall A", "Teams formed on the spot.", 98, 8, "alice", ["bob", "carol", "dan"]),
    ("Carcassonne & tea", "Carcassonne", "Cafe 'Meeple'", "Relaxed Sunday game.", 122, 4, "dan", []),
    ("Uno championship", "Uno", "Dormitory A, room 12", "Last week's game.", -48, 6, "bob", ["alice", "carol"]),
]


def run() -> None:
    db = SessionLocal()
    try:
        if db.scalar(select(User).where(User.email == "alice@example.com")):
            print("Demo data already present, nothing to do.")
            return
        hashed = hash_password(PASSWORD)
        users = {name: User(email=f"{name}@example.com", username=name, password_hash=hashed, role=role) for name, role in USERS}
        db.add_all(users.values())
        db.flush()

        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        for title, game, location, description, hours, limit, organiser, players in MEETUPS:
            meetup = Meetup(
                title=title, game=game, location=location, description=description,
                starts_at=now + timedelta(hours=hours), max_players=limit, organizer_id=users[organiser].id,
            )
            db.add(meetup)
            db.flush()
            for name in [organiser, *players]:
                db.add(Participant(meetup_id=meetup.id, user_id=users[name].id))
        db.commit()
        print(f"Seeded {len(USERS)} users and {len(MEETUPS)} meetups. Password: {PASSWORD}")
    finally:
        db.close()


if __name__ == "__main__":
    run()
