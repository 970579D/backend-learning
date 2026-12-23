from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from sqlalchemy import BigInteger, Column, String, DateTime, text
from sqlalchemy.orm import Mapped, relationship

from models.skill_model import coach_skill

from database import Base

class User(Base):
    __abstract__ = True

    id: Mapped[int] = Column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )

    username: Mapped[str] = Column(
        String(50),
        nullable=False,
        unique=True,
    )

    password: Mapped[str] = Column(
        String(255),
        nullable=False,
    )

    firstname: Mapped[str] = Column(
        String(50),
        nullable=False,
    )

    lastname: Mapped[str] = Column(
        String(50),
        nullable=False,
    )

    phone: Mapped[Optional[str]] = Column(
        String(20),
        nullable=True,
    )

    email: Mapped[Optional[str]] = Column(
        String(255),
        nullable=True,
        unique=True,
    )

    image_path: Mapped[str] = Column(
        String(255),
        nullable=True,
    )

    create_date: Mapped[datetime] = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    update_date: Mapped[datetime] = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    )

class CoachProfile(User):
    __tablename__ = "coach_profile"

    status: Mapped[str] = Column(String(20), nullable=False, server_default=text("'active'"))
    
    skills: Mapped[set["Skill"]] = relationship(
            secondary=coach_skill,
            back_populates="coaches",
            passive_deletes=True
    )


class Learner(User):
    __tablename__ = "learner_profile"

class AdminProfile(User):
    __tablename__ = "admin_profile"

class UserRequest(BaseModel):
    username: str
    password: str
    firstname: str
    lastname: str

class Image(BaseModel):
    username: str
    image_path: str | None = None

class UserResponse(BaseModel):
    username: str
    firstname: str
    lastname: str
    status: str | None = None
    phone: Optional[str] = None
    image_path: str | None = None
    create_date: datetime
    update_date: datetime
    skills: list[dict] | None = None

class NameRequest(BaseModel):
    firstname: str
    lastname: str

class LearnerResponse(BaseModel):
    username: str
    firstname: str
    lastname: str
    phone: Optional[str] = None
    image_path: Optional[str] = None
    create_date: datetime
    update_date: datetime