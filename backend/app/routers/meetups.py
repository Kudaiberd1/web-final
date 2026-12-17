from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, get_optional_user
from app.models import User
from app.schemas.meetup import MeetupDetailOut, MeetupIn, MeetupOut
from app.services import meetup_service as svc

router = APIRouter(prefix="/api", tags=["meetups"])


@router.get("/meetups", response_model=list[MeetupOut])
def list_meetups(
    q: str | None = Query(None, max_length=100),
    game: str | None = Query(None, max_length=100),
    location: str | None = Query(None, max_length=150),
    when: svc.When = "upcoming",
    only_open: bool = False,
    scope: svc.Scope = "all",
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    return svc.list_meetups(db, user, q, game, location, when, only_open, scope)


@router.get("/games", response_model=list[str])
def list_games(db: Session = Depends(get_db)):
    return svc.list_games(db)


@router.post("/meetups", response_model=MeetupDetailOut, status_code=status.HTTP_201_CREATED)
def create_meetup(data: MeetupIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return svc.create_meetup(db, user, data)


@router.get("/meetups/{meetup_id}", response_model=MeetupDetailOut)
def get_meetup(meetup_id: int, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    return svc.get_meetup(db, meetup_id, user)


@router.put("/meetups/{meetup_id}", response_model=MeetupDetailOut)
def update_meetup(meetup_id: int, data: MeetupIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return svc.update_meetup(db, user, meetup_id, data)


@router.delete("/meetups/{meetup_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_meetup(meetup_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    svc.delete_meetup(db, user, meetup_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/meetups/{meetup_id}/join", response_model=MeetupDetailOut, status_code=status.HTTP_201_CREATED)
def join_meetup(meetup_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return svc.join_meetup(db, user, meetup_id)


@router.delete("/meetups/{meetup_id}/join", response_model=MeetupDetailOut)
def leave_meetup(meetup_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return svc.leave_meetup(db, user, meetup_id)


@router.post("/meetups/{meetup_id}/waitlist", response_model=MeetupDetailOut, status_code=status.HTTP_201_CREATED)
def join_waitlist(meetup_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return svc.join_waitlist(db, user, meetup_id)


@router.delete("/meetups/{meetup_id}/waitlist", response_model=MeetupDetailOut)
def leave_waitlist(meetup_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return svc.leave_waitlist(db, user, meetup_id)
