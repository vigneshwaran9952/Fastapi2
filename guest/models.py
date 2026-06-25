"""
models.py — SQLAlchemy ORM models (replaces Django models.py)
"""

from sqlalchemy import (
    Column, Integer, String, Boolean, Text, DateTime, ForeignKey, create_engine
)
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.sql import func
import os
from dotenv import load_dotenv

load_dotenv()

DB_URL = (
    f"postgresql+psycopg2://"
    f"{os.getenv('DB_USER', 'postgres')}:{os.getenv('DB_PASSWORD', 'postgres')}"
    f"@{os.getenv('DB_HOST', 'localhost')}:{os.getenv('DB_PORT', '5432')}"
    f"/{os.getenv('DB_NAME', 'Fanam_Gaurd_db')}"
)

engine = create_engine(DB_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ──────────────────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id           = Column(Integer, primary_key=True, index=True)
    name         = Column(String(255), nullable=False)
    email        = Column(String(255), unique=True, nullable=False, index=True)
    password     = Column(String(512), nullable=False)
    user_type    = Column(String(50), default="business")
    user_country = Column(String(100), nullable=True)
    sub_category = Column(String(255), nullable=True)
    country_code = Column(String(10), nullable=True)
    phone_number = Column(String(20), nullable=True)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())
    updated_at   = Column(DateTime(timezone=True), onupdate=func.now())


class RegulatoryUser(Base):
    __tablename__ = "regulatory_users"

    id           = Column(Integer, primary_key=True, index=True)
    name         = Column(String(255), nullable=False)
    email        = Column(String(255), unique=True, nullable=False, index=True)
    password     = Column(String(512), nullable=False)
    user_type    = Column(String(50), default="regulator")
    user_country = Column(String(100), nullable=True)
    sub_category = Column(String(255), nullable=True)
    country_code = Column(String(10), nullable=True)
    phone_number = Column(String(20), nullable=True)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())
    updated_at   = Column(DateTime(timezone=True), onupdate=func.now())


class UserSettings(Base):
    __tablename__ = "user_settings"

    id         = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    country    = Column(String(100), nullable=True)
    sector     = Column(String(255), nullable=True)
    language   = Column(String(100), default="English")


class GuestUserSettings(Base):
    __tablename__ = "guest_user_settings"

    id      = Column(Integer, primary_key=True, index=True)
    email   = Column(String(255), unique=True, nullable=False, index=True)
    country = Column(String(100), nullable=True)
    sector  = Column(String(255), nullable=True)

class GuestEmail(Base):
    __tablename__ = "guest_emails"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id           = Column(Integer, primary_key=True, index=True)
    user_email   = Column(String(255), nullable=False, index=True)
    session_id   = Column(String(100), unique=True, nullable=False, index=True)
    chat_history = Column(Text, default="[]")
    stm_context  = Column(Text, default="[]")
    title        = Column(String(255), default="New Chat")
    created_at   = Column(DateTime(timezone=True), server_default=func.now())
    updated_at   = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ComplianceRuleStatus(Base):
    __tablename__ = "compliance_rule_status"

    id           = Column(Integer, primary_key=True, index=True)
    name         = Column(String(255), nullable=True)
    user_email   = Column(String(255), nullable=False, index=True)
    sub_category = Column(String(255), nullable=False)
    user_country = Column(String(100), nullable=False)
    rule_id      = Column(String(100), nullable=False)
    rule_text    = Column(Text, nullable=True)
    completed    = Column(Boolean, default=False)
    last_updated = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Feedback(Base):
    __tablename__ = "feedback"

    id            = Column(Integer, primary_key=True, index=True)
    user_email    = Column(String(255), nullable=False, index=True)
    session_id    = Column(String(100), nullable=False)
    question      = Column(Text, nullable=True)
    answer        = Column(Text, nullable=True)
    feedback_type = Column(String(50), nullable=True)
    feedback_text = Column(Text, nullable=True)
    created_at    = Column(DateTime(timezone=True), server_default=func.now())


def create_tables():
    """Call once to create all tables."""
    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency for DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
