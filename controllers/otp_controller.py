from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from models.otp_model import OtpRequest, OtpVerifyRequest
from services.otp_service import OtpService

router = APIRouter(prefix="/otp", tags=["OTP"])

otp_service = OtpService()


@router.post("/request")
def request_code(req: OtpRequest, db: Session = Depends(get_db)):
    return otp_service.request_code(db, req)


@router.post("/verify")
def verify_code(req: OtpVerifyRequest, db: Session = Depends(get_db)):
    return otp_service.verify_code(db, req)