from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from models.request_model import LearnerRequestCreate, LearnerReviewRequest, ReviewRequest
from models.special_request_model import CoachInterestCreate, SpecialRequestCreate
from services.request_service import RequestService
router = APIRouter(prefix="/request", tags=["Request"])

request_service = RequestService()


@router.post("")
def create_request(req: LearnerRequestCreate, db: Session = Depends(get_db)):
    return request_service.create_request(db, req)

@router.get("/stats")
def request_stats(db: Session = Depends(get_db)):
    return request_service.request_stats(db)

@router.get("/learner/{username}")
def find_learner_requests(username: str, db: Session = Depends(get_db)):
    return request_service.find_learner_requests(db, username)

@router.get("/learner/{username}/match")
def find_learner_match(username: str, db: Session = Depends(get_db)):
    return request_service.find_learner_match(db, username)

@router.get("/learner/{username}/phone/{coach_username}")
def find_coach_phone(username: str, coach_username: str, skill: str = "", db: Session = Depends(get_db)):
    return request_service.find_coach_phone(db, username, coach_username, skill)

@router.get("/coach/{username}")
def find_request(username: str, db: Session = Depends(get_db)):
    return request_service.find_request(db, username)

@router.put("/learner/{username}/review/{coach_username}")
def save_review(username: str, coach_username: str, req: ReviewRequest, db: Session = Depends(get_db)):
    return request_service.save_review(db, username, coach_username, req)

@router.put("/coach/{username}/review/{learner_username}")
def save_learner_review(username: str, learner_username: str, req: LearnerReviewRequest, db: Session = Depends(get_db)):
    return request_service.save_learner_review(db, username, learner_username, req)

@router.get("/coach/{username}/phone/{request_uuid}")
def find_learner_phone(username: str, request_uuid: UUID, db: Session = Depends(get_db)):
    return request_service.find_learner_phone(db, username, request_uuid)

@router.post("/special")
def create_special_request(req: SpecialRequestCreate, db: Session = Depends(get_db)):
    return request_service.create_special_request(db, req)

@router.get("/special")
def find_all_special(db: Session = Depends(get_db)):
    return request_service.find_all_special(db)

@router.get("/special/learner/{username}")
def find_special_by_learner(username: str, db: Session = Depends(get_db)):
    return request_service.find_special_by_learner(db, username)

@router.put("/special/{request_uuid}/finding")
def start_finding(request_uuid: UUID, db: Session = Depends(get_db)):
    return request_service.start_finding(db, request_uuid)

@router.get("/special/coach/{username}")
def find_special_for_coach(username: str, db: Session = Depends(get_db)):
    return request_service.find_special_for_coach(db, username)

@router.post("/special/interest")
def create_interest(req: CoachInterestCreate, db: Session = Depends(get_db)):
    return request_service.create_interest(db, req)