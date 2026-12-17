from datetime import datetime, timezone

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator


class MeetupIn(BaseModel):

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=3, max_length=120)
    game: str = Field(min_length=2, max_length=100)
    location: str = Field(min_length=2, max_length=150)
    description: str = Field(default="", max_length=2000)
    starts_at: AwareDatetime
    max_players: int = Field(ge=2, le=20)

    @field_validator("starts_at")
    @classmethod
    def must_be_in_future(cls, value: datetime) -> datetime:
        if value <= datetime.now(timezone.utc):
            raise ValueError("Start time must be in the future")
        return value


class PlayerOut(BaseModel):
    id: int
    username: str


class ParticipantOut(BaseModel):
    user: PlayerOut
    joined_at: datetime
    is_organizer: bool


class WaitlistOut(BaseModel):
    user: PlayerOut
    position: int
    joined_at: datetime


class MeetupOut(BaseModel):
    id: int
    title: str
    game: str
    location: str
    description: str
    starts_at: datetime
    max_players: int
    organizer: PlayerOut
    players_count: int
    spots_left: int
    is_full: bool
    is_past: bool
    joined: bool
    can_manage: bool
    created_at: datetime


class MeetupDetailOut(MeetupOut):
    participants: list[ParticipantOut]
    waitlist: list[WaitlistOut]
    waitlist_position: int | None
