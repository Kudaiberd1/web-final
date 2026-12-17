from app.services import events
from tests.conftest import meetup_body
from tests.test_meetups import create, make_past


def full_meetup(client, register):
    alice, bob = register("alice"), register("bob")
    m = create(client, alice, max_players=2)
    assert client.post(f"/api/meetups/{m['id']}/join", headers=bob).status_code == 201
    return m, alice, bob


def test_waitlist_only_when_full(client, register):
    alice, bob = register("alice"), register("bob")
    m = create(client, alice, max_players=3)
    res = client.post(f"/api/meetups/{m['id']}/waitlist", headers=bob)
    assert res.status_code == 409
    assert "free seats" in res.json()["detail"]


def test_join_waitlist_positions_and_duplicates(client, register):
    m, alice, bob = full_meetup(client, register)
    carol, dan = register("carol"), register("dan")
    first = client.post(f"/api/meetups/{m['id']}/waitlist", headers=carol)
    assert first.status_code == 201 and first.json()["waitlist_position"] == 1
    second = client.post(f"/api/meetups/{m['id']}/waitlist", headers=dan)
    assert second.json()["waitlist_position"] == 2
    assert [w["user"]["username"] for w in second.json()["waitlist"]] == ["carol", "dan"]
    assert client.post(f"/api/meetups/{m['id']}/waitlist", headers=carol).status_code == 409
    assert client.post(f"/api/meetups/{m['id']}/waitlist", headers=bob).status_code == 409


def test_leaving_promotes_first_in_line(client, register):
    m, alice, bob = full_meetup(client, register)
    carol, dan = register("carol"), register("dan")
    client.post(f"/api/meetups/{m['id']}/waitlist", headers=carol)
    client.post(f"/api/meetups/{m['id']}/waitlist", headers=dan)

    res = client.delete(f"/api/meetups/{m['id']}/join", headers=bob)
    assert res.status_code == 200
    detail = client.get(f"/api/meetups/{m['id']}", headers=carol).json()
    assert detail["joined"] is True and detail["waitlist_position"] is None
    assert detail["players_count"] == 2
    assert [p["user"]["username"] for p in detail["participants"]] == ["alice", "carol"]
    assert [w["user"]["username"] for w in detail["waitlist"]] == ["dan"]


def test_raising_the_limit_promotes_waiting_players(client, register):
    m, alice, bob = full_meetup(client, register)
    carol, dan = register("carol"), register("dan")
    client.post(f"/api/meetups/{m['id']}/waitlist", headers=carol)
    client.post(f"/api/meetups/{m['id']}/waitlist", headers=dan)

    res = client.put(f"/api/meetups/{m['id']}", json=meetup_body(max_players=3), headers=alice)
    assert res.status_code == 200
    assert res.json()["players_count"] == 3
    assert [w["user"]["username"] for w in res.json()["waitlist"]] == ["dan"]


def test_leave_waitlist(client, register):
    m, alice, bob = full_meetup(client, register)
    carol = register("carol")
    assert client.delete(f"/api/meetups/{m['id']}/waitlist", headers=carol).status_code == 404
    client.post(f"/api/meetups/{m['id']}/waitlist", headers=carol)
    res = client.delete(f"/api/meetups/{m['id']}/waitlist", headers=carol)
    assert res.status_code == 200 and res.json()["waitlist"] == []


def test_waitlist_rejected_for_past_meetup_and_without_token(client, register, db):
    m, alice, bob = full_meetup(client, register)
    assert client.post(f"/api/meetups/{m['id']}/waitlist").status_code == 401
    make_past(db, m["id"])
    assert client.post(f"/api/meetups/{m['id']}/waitlist", headers=register("carol")).status_code == 409


def test_changes_are_published_as_live_events(client, register):
    alice, bob = register("alice"), register("bob")
    m = create(client, alice)
    seen = events.latest()
    client.post(f"/api/meetups/{m['id']}/join", headers=bob)
    client.delete(f"/api/meetups/{m['id']}/join", headers=bob)
    client.delete(f"/api/meetups/{m['id']}", headers=alice)
    assert [(mid, kind) for _, mid, kind in events.since(seen)] == [(m["id"], "joined"), (m["id"], "left"), (m["id"], "deleted")]
