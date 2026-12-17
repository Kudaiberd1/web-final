# TabletopMeet — Board Game Meetup Planner

CSS 225 Web Programming Fundamentals · Final project · **Topic 26** · Live: <https://tabletop.campus.codes>

Students organise board game meetups (game, place, time, player limit), and other students
join or leave them. The organiser takes the first seat and counts toward the limit. The
backend rejects duplicate participation, joining a full meetup and joining a meetup that has
already started, even when several people click **Join** at the same moment.

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS, vanilla JavaScript (ES modules, Fetch API, async/await) |
| Backend | Python 3.12, FastAPI, Pydantic v2 (routers / schemas / models / services) |
| Database | PostgreSQL 17, SQLAlchemy 2.x, Alembic migrations |
| Security | Argon2 password hashing, JWT (Bearer), backend ownership + role checks |
| Tests | pytest on a **separate** PostgreSQL test database, GitHub Actions CI |

## Features

- Register, log in and log out. A JWT is checked by the backend on every protected request.
- Meetup CRUD: create, view, edit and delete. Only the organiser (or an admin) can edit or delete.
- Join and leave, with a live participant list and a meeple seat map.
- Business rules: the organiser counts toward capacity; no duplicate seats; no joining full or
  past meetups; the organiser cannot leave; the limit cannot drop below current players.
- Filters by search text, game, location, upcoming/past/all and "free seats only". Filters are
  kept in the URL so a view can be shared.
- **Waitlist with automatic promotion.** A full meetup offers "Join waitlist". When a player leaves,
  or the organiser raises the limit, the first person in line gets the seat automatically, in the same
  locked transaction, so a seat is never lost or given twice.
- **Live updates (Server-Sent Events).** Seat counts, players and the waitlist update in every open
  browser the moment anything changes, with no reload. A promoted player sees "A seat opened up. You're in!".
- **Telegram reminder bot.** Connect Telegram from "My meetups" (a single-use, 15-minute link). The bot
  reminds every player an hour before a meetup, tells you the moment a waitlist seat is yours, tells the
  organiser who joined or left, and tells players about edits and cancellations. Commands: `/my`, `/stop`.
  Messages are written to a `notifications` table in the same transaction as the change (an *outbox*),
  and a separate `bot` container sends them, so a Telegram outage never breaks the website.
- "My meetups": Hosting, Joined and History tabs.
- Loading skeletons, empty states, error states with retry, toasts and field-level validation messages.
- Extras: neo-brutalist design system, live countdown, **Add to calendar (.ics)**, copy link, responsive layout,
  keyboard-friendly tabs, skip link, `prefers-reduced-motion` support.

## Architecture

```
Browser (vanilla JS)  ──fetch + Bearer JWT──▶  FastAPI routers ─▶ services (business rules)
       ▲                                           │ Pydantic v2 validation      │
       └──────────── JSON response ◀───────────────┘                    SQLAlchemy 2 ─▶ PostgreSQL
```

```
backend/
  app/
    main.py            FastAPI app, error handler, serves /frontend
    config.py          settings from environment / backend/.env
    db.py              engine, session, Base
    security.py        Argon2 hashing, JWT create/verify
    deps.py            get_current_user (JWT -> User)
    models/            users, meetups, participants (SQLAlchemy)
    schemas/           Pydantic request/response models
    services/          business logic: auth_service, meetup_service
    routers/           /api/auth, /api/meetups, /api/games
  alembic/             migrations
  tests/               pytest (auth, meetups, DB constraints)
  seed.py              demonstration data
frontend/
  *.html, css/styles.css
  js/api.js            fetch wrapper (status checks, error parsing)
  js/session.js        token storage, logout
  js/ui.js             safe DOM helpers, UI states, cards
  js/pages/*.js        one script per page
docs/                  ER diagram (draw.io + PNG), AI-use statement, manual test checklist
```

## ER diagram

![ER diagram](docs/erd.png)

