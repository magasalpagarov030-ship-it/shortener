import enum
import datetime as dt
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Text,
)
from sqlalchemy.orm import relationship

from .database import Base


class AuthStatus(str, enum.Enum):
    pending = "pending"
    confirmed = "confirmed"
    expired = "expired"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    telegram_id = Column(String(64), unique=True, nullable=False)
    username = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=dt.datetime.utcnow, nullable=False)
    links = relationship("ShortLink", back_populates="owner")


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id = Column(Integer, primary_key=True)
    code = Column(String(64), unique=True, nullable=False, index=True)
    status = Column(Enum(AuthStatus), default=AuthStatus.pending, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=dt.datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    user = relationship("User")


class ShortLink(Base):
    __tablename__ = "short_links"
    __table_args__ = (UniqueConstraint("slug"),)

    id = Column(Integer, primary_key=True)
    slug = Column(String(32), nullable=False, unique=True)
    target_url = Column(Text, nullable=False)
    created_at = Column(DateTime, default=dt.datetime.utcnow, nullable=False)
    click_count = Column(Integer, default=0, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    owner = relationship("User", back_populates="links")


class BotState(Base):
    __tablename__ = "bot_state"

    id = Column(Integer, primary_key=True, default=1)
    last_update_id = Column(Integer, default=0, nullable=False)
    running = Column(Boolean, default=True, nullable=False)

