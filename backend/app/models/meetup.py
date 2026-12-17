from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.user import User


class Meetup(Base):
    __tablename__ = "meetups"
    __table_args__ = (
        CheckConstraint("max_players BETWEEN 2 AND 20", name="ck_meetups_max_players"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    game: Mapped[str] = mapped_column(String(100), index=True)
    location: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    max_players: Mapped[int] = mapped_column(Integer)
    organizer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    organizer: Mapped[User] = relationship()
    participants: Mapped[list["Participant"]] = relationship(
        back_populates="meetup",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Participant.joined_at",
    )
    waitlist: Mapped[list["WaitlistEntry"]] = relationship(
        back_populates="meetup",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="WaitlistEntry.id",
    )
