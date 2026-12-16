from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import User
from app.schemas.auth import LoginIn, RegisterIn
from app.security import hash_password, verify_password
from app.services.errors import Conflict, Unauthorized


def register(db: Session, data: RegisterIn) -> User:
    email = data.email.lower()
    taken = db.scalar(select(User).where(or_(User.email == email, User.username.ilike(data.username))))
    if taken:
        raise Conflict("Email is already registered" if taken.email == email else "Username is taken")
    user = User(email=email, username=data.username, password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise Conflict("Email or username is already registered")
    return user


def authenticate(db: Session, data: LoginIn) -> User:
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if not verify_password(data.password, user.password_hash if user else None):
        raise Unauthorized("Incorrect email or password")
    return user
