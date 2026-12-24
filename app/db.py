"""
db.py - Database connection and tables.

DATABASE_URL decides the database: PostgreSQL online, a local SQLite file by default.
"""

import os
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import JSON, ForeignKey, LargeBinary, String, Text, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, deferred, mapped_column, sessionmaker

from app.core.config import settings


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[Optional[str]] = mapped_column(String(100))  # Empty for demo visitors
    is_demo: Mapped[bool] = mapped_column(default=False)
    # Kept here, not counted from messages: clearing a chat must not reset the daily limit.
    usage_day: Mapped[str] = mapped_column(String(10), default="")
    usage_count: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(Text)
    # Stored here because free hosting deletes local files on every restart.
    # Deferred: loaded only when the PDF itself is needed.
    pdf: Mapped[bytes] = deferred(mapped_column(LargeBinary))
    size_kb: Mapped[float] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    total_pages: Mapped[int] = mapped_column(default=0)
    total_chunks: Mapped[int] = mapped_column(default=0)
    category: Mapped[Optional[str]] = mapped_column(String(100))
    category_confidence: Mapped[Optional[float]]
    query_count: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class Chunk(Base):
    __tablename__ = "chunks"

    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    page: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[bytes] = mapped_column(LargeBinary)  # float32 values


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[str] = mapped_column(String(100), index=True)
    role: Mapped[str] = mapped_column(String(10))
    content: Mapped[str] = mapped_column(Text)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


def _connect(url: str):
    # Hosts give postgres:// or postgresql:// addresses; SQLAlchemy also needs the driver name.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix):]
    if url.startswith("sqlite:///"):
        os.makedirs(os.path.dirname(url[len("sqlite:///"):]) or ".", exist_ok=True)
    # pool_pre_ping replaces connections that the host closed while the database slept.
    new_engine = create_engine(url, pool_pre_ping=True)
    if new_engine.dialect.name == "sqlite":
        # SQLite ignores foreign keys unless each connection asks for them.
        event.listen(new_engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"))
    return new_engine


engine = _connect(settings.DATABASE_URL)
_Session = sessionmaker(engine, expire_on_commit=False)


@contextmanager
def session():
    """One transaction: saved at the end, undone if anything fails."""
    with _Session.begin() as s:
        yield s


Base.metadata.create_all(engine)
