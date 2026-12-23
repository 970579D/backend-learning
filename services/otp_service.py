import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy.orm import Session

from models.otp_model import EmailOtp, OtpRequest, OtpVerifyRequest, OtpVerifyResponse
from models.response_model import Response_Model
from repositories.otp_repository import OtpRepository
from utils.email import normalize_email
from utils.mailer import send_email

OTP_LENGTH = 6
OTP_EXPIRE_MINUTES = 5
OTP_RESEND_SECONDS = 60
OTP_MAX_PER_HOUR = 5
OTP_MAX_ATTEMPT = 5
OTP_TOKEN_MINUTES = 30


def hash_code(email: str, code: str) -> str:
    return hashlib.sha256(f"{email}:{code}".encode()).hexdigest()


class OtpService:

    def __init__(self):
        self.repository = OtpRepository()

    def request_code(self, db: Session, req: OtpRequest) -> Response_Model[dict]:
        response: Response_Model = Response_Model(status="success", message="Verification code sent", code="otp_sent")

        email = normalize_email(req.email)
        if email is None:
            response.status = "error"
            response.message = "Email is invalid"
            response.code = "email_invalid"
            return response

        if self.repository.email_exists(db, email, req.role):
            response.status = "error"
            response.message = "This email is already used"
            response.code = "email_exists"
            return response

        now = datetime.now(timezone.utc)
        purpose = f"register_{req.role}"
        latest = self.repository.find_latest(db, email, purpose)
        if latest and now - latest.create_date < timedelta(seconds=OTP_RESEND_SECONDS):
            response.status = "error"
            response.message = f"Please wait {OTP_RESEND_SECONDS} seconds before requesting a new code"
            response.code = f"otp_wait_max_{OTP_RESEND_SECONDS}"
            return response

        if self.repository.count_since(db, email, now - timedelta(hours=1)) >= OTP_MAX_PER_HOUR:
            response.status = "error"
            response.message = "Too many codes requested. Try again later"
            response.code = "otp_too_many"
            return response

        code = "".join(secrets.choice("0123456789") for _ in range(OTP_LENGTH))
        otp = self.repository.create(
            db,
            EmailOtp(
                email=email,
                purpose=purpose,
                code_hash=hash_code(email, code),
                expire_date=now + timedelta(minutes=OTP_EXPIRE_MINUTES),
            ),
        )

        try:
            send_email(
                email,
                "Learning App verification code / รหัสยืนยัน",
                f"รหัสยืนยันของคุณคือ {code} (ใช้ได้ {OTP_EXPIRE_MINUTES} นาที)\n"
                f"Your verification code is {code} (valid for {OTP_EXPIRE_MINUTES} minutes)",
            )
        except Exception:
            otp.used = True
            self.repository.save(db, otp)
            response.status = "error"
            response.message = "Could not send the email. Try again later"
            response.code = "otp_send_failed"
            return response

        response.data = {"email": email, "expire_minutes": OTP_EXPIRE_MINUTES, "resend_seconds": OTP_RESEND_SECONDS}
        return response

    def verify_code(self, db: Session, req: OtpVerifyRequest) -> Response_Model[OtpVerifyResponse]:
        response: Response_Model = Response_Model(status="success", message="Email verified", code="otp_verified")

        email = normalize_email(req.email)
        if email is None:
            response.status = "error"
            response.message = "Email is invalid"
            response.code = "email_invalid"
            return response

        otp = self.repository.find_latest(db, email, f"register_{req.role}")
        if otp is None:
            response.status = "error"
            response.message = "Request a verification code first"
            response.code = "otp_not_found"
            return response

        if otp.expire_date < datetime.now(timezone.utc):
            response.status = "error"
            response.message = "The code has expired. Request a new code"
            response.code = "otp_expired"
            return response

        if otp.attempt >= OTP_MAX_ATTEMPT:
            response.status = "error"
            response.message = "Too many wrong attempts. Request a new code"
            response.code = "otp_attempts"
            return response

        if otp.code_hash != hash_code(email, req.code.strip()):
            otp.attempt += 1
            self.repository.save(db, otp)
            response.status = "error"
            response.message = "The code is incorrect"
            response.code = "otp_invalid"
            return response

        otp.verified = True
        self.repository.save(db, otp)
        response.data = OtpVerifyResponse(otp_token=otp.uuid)
        return response

    def check_token(self, db: Session, email: str, role: str, token: str) -> EmailOtp | None:
        try:
            otp = self.repository.find_by_token(db, UUID(token))
        except ValueError:
            return None

        if (
            otp is None
            or otp.email != email
            or otp.purpose != f"register_{role}"
            or not otp.verified
            or otp.used
            or otp.update_date < datetime.now(timezone.utc) - timedelta(minutes=OTP_TOKEN_MINUTES)
        ):
            return None
        return otp

    def mark_used(self, db: Session, otp: EmailOtp) -> None:
        otp.used = True
        self.repository.save(db, otp)