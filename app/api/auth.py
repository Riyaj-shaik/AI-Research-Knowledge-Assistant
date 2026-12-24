"""
auth.py - Accounts and login.

Passwords are stored as bcrypt hashes. After login the browser holds a signed token (JWT)
in an HttpOnly cookie: page scripts cannot read it, and it is sent with every request,
including the PDF viewer's.
"""

import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import bcrypt
import jwt
from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.db import User, session, utc_now

COOKIE = "session"
LOGIN_DAYS = 7
DEMO_PDF = Path(__file__).parents[2] / "evaluation" / "documents" / "01_Leave_and_Attendance_Policy.pdf"

router = APIRouter(prefix="/auth", tags=["Accounts"])


class Credentials(BaseModel):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8)

    @field_validator("email")
    @classmethod
    def lowercase(cls, value: str) -> str:
        return value.lower()

    @field_validator("password")
    @classmethod
    def fits_bcrypt(cls, value: str) -> str:
        if len(value.encode()) > 72:  # bcrypt ignores everything after 72 bytes
            raise ValueError("Password is too long.")
        return value


class UserInfo(BaseModel):
    id: int
    email: str
    is_demo: bool


def _log_in(response: Response, user: User) -> UserInfo:
    expires = datetime.now(timezone.utc) + timedelta(days=LOGIN_DAYS)
    token = jwt.encode({"sub": str(user.id), "exp": expires}, settings.SECRET_KEY, algorithm="HS256")
    response.set_cookie(
        COOKIE,
        token,
        max_age=LOGIN_DAYS * 24 * 3600,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",  # Other websites cannot send requests as this user
    )
    return UserInfo(id=user.id, email=user.email, is_demo=user.is_demo)


def current_user(token: str = Cookie(default="", alias=COOKIE)) -> User:
    """The logged-in user. Every private route depends on this."""
    try:
        user_id = int(jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Please log in.")
    with session() as s:
        user = s.get(User, user_id)
    if not user:
        raise HTTPException(status_code=401, detail="Please log in.")
    return user


@router.post("/register", response_model=UserInfo, status_code=201, summary="Create an account")
def register(body: Credentials, response: Response):
    password_hash = bcrypt.hashpw(body.password.encode(), bcrypt.gensalt()).decode()
    try:
        with session() as s:
            user = User(email=body.email, password_hash=password_hash)
            s.add(user)
            s.flush()
    except IntegrityError:
        raise HTTPException(status_code=409, detail="This email already has an account. Log in instead.")
    return _log_in(response, user)


@router.post("/login", response_model=UserInfo, summary="Log in")
def login(body: Credentials, response: Response):
    with session() as s:
        user = s.scalar(select(User).where(User.email == body.email))
    if not user or not user.password_hash or not bcrypt.checkpw(body.password.encode(), user.password_hash.encode()):
        # The same message for both cases, so it does not reveal which emails have accounts.
        raise HTTPException(status_code=401, detail="Wrong email or password.")
    return _log_in(response, user)


@router.post("/demo", response_model=UserInfo, status_code=201, summary="Try the app without an account")
def demo(response: Response, background_tasks: BackgroundTasks):
    """A private temporary account with one sample PDF. Deleted after a day."""
    from app.api.routes.documents import process_document
    from app.services.document_store import document_store

    with session() as s:
        s.execute(delete(User).where(User.is_demo, User.created_at < utc_now() - timedelta(days=1)))
        user = User(email=f"demo-{uuid.uuid4()}", is_demo=True)
        s.add(user)
        s.flush()
    document = document_store.add(user.id, str(uuid.uuid4()), DEMO_PDF.name, DEMO_PDF.read_bytes())
    background_tasks.add_task(process_document, user.id, document["doc_id"])
    return _log_in(response, user)


@router.post("/logout", status_code=204, summary="Log out")
def logout(response: Response):
    response.delete_cookie(COOKIE)


@router.get("/me", response_model=UserInfo, summary="Who is logged in")
def me(user: User = Depends(current_user)):
    return UserInfo(id=user.id, email=user.email, is_demo=user.is_demo)
