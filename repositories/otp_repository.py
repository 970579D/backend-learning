from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models.otp_model import EmailOtp
from models.user_model import CoachProfile, Learner


class OtpRepository:

    def email_exists(self, db: Session, email: str, role: str) -> bool:
        model = CoachProfile if role == "coach" else Learner
        return db.scalar(select(func.count(model.id)).where(func.lower(model.email) == email)) > 0

    def find_latest(self, db: Session, email: str, purpose: str) -> EmailOtp | None:
        return db.scalar(
            select(EmailOtp)
            .where(EmailOtp.email == email, EmailOtp.purpose == purpose, EmailOtp.used.is_(False))
            .order_by(EmailOtp.create_date.desc(), EmailOtp.id.desc())
            .limit(1)
        )

    def count_since(self, db: Session, email: str, since: datetime) -> int:
        return db.scalar(
            select(func.count(EmailOtp.id)).where(EmailOtp.email == email, EmailOtp.create_date >= since)
        ) or 0

    def find_by_token(self, db: Session, token: UUID) -> EmailOtp | None:
        return db.scalar(select(EmailOtp).where(EmailOtp.uuid == token))

    def create(self, db: Session, otp: EmailOtp) -> EmailOtp:
        db.add(otp)
        db.commit()
        db.refresh(otp)
        return otp

    def save(self, db: Session, otp: EmailOtp) -> None:
        db.commit()
        db.refresh(otp)  