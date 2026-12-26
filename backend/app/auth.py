import hashlib
import secrets

from argon2 import PasswordHasher
from fastapi import Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import Token, User

hasher = PasswordHasher()
DIETS = {"veg", "jain", "eggetarian", "nonveg"}


def issue_token(db: Session, user: User) -> str:
    raw = secrets.token_urlsafe(32)
    db.add(Token(token_hash=hashlib.sha256(raw.encode()).hexdigest(), user_id=user.id))
    db.commit()
    return raw


def user_for_token(db: Session, raw: str) -> User | None:
    digest = hashlib.sha256(raw.encode()).hexdigest()
    row = db.scalar(select(Token).where(Token.token_hash == digest))
    return db.get(User, row.user_id) if row else None


def current_user(authorization: str | None = Header(default=None)) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")
    with SessionLocal() as db:
        user = user_for_token(db, authorization[7:].strip())
        if user is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        db.expunge(user)
        return user
