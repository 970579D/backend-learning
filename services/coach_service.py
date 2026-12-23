from collections import defaultdict
from uuid import UUID

from fastapi import UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models.coach_detail_model import CoachDetail, CoachRegisterRequest
from models.response_model import Response_Model
from models.skill_model import AssessmentResponse, AttemptData, CostRequest
from models.user_model import CoachProfile, NameRequest, User, UserResponse
from repositories.coach_repository import CoachRepository
from utils.image_storage import delete_avatar, save_avatar, ImageError
from services.otp_service import OtpService
from utils.email import normalize_email
from utils.phone import normalize_phone

MAX_ABOUT = 1000
MAX_COURSE = 2000
MIN_COST = 100
MAX_COST = 100000


class CoachService:

    def __init__(self):
        self.repository = CoachRepository()
        self.otp_service = OtpService()

    def find_user(self, db: Session, username: str) -> Response_Model[UserResponse]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        coach: User = self.repository.find_user(db, {"username": username}, isPassword=False)
        if coach is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        skills = self.repository.find_skills(db, username)

        result: UserResponse = UserResponse(
            username=coach.username,
            firstname=coach.firstname,
            lastname=coach.lastname,
            phone=coach.phone,
            status=coach.status,
            image_path=coach.image_path,
            create_date=coach.create_date,
            update_date=coach.update_date,
            skills=skills,
        )

        response.data = result
        return response

    def create(self, db: Session, req: CoachRegisterRequest) -> Response_Model[UserResponse]:
        response: Response_Model = Response_Model(status="success", message="User created successfully", code="user_created")

        existing_user = self.repository.find_user(db, {"username": req.username}, isPassword=False)
        if existing_user:
            response.status = "error"
            response.message = "User already exists"
            response.code = "user_exists"
            return response

        phone: str | None = normalize_phone(req.phone)
        if phone is None:
            response.status = "error"
            response.message = "Phone number must be 9 to 15 digits"
            response.code = "phone_invalid_min_9_max_15"
            return response

        email: str | None = normalize_email(req.email)
        if email is None:
            response.status = "error"
            response.message = "Email is invalid"
            response.code = "email_invalid"
            return response

        otp = self.otp_service.check_token(db, email, "coach", req.otp_token)
        if otp is None:
            response.status = "error"
            response.message = "Please verify your email first"
            response.code = "otp_required"
            return response

        about_coach: str = req.detail.about_coach.strip()
        if not about_coach:
            response.status = "error"
            response.message = "About coach is required"
            response.code = "about_required"
            return response

        if len(about_coach) > MAX_ABOUT:
            response.status = "error"
            response.message = f"About coach must be {MAX_ABOUT} characters or fewer"
            response.code = f"about_too_long_max_{MAX_ABOUT}"
            return response

        course_description: str = req.detail.course_description.strip()
        if not course_description:
            response.status = "error"
            response.message = "Course description is required"
            response.code = "course_required"
            return response

        if len(course_description) > MAX_COURSE:
            response.status = "error"
            response.message = f"Course description must be {MAX_COURSE} characters or fewer"
            response.code = f"course_too_long_max_{MAX_COURSE}"
            return response

        coach: CoachProfile = CoachProfile(
            username=req.username,
            password=req.password,
            firstname=req.firstname,
            lastname=req.lastname,
            phone=phone,
            email=email,
        )
        detail: CoachDetail = CoachDetail(
            username=req.username,
            about_coach=about_coach,
            course_description=course_description,
            place_to_coach=req.detail.place_to_coach,
            coaching_mode=req.detail.coaching_mode,
        )

        try:
            self.repository.create_with_detail(db, coach, detail)
        except IntegrityError:
            db.rollback()
            response.status = "error"
            response.message = "User already exists"
            response.code = "user_exists"
            return response

        self.otp_service.mark_used(db, otp)
        created: CoachProfile = self.repository.find_user(db, {"username": req.username}, isPassword=False)

        result: UserResponse = UserResponse(
            username=created.username,
            firstname=created.firstname,
            lastname=created.lastname,
            phone=created.phone,
            status=created.status,
            image_path=created.image_path,
            create_date=created.create_date,
            update_date=created.update_date,
            skills=[],
        )

        response.data = result
        return response

    def update_image(self, db: Session, username: str, file: UploadFile) -> Response_Model[dict]:
        response: Response_Model = Response_Model(status="success", message="Image updated successfully", code="image_updated")

        coach: User = self.repository.find_user(db, {"username": username}, isPassword=False)
        if coach is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        try:
            name = save_avatar(file)
        except ImageError as e:
            response.status = "error"
            response.message = str(e)
            response.code = e.code
            return response

        previous = coach.image_path
        if not self.repository.update_image(db, username, name):
            delete_avatar(name)
            response.status = "error"
            response.message = "Could not save image"
            response.code = "image_save_failed"
            return response

        delete_avatar(previous)
        response.data = {"username": username, "image_path": name}
        return response

    def delete_image(self, db: Session, username: str) -> Response_Model[dict]:
        response: Response_Model = Response_Model(status="success", message="Image removed", code="image_removed")

        coach: User = self.repository.find_user(db, {"username": username}, isPassword=False)
        if coach is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        previous = coach.image_path
        self.repository.update_image(db, username, None)
        delete_avatar(previous)

        response.data = {"username": username, "image_path": None}
        return response

    def update_cost(self, db: Session, username: str, req: CostRequest) -> Response_Model[dict]:
        response: Response_Model = Response_Model(status="success", message="Cost updated successfully", code="cost_updated")

        coach: User = self.repository.find_user(db, {"username": username}, isPassword=False)
        if coach is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        assessment = self.repository.find_assessment_by_skill(db, username, req.skill.strip())
        if assessment is None:
            response.status = "error"
            response.message = "Assessment does not exist"
            response.code = "assessment_not_found"
            return response

        if assessment.status != "pass":
            response.status = "error"
            response.message = "You can set the cost only for a skill you passed"
            response.code = "assessment_not_passed"
            return response

        if req.cost < MIN_COST or req.cost > MAX_COST:
            response.status = "error"
            response.message = f"Cost must be between {MIN_COST} and {MAX_COST}"
            response.code = f"cost_out_of_range_min_{MIN_COST}_max_{MAX_COST}"
            return response

        self.repository.update_cost(db, assessment, req.cost)
        response.data = {"skill": assessment.assessment_skill, "cost": assessment.cost}
        return response

    def update_name(self, db: Session, username: str, req: NameRequest) -> Response_Model[dict]:
        response: Response_Model = Response_Model(status="success", message="Name updated successfully", code="name_updated")

        coach: User = self.repository.find_user(db, {"username": username}, isPassword=False)
        if coach is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        firstname: str = req.firstname.strip()
        lastname: str = req.lastname.strip()
        if not firstname or not lastname:
            response.status = "error"
            response.message = "First name and last name are required"
            response.code = "names_required"
            return response

        if len(firstname) > 50 or len(lastname) > 50:
            response.status = "error"
            response.message = "Names must be 50 characters or fewer"
            response.code = "names_too_long_max_50"
            return response

        if not self.repository.update_name(db, username, firstname, lastname):
            response.status = "error"
            response.message = "Could not update name"
            response.code = "name_update_failed"
            return response

        response.data = {"username": username, "firstname": firstname, "lastname": lastname}
        return response

    def find_coach_assessment(self, db: Session, username: str) -> Response_Model[list[AssessmentResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        coach: User = self.repository.find_user(db, {"username": username}, isPassword=False)
        if coach is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        assessments = self.repository.find_assessment(db, username)
        if not assessments:
            response.data = []
            return response

        skill_by_uuid: dict[UUID, str] = {a.uuid: a.assessment_skill for a, *_ in assessments}
        attempts = self.repository.find_assessment_attempts(db, list(skill_by_uuid))

        attempt_data: dict[UUID, list[AttemptData]] = defaultdict(list)
        assessment_data: list[AssessmentResponse] = []

        for t, total_score in attempts:
            attempt_data[t.assessment_uuid].append(
                AttemptData(
                    id=t.id,
                    assessment_uuid=t.assessment_uuid,
                    assessment_skill=skill_by_uuid[t.assessment_uuid],
                    round_attempt=t.round_attempt,
                    score=t.score,
                    total_score=total_score or 100,
                    status=t.status,
                    create_date=t.create_date,
                    update_date=t.update_date,
                )
            )

        for a, category, skill_th, category_th, special in assessments:
            assessment_data.append(
                AssessmentResponse(
                    id=a.id,
                    uuid=a.uuid,
                    assessment_skill=a.assessment_skill,
                    assessment_skill_th=skill_th,
                    assessment_skill_category=category,
                    assessment_skill_category_th=category_th,
                    special=special,
                    status=a.status,
                    total_attempt=a.total_attempt,
                    cost=a.cost,
                    attemps=attempt_data.get(a.uuid, []),
                )
            )

        response.data = assessment_data
        return response