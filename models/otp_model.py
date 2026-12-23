import uuid as uuid_lib
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class EmailOtp(Base):
    __tablename__ = "email_otp"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    uuid: Mapped[UUID] = mapped_column(Uuid, unique=True, default=uuid_lib.uuid4)
    email: Mapped[str] = mapped_column(String(255), index=True)
    purpose: Mapped[str] = mapped_column(String(30))
    code_hash: Mapped[str] = mapped_column(String(64))
    expire_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempt: Mapped[int] = mapped_column(Integer, server_default="0")
    verified: Mapped[bool] = mapped_column(Boolean, server_default="false")
    used: Mapped[bool] = mapped_column(Boolean, server_default="false")
    create_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    update_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class OtpRequest(BaseModel):
    email: str
    role: Literal["coach", "learner"]


class OtpVerifyRequest(BaseModel):
    email: str
    code: str
    role: Literal["coach", "learner"]


class OtpVerifyResponse(BaseModel):
    otp_token: UUID