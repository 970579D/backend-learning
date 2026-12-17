import uuid as uuid_lib
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class LearnerRequest(Base):
    __tablename__ = "learner_request"
    __table_args__ = (UniqueConstraint("username", "skill", name="uq_learner_request"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    uuid: Mapped[UUID] = mapped_column(Uuid, unique=True, default=uuid_lib.uuid4)
    username: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("learner_profile.username", ondelete="CASCADE", onupdate="CASCADE"),
        index=True,
    )
    skill: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("skill.skill_name", ondelete="CASCADE", onupdate="CASCADE"),
        index=True,
    )
    description: Mapped[str] = mapped_column(Text, server_default="")
    create_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    update_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class LearnerRequestCreate(BaseModel):
    username: str
    skill: str
    description: str = ""


class RequirementResponse(BaseModel):
    level: str
    learning_for: str
    day: str
    time: str
    priority: str
    learning_mode: str
    place_to_learn: str
    province: str


class LearnerInfo(BaseModel):
    username: str
    firstname: str
    lastname: str
    image_path: Optional[str] = None


class LearnerRequestResponse(BaseModel):
    uuid: UUID
    skill: str
    description: str
    create_date: datetime


class MatchRequestResponse(BaseModel):
    uuid: UUID
    skill: str
    skill_th: Optional[str] = None
    description: str
    create_date: datetime
    learner: LearnerInfo
    requirement: Optional[RequirementResponse] = None
    phone: Optional[str] = None
    viewed: bool = False
    review_score: Optional[int] = None
    review_description: Optional[str] = None


class MatchCoachResponse(BaseModel):
    username: str
    firstname: str
    lastname: str
    image_path: Optional[str] = None
    about_coach: Optional[str] = None
    course_description: Optional[str] = None
    cost: Optional[int] = None
    place_to_coach: Optional[str] = None
    coaching_mode: Optional[str] = None
    best_score: int
    best_total_score: int
    best_percent: int
    total_attempt: int
    phone: Optional[str] = None
    viewed: bool = False
    review_score: Optional[int] = None
    review_description: Optional[str] = None


class LearnerMatchResponse(BaseModel):
    uuid: UUID
    skill: str
    description: str
    create_date: datetime
    coaches: list[MatchCoachResponse] = []


class PhoneResponse(BaseModel):
    username: str
    phone: Optional[str] = None

class LearnerMatchResponse(BaseModel):
    uuid: UUID
    skill: str
    skill_th: Optional[str] = None
    description: str
    create_date: datetime
    special: bool = False
    coaches: list[MatchCoachResponse] = []


class RequestStatResponse(BaseModel):
    skill: str
    skill_th: Optional[str] = None
    total: int


class LearnerViewCoach(Base):
    __tablename__ = "learner_view_coach"
    __table_args__ = (
        UniqueConstraint("learner_username", "coach_username", "skill", name="uq_learner_view_coach"),
        CheckConstraint("coach_score BETWEEN 1 AND 5", name="ck_learner_view_coach_score"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    uuid: Mapped[UUID] = mapped_column(Uuid, unique=True, default=uuid_lib.uuid4)
    learner_username: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("learner_profile.username", ondelete="CASCADE", onupdate="CASCADE"),
        index=True,
    )
    coach_username: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("coach_profile.username", ondelete="CASCADE", onupdate="CASCADE"),
        index=True,
    )
    skill: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("skill.skill_name", ondelete="CASCADE", onupdate="CASCADE"),
        index=True,
    )
    coach_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    create_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    update_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ReviewRequest(BaseModel):
    skill: str
    score: int
    description: str


class ReviewResponse(BaseModel):
    coach_username: str
    skill: str
    coach_score: int
    description: Optional[str] = None


class CoachViewLearner(Base):
    __tablename__ = "coach_view_learner"
    __table_args__ = (
        UniqueConstraint("coach_username", "learner_username", name="uq_coach_view_learner"),
        CheckConstraint("learner_score BETWEEN 1 AND 5", name="ck_coach_view_learner_score"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    uuid: Mapped[UUID] = mapped_column(Uuid, unique=True, default=uuid_lib.uuid4)
    coach_username: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("coach_profile.username", ondelete="CASCADE", onupdate="CASCADE"),
        index=True,
    )
    learner_username: Mapped[str] = mapped_column(
        String(50),
        ForeignKey("learner_profile.username", ondelete="CASCADE", onupdate="CASCADE"),
        index=True,
    )
    learner_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    create_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    update_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class LearnerReviewRequest(BaseModel):
    score: int
    description: str


class LearnerReviewResponse(BaseModel):
    learner_username: str
    learner_score: int
    description: Optional[str] = None