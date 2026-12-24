import uuid as uuid_lib
from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class LearningClass(Base):
    __tablename__ = "learning_class"
    __table_args__ = (
        UniqueConstraint("coach_username", "learner_username", "skill", name="uq_learning_class"),
        CheckConstraint("request_from IN ('coach', 'learner')", name="ck_learning_class_request_from"),
        CheckConstraint("coach_status IN ('requested', 'pending', 'approve', 'reject')", name="ck_learning_class_coach_status"),
        CheckConstraint("learner_status IN ('requested', 'pending', 'approve', 'reject')", name="ck_learning_class_learner_status"),
        CheckConstraint("class_status IN ('pending', 'processing', 'reject', 'finish')", name="ck_learning_class_status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    uuid: Mapped[UUID] = mapped_column(Uuid, unique=True, default=uuid_lib.uuid4)
    coach_username: Mapped[str] = mapped_column(
        String(50), ForeignKey("coach_profile.username", ondelete="CASCADE", onupdate="CASCADE"), index=True
    )
    learner_username: Mapped[str] = mapped_column(
        String(50), ForeignKey("learner_profile.username", ondelete="CASCADE", onupdate="CASCADE"), index=True
    )
    skill: Mapped[str] = mapped_column(
        String(100), ForeignKey("skill.skill_name", ondelete="CASCADE", onupdate="CASCADE"), index=True
    )
    request_from: Mapped[str] = mapped_column(String(10))
    coach_status: Mapped[str] = mapped_column(String(20))
    learner_status: Mapped[str] = mapped_column(String(20))
    class_status: Mapped[str] = mapped_column(String(20), server_default="pending")
    create_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    update_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ClassComment(Base):
    __tablename__ = "class_comment"
    __table_args__ = (
        CheckConstraint("coach_score BETWEEN 1 AND 5", name="ck_class_comment_coach_score"),
        CheckConstraint("learner_score BETWEEN 1 AND 5", name="ck_class_comment_learner_score"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    uuid: Mapped[UUID] = mapped_column(Uuid, unique=True, default=uuid_lib.uuid4)
    learning_class_uuid: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("learning_class.uuid", ondelete="CASCADE"), unique=True
    )
    coach_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    learner_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    coach_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    learner_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    create_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    update_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class InviteRequest(BaseModel):
    username: str
    skill: str


class RespondRequest(BaseModel):
    action: Literal["approve", "reject"]


class CommentRequest(BaseModel):
    score: int
    description: str


class ClassPartner(BaseModel):
    username: str
    firstname: str
    lastname: str
    image_path: Optional[str] = None
    phone: Optional[str] = None


class ClassCommentData(BaseModel):
    coach_score: Optional[int] = None
    learner_score: Optional[int] = None
    coach_description: Optional[str] = None
    learner_description: Optional[str] = None


class LearningClassResponse(BaseModel):
    uuid: UUID
    skill: str
    skill_th: Optional[str] = None
    request_from: str
    coach_status: str
    learner_status: str
    class_status: str
    create_date: datetime
    update_date: datetime
    partner: ClassPartner
    comment: Optional[ClassCommentData] = None


class AdminLearningClassResponse(BaseModel):
    uuid: UUID
    skill: str
    skill_th: Optional[str] = None
    coach_username: str
    coach_name: str
    learner_username: str
    learner_name: str
    request_from: str
    coach_status: str
    learner_status: str
    class_status: str
    special: bool = False
    create_date: datetime
    update_date: datetime
    comment: Optional[ClassCommentData] = None