You can edit it in [diagrams.net](https://app.diagrams.net) (File → Open → `docs/erd.drawio`).

```mermaid
erDiagram
  USERS ||--o{ MEETUPS : organises
  USERS ||--o{ PARTICIPANTS : "takes seat"
  MEETUPS ||--o{ PARTICIPANTS : has
  MEETUPS ||--o{ WAITLIST_ENTRIES : "has waiting"
  USERS ||--o{ WAITLIST_ENTRIES : "waits"
  USERS {
    int id PK
    string email UK
    string username UK
    string password_hash
    string role
  }
  MEETUPS {
    int id PK
    string title
    string game
    string location
    text description
    timestamptz starts_at
    int max_players
    int organizer_id FK
  }
  PARTICIPANTS {
    int id PK
    int meetup_id FK
    int user_id FK
    timestamptz joined_at
  }
  USERS ||--o{ NOTIFICATIONS : receives
  WAITLIST_ENTRIES {
    int id PK
    int meetup_id FK
    int user_id FK
    timestamptz created_at
  }
  NOTIFICATIONS {
    int id PK
    int user_id FK
    text text
    timestamptz sent_at
  }
```

## API

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/auth/register` | – | Create an account; returns a JWT |
| POST | `/api/auth/login` | – | Log in; returns a JWT |
| GET | `/api/auth/me` | yes | Current user |
| GET | `/api/meetups` | optional | List with filters `q, game, location, when, only_open, scope` |
| GET | `/api/games` | – | Distinct game names |
| POST | `/api/meetups` | yes | Create; the organiser is auto-joined |
| GET | `/api/meetups/{id}` | optional | Details + participants + waitlist |
| PUT | `/api/meetups/{id}` | organiser/admin | Update |
| DELETE | `/api/meetups/{id}` | organiser/admin | Delete |
| POST | `/api/meetups/{id}/join` | yes | Join (409 if full, past or duplicate) |
| DELETE | `/api/meetups/{id}/join` | yes | Leave; the first person on the waitlist takes the seat |
| POST | `/api/meetups/{id}/waitlist` | yes | Join the waitlist (409 if seats are free, past or duplicate) |
| DELETE | `/api/meetups/{id}/waitlist` | yes | Leave the waitlist |
| GET | `/api/events` | – | Server-Sent Events stream: `{"meetup_id", "type"}` on every change |
| POST | `/api/telegram/link` | yes | One-time `t.me/<bot>?start=<code>` link (503 if the bot is not configured) |
| DELETE | `/api/telegram/link` | yes | Disconnect Telegram |

Interactive docs: <http://localhost:8000/docs> · deployed: <https://tabletop.campus.codes/docs>

## Setup

### Option A: Docker (one command)

```bash
cp .env.example .env              # then set POSTGRES_PASSWORD and JWT_SECRET
docker compose up --build
```

Open <http://localhost:8000>. This runs migrations and loads demo data automatically.

Optional Telegram bot: create a bot with [@BotFather](https://t.me/BotFather), put `TELEGRAM_BOT_TOKEN`
and `TELEGRAM_BOT_USERNAME` in `.env`, and run `docker compose up -d`. Without a token the `bot`
container stays idle and the rest of the app works normally.

### Option B: Local Python + PostgreSQL in Docker

```bash
cp .env.example .env              # set POSTGRES_PASSWORD and JWT_SECRET
docker compose up -d db           # PostgreSQL on localhost:5433 (+ meetups_test DB)

cd backend
cp .env.example .env              # use the same password; generate a JWT secret:
python -c "import secrets; print(secrets.token_urlsafe(48))"
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python seed.py
uvicorn app.main:app --reload
```

Open <http://localhost:8000>. The frontend is served by FastAPI from the same origin.

### Demo accounts

All demo accounts use the password `Password123!`. They are fake demonstration users with no real personal data.

| Email | Role |
|---|---|
| alice@example.com | organiser of several meetups |
| bob@example.com, carol@example.com, dan@example.com | players |
| admin@example.com | admin (can edit or delete any meetup) |

## Tests

The tests run against `TEST_DATABASE_URL` (the `meetups_test` database). They refuse to run if it
is the main database. The schema is built with the real Alembic migrations, and tables are
emptied after every test.

```bash
cd backend
pytest -v
```

There are 43 tests. They cover registration and login (success, duplicates, wrong password),
protected requests without a token or with a forged one, Argon2 hashing, meetup CRUD, another
user's edit or delete rejected (403), invalid input rejected (422), duplicate, full and past joins
rejected (409), leave and rejoin, the organiser not being able to leave, filters, database
constraints, migrations staying in sync with the models, and **10 concurrent joins competing for
the last seat, where exactly one wins** (`SELECT … FOR UPDATE`), the waitlist (positions,
duplicates, promotion on leave and on a raised limit), the live event feed, and the Telegram bot
(single-use link codes, private chats only, reminders sent once, outbox delivery, blocked users unlinked)
using a fake Telegram client. CI runs the same suite on every
push and pull request.

See [docs/MANUAL_TESTS.md](docs/MANUAL_TESTS.md) for the browser checklist.

## Security notes

- Passwords are stored only as Argon2 hashes. A login with an unknown email takes the same time
  as one with a wrong password.
- User identity comes only from the verified JWT. The backend never trusts a user id or role sent by the frontend.
- Ownership and role checks happen in the service layer (403). Limits are protected by database
  constraints (`UNIQUE(meetup_id, user_id)`, `CHECK max_players BETWEEN 2 AND 20`) and row locks.
- User text is rendered with `textContent` only (no `innerHTML`), so stored XSS is not possible.
- Secrets live only in `.env` files, which are git-ignored. `.env.example` files contain placeholders.
- Error responses are short JSON messages without stack traces.

## Team and contributions

| Student | GitHub | Primary responsibility | Main files |
|---|---|---|---|
| Student 1: Aibar Amangeldi | @amangeldiaibar | Database models, relationships, migrations, ERD, DB tests, demo data | `backend/app/models/`, `backend/app/db.py`, `backend/alembic/`, `backend/seed.py`, `backend/tests/test_db_constraints.py`, `docs/erd.*` |
| Student 2: Kudaiberdi Zainiev (maintainer) | @Kudaiberd1 | Backend CRUD, business rules, ownership checks, API tests, repo setup, CI, code review and merging | `backend/app/{routers,schemas,services}/`, `security.py`, `deps.py`, `main.py`, `backend/tests/test_auth.py`, `test_meetups.py` |
| Student 3: Alikhan Kuatov | @neAkN | Frontend pages, forms, responsive styling, accessibility, design system | `frontend/*.html`, `frontend/css/`, `frontend/js/theme.js`, `frontend/assets/` |
| Student 4: Khalid Elamin | @Khalid-X | Frontend API and auth integration, UI states, integration checks, README | `frontend/js/api.js`, `session.js`, `ui.js`, `ics.js`, `frontend/js/pages/`, `README.md`, `docs/MANUAL_TESTS.md` |

Every member reviewed at least one other member's pull request.

## AI-use statement

See [docs/AI_USE.md](docs/AI_USE.md).
