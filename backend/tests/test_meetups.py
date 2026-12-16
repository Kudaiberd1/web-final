from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from sqlalchemy import update

from app.db import SessionLocal
from app.models import Meetup, User
from app.services import meetup_service
from app.services.errors import Conflict
from tests.conftest import meetup_body


def create(client, headers, **overrides) -> dict:
    res = client.post("/api/meetups", json=meetup_body(**overrides), headers=headers)
    assert res.status_code == 201, res.text
    return res.json()


def make_past(db, meetup_id: int) -> None:
    db.execute(update(Meetup).where(Meetup.id == meetup_id).values(starts_at=datetime.now(timezone.utc) - timedelta(hours=1)))
    db.commit()


def test_create_meetup_success_organiser_takes_first_seat(client, register):
    alice = register("alice")
    m = create(client, alice)
    assert m["players_count"] == 1 and m["spots_left"] == 3
    assert m["participants"][0]["is_organizer"] is True
    assert m["can_manage"] is True

    listed = client.get("/api/meetups").json()
    assert [x["id"] for x in listed] == [m["id"]]


def test_update_and_delete_by_organiser(client, register):
    alice = register("alice")
    m = create(client, alice)
    res = client.put(f"/api/meetups/{m['id']}", json=meetup_body(title="Updated title"), headers=alice)
    assert res.status_code == 200 and res.json()["title"] == "Updated title"
    assert client.delete(f"/api/meetups/{m['id']}", headers=alice).status_code == 204
    assert client.get(f"/api/meetups/{m['id']}").status_code == 404


def test_other_user_cannot_modify_or_delete(client, register):
    alice, bob = register("alice"), register("bob")
    m = create(client, alice)
    assert client.put(f"/api/meetups/{m['id']}", json=meetup_body(title="Hacked"), headers=bob).status_code == 403
    assert client.delete(f"/api/meetups/{m['id']}", headers=bob).status_code == 403
    assert client.get(f"/api/meetups/{m['id']}").json()["title"] == "Friday Catan night"


def test_admin_can_delete_any_meetup(client, register, db):
    alice, admin = register("alice"), register("admin")
    db.execute(update(User).where(User.username == "admin").values(role="admin"))
    db.commit()
    m = create(client, alice)
    assert client.delete(f"/api/meetups/{m['id']}", headers=admin).status_code == 204


def test_invalid_input_rejected(client, register):
    alice = register("alice")
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    assert client.post("/api/meetups", json=meetup_body(starts_at=past), headers=alice).status_code == 422
    assert client.post("/api/meetups", json=meetup_body(max_players=1), headers=alice).status_code == 422
    assert client.post("/api/meetups", json=meetup_body(title="  "), headers=alice).status_code == 422


def test_join_and_duplicate_join_rejected(client, register):
    alice, bob = register("alice"), register("bob")
    m = create(client, alice)
    res = client.post(f"/api/meetups/{m['id']}/join", headers=bob)
    assert res.status_code == 201 and res.json()["players_count"] == 2 and res.json()["joined"] is True
    again = client.post(f"/api/meetups/{m['id']}/join", headers=bob)
    assert again.status_code == 409 and "already joined" in again.json()["detail"]
    assert client.post(f"/api/meetups/{m['id']}/join", headers=alice).status_code == 409


def test_join_full_meetup_rejected(client, register):
    alice, bob, carol = register("alice"), register("bob"), register("carol")
    m = create(client, alice, max_players=2)
    assert client.post(f"/api/meetups/{m['id']}/join", headers=bob).status_code == 201
    res = client.post(f"/api/meetups/{m['id']}/join", headers=carol)
    assert res.status_code == 409 and res.json()["detail"] == "This meetup is full"


def test_join_past_meetup_rejected(client, register, db):
    alice, bob = register("alice"), register("bob")
    m = create(client, alice)
    make_past(db, m["id"])
    res = client.post(f"/api/meetups/{m['id']}/join", headers=bob)
    assert res.status_code == 409 and "already started" in res.json()["detail"]


def test_leave_frees_seat_and_rejoin_works(client, register):
    alice, bob, carol = register("alice"), register("bob"), register("carol")
    m = create(client, alice, max_players=2)
    client.post(f"/api/meetups/{m['id']}/join", headers=bob)
    left = client.delete(f"/api/meetups/{m['id']}/join", headers=bob)
    assert left.status_code == 200 and left.json()["players_count"] == 1
    assert client.post(f"/api/meetups/{m['id']}/join", headers=carol).status_code == 201
    assert client.post(f"/api/meetups/{m['id']}/join", headers=bob).status_code == 409
    client.delete(f"/api/meetups/{m['id']}/join", headers=carol)
    assert client.post(f"/api/meetups/{m['id']}/join", headers=bob).status_code == 201


def test_organiser_cannot_leave_and_non_member_cannot_leave(client, register):
    alice, bob = register("alice"), register("bob")
    m = create(client, alice)
    assert client.delete(f"/api/meetups/{m['id']}/join", headers=alice).status_code == 409
    assert client.delete(f"/api/meetups/{m['id']}/join", headers=bob).status_code == 404


def test_player_limit_cannot_drop_below_current_players(client, register):
    alice, bob, carol = register("alice"), register("bob"), register("carol")
    m = create(client, alice)
    client.post(f"/api/meetups/{m['id']}/join", headers=bob)
    client.post(f"/api/meetups/{m['id']}/join", headers=carol)
    res = client.put(f"/api/meetups/{m['id']}", json=meetup_body(max_players=2), headers=alice)
    assert res.status_code == 409


def test_filters_and_scopes(client, register, db):
    alice, bob = register("alice"), register("bob")
    catan = create(client, alice)
    chess = create(client, bob, title="Chess club", game="Chess", max_players=2)
    old = create(client, bob, title="Old game", game="Uno")
    make_past(db, old["id"])
    client.post(f"/api/meetups/{chess['id']}/join", headers=alice)

    ids = lambda res: {m["id"] for m in res.json()}
    assert ids(client.get("/api/meetups")) == {catan["id"], chess["id"]}
    assert ids(client.get("/api/meetups?when=past")) == {old["id"]}
    assert ids(client.get("/api/meetups?game=chess")) == {chess["id"]}
    assert ids(client.get("/api/meetups?q=catan")) == {catan["id"]}
    assert ids(client.get("/api/meetups?only_open=true")) == {catan["id"]}
    assert ids(client.get("/api/meetups?scope=organizing&when=all", headers=alice)) == {catan["id"]}
    assert ids(client.get("/api/meetups?scope=joined", headers=alice)) == {chess["id"]}
    assert ids(client.get("/api/meetups?scope=played&when=all", headers=bob)) == {chess["id"], old["id"]}
    assert client.get("/api/games").json() == ["Catan", "Chess", "Uno"]


def test_concurrent_joins_never_exceed_capacity(client, register, db):
    organiser = register("host")
    m = create(client, organiser, max_players=2)
    for i in range(10):
        register(f"player{i}")
    users = db.query(User).filter(User.username.like("player%")).all()

    def attempt(user_id: int) -> bool:
        session = SessionLocal()
        try:
            meetup_service.join_meetup(session, session.get(User, user_id), m["id"])
            return True
        except Conflict:
            return False
        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(attempt, [u.id for u in users]))

    assert results.count(True) == 1
    assert client.get(f"/api/meetups/{m['id']}").json()["players_count"] == 2
