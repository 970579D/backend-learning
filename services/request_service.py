from collections import defaultdict
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models.request_model import (
    LearnerInfo, LearnerMatchResponse, LearnerRequest, LearnerRequestCreate, LearnerRequestResponse,
    MatchCoachResponse, MatchRequestResponse, PhoneResponse, RequestStatResponse, RequirementResponse,
    LearnerReviewRequest, LearnerReviewResponse, LearnerViewCoach, ReviewRequest, ReviewResponse,
)
from models.requirement_model import LearnerRequirement
from models.response_model import Response_Model
from models.special_request_model import (
    AdminSpecialRequestResponse, LearnerSpecialRequest, SpecialExamResponse, SpecialRequestCreate, SpecialRequestResponse,
)
from repositories.request_repository import RequestRepository
from datetime import date as dt_date, datetime, time as dt_time, timezone
from zoneinfo import ZoneInfo
from models.special_request_model import (
        AdminSpecialRequestResponse, CoachInterest, CoachInterestCreate, CoachSpecialResponse,
        InterestedCoachResponse, LearnerSpecialRequest, SpecialRequestCreate, SpecialRequestResponse,
    )
MAX_DESCRIPTION = 500
MAX_NAME = 100
OTHER_CATEGORY = "Other"
INTEREST_TIMEZONE = ZoneInfo("Asia/Bangkok")
INTEREST_FIRST_MINUTE = 8 * 60
INTEREST_LAST_MINUTE = 21 * 60
PASS_PERCENT_ROUNDING = 100
MATCH_SPECIAL_STATUSES = ("finding_coach", "approved")
STAT_LIMIT = 10
REVIEW_MIN_SCORE = 1
REVIEW_MAX_SCORE = 5
MAX_REVIEW = 1000

class RequestService:

    def __init__(self):
        self.repository = RequestRepository()

    def request_stats(self, db: Session) -> Response_Model[list[RequestStatResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        rows = self.repository.count_requests_by_skill(db, STAT_LIMIT)
        response.data = [
            RequestStatResponse(skill=r.skill, skill_th=r.skill_name_th, total=r.total) for r in rows
        ]
        return response

    def to_learner_request(self, request: LearnerRequest) -> LearnerRequestResponse:
        return LearnerRequestResponse(
            uuid=request.uuid,
            skill=request.skill,
            description=request.description,
            create_date=request.create_date,
        )

    def to_special_response(self, request: LearnerSpecialRequest) -> SpecialRequestResponse:
        return SpecialRequestResponse(
            uuid=request.uuid,
            skill_name=request.skill_name,
            category=request.category,
            description=request.description,
            status=request.status,
            create_date=request.create_date,
        )

    def to_requirement(self, requirement: LearnerRequirement | None) -> RequirementResponse | None:
        if requirement is None:
            return None
        return RequirementResponse(
            level=requirement.level,
            learning_for=requirement.learning_for,
            day=requirement.day,
            time=requirement.time,
            priority=requirement.priority,
            learning_mode=requirement.learning_mode,
            place_to_learn=requirement.place_to_learn,
            province=requirement.province,
        )

    def best_scores(
        self, db: Session, skills: list[str], usernames: list[str]
    ) -> dict[tuple[str, str], tuple[int, int, int]]:
        best: dict[tuple[str, str], tuple[int, int, int]] = {}
        if not usernames:
            return best

        for username, skill, total_attempt, score, total in self.repository.find_scores(db, skills, usernames):
            total_score: int = total or 100
            current = best.get((username, skill))
            if current is None or score * current[1] > current[0] * total_score:
                best[(username, skill)] = (score, total_score, total_attempt)
        return best

    def create_request(self, db: Session, req: LearnerRequestCreate) -> Response_Model[LearnerRequestResponse]:
        response: Response_Model = Response_Model(
            status="success", message="Requested, waiting for coach response", code="skill_requested"
        )

        learner = self.repository.find_learner(db, req.username)
        if learner is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        skill: str = req.skill.strip()
        if not self.repository.skill_exists(db, skill):
            response.status = "error"
            response.message = "Skill does not exist"
            response.code = "skill_not_found"
            return response

        description: str = req.description.strip()
        if len(description) > MAX_DESCRIPTION:
            response.status = "error"
            response.message = f"Description must be {MAX_DESCRIPTION} characters or fewer"
            response.code = f"description_too_long_max_{MAX_DESCRIPTION}"
            return response

        try:
            request: LearnerRequest = self.repository.create_request(db, req.username, skill, description)
        except IntegrityError:
            db.rollback()
            response.status = "error"
            response.message = "You have already requested this skill"
            response.code = "already_requested"
            return response

        response.data = self.to_learner_request(request)
        return response

    def find_learner_requests(self, db: Session, username: str) -> Response_Model[list[LearnerRequestResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        learner = self.repository.find_learner(db, username)
        if learner is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        items: list[LearnerRequestResponse] = []
        for request in self.repository.find_learner_requests(db, username):
            items.append(self.to_learner_request(request))

        response.data = items
        return response

    def find_learner_match(self, db: Session, username: str) -> Response_Model[list[LearnerMatchResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        learner = self.repository.find_learner(db, username)
        if learner is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        requests: list[LearnerRequest] = self.repository.find_learner_requests(db, username)
        specials: list[LearnerSpecialRequest] = [
            s for s in self.repository.find_special_by_learner(db, username) if s.status in MATCH_SPECIAL_STATUSES
        ]

        skills: list[str] = list({r.skill for r in requests} | {s.skill_name for s in specials})
        rows = self.repository.find_matching_coaches(db, skills) if skills else []

        coaches_by_skill: dict[str, list] = defaultdict(list)
        for skill, coach, detail, cost in rows:
            coaches_by_skill[skill].append((coach, detail, cost))

        best = self.best_scores(db, skills, list({coach.username for _, coach, _, _ in rows}))
        skill_th: dict[str, str | None] = self.repository.find_skill_th(db, skills) if skills else {}
        views = self.repository.find_views(db, username)
        viewed: set[str] = {v.coach_username for v in views}
        reviews: dict[tuple[str, str], LearnerViewCoach] = {(v.coach_username, v.skill): v for v in views}

        def build_coaches(skill: str) -> list[MatchCoachResponse]:
            coaches: list[MatchCoachResponse] = []
            for coach, detail, cost in coaches_by_skill.get(skill, []):
                score, total_score, total_attempt = best.get((coach.username, skill), (0, 100, 0))
                coaches.append(
                    MatchCoachResponse(
                        username=coach.username,
                        firstname=coach.firstname,
                        lastname=coach.lastname,
                        image_path=coach.image_path,
                        about_coach=detail.about_coach if detail else None,
                        course_description=detail.course_description if detail else None,
                        cost=cost,
                        place_to_coach=detail.place_to_coach if detail else None,
                        coaching_mode=detail.coaching_mode if detail else None,
                        best_score=score,
                        best_total_score=total_score,
                        best_percent=round(score * PASS_PERCENT_ROUNDING / total_score) if total_score else 0,
                        total_attempt=total_attempt,
                        phone=coach.phone if coach.username in viewed else None,
                        viewed=coach.username in viewed,
                        review_score=reviews[(coach.username, skill)].coach_score if (coach.username, skill) in reviews else None,
                        review_description=reviews[(coach.username, skill)].description if (coach.username, skill) in reviews else None,
                    )
                )
            coaches.sort(key=lambda c: (-c.best_percent, c.firstname))
            return coaches

        matches: list[LearnerMatchResponse] = [
            LearnerMatchResponse(
                uuid=r.uuid,
                skill=r.skill,
                skill_th=skill_th.get(r.skill),
                description=r.description,
                create_date=r.create_date,
                special=False,
                coaches=build_coaches(r.skill),
            )
            for r in requests
        ]
        matches += [
            LearnerMatchResponse(
                uuid=s.uuid,
                skill=s.skill_name,
                skill_th=skill_th.get(s.skill_name),
                description=s.description,
                create_date=s.create_date,
                special=True,
                coaches=build_coaches(s.skill_name),
            )
            for s in specials
        ]
        matches.sort(key=lambda m: m.create_date, reverse=True)

        response.data = matches
        return response

    def find_request(self, db: Session, username: str) -> Response_Model[list[MatchRequestResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        coach = self.repository.find_coach(db, username)
        if coach is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        views = self.repository.find_learner_views(db, username)
        items: list[MatchRequestResponse] = []
        for request, learner, requirement, skill_th in self.repository.find_request(db, username):
            view = views.get(learner.username)
            items.append(
                MatchRequestResponse(
                    uuid=request.uuid,
                    skill=request.skill,
                    skill_th=skill_th,
                    description=request.description,
                    create_date=request.create_date,
                    learner=LearnerInfo(
                        username=learner.username,
                        firstname=learner.firstname,
                        lastname=learner.lastname,
                        image_path=learner.image_path,
                    ),
                    requirement=self.to_requirement(requirement),
                    phone=learner.phone if view else None,
                    viewed=view is not None,
                    review_score=view.learner_score if view else None,
                    review_description=view.description if view else None,
                )
            )

        response.data = items
        return response

    def find_learner_phone(self, db: Session, coach_username: str, request_uuid: UUID) -> Response_Model[PhoneResponse]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        coach = self.repository.find_coach(db, coach_username)
        if coach is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        request: LearnerRequest = self.repository.find_request_by_uuid(db, request_uuid)
        if request is None:
            response.status = "error"
            response.message = "Request does not exist"
            response.code = "request_not_found"
            return response

        if not self.repository.coach_has_skill(db, coach_username, request.skill):
            response.status = "error"
            response.message = "You have not passed this skill yet"
            response.code = "skill_not_passed"
            return response

        learner = self.repository.find_learner(db, request.username)
        if learner is None:
            response.status = "error"
            response.message = "Learner does not exist"
            response.code = "learner_not_found"
            return response

        self.repository.save_learner_view(db, coach_username, learner.username)
        response.data = PhoneResponse(username=learner.username, phone=learner.phone)
        return response

    def save_learner_review(
        self, db: Session, coach_username: str, learner_username: str, req: LearnerReviewRequest
    ) -> Response_Model[LearnerReviewResponse]:
        response: Response_Model = Response_Model(status="success", message="Review saved successfully", code="review_saved")

        view = self.repository.find_learner_view(db, coach_username, learner_username)
        if view is None:
            response.status = "error"
            response.message = "View the learner phone number before writing a review"
            response.code = "review_learner_not_allowed"
            return response

        if req.score < REVIEW_MIN_SCORE or req.score > REVIEW_MAX_SCORE:
            response.status = "error"
            response.message = f"Score must be between {REVIEW_MIN_SCORE} and {REVIEW_MAX_SCORE}"
            response.code = f"review_score_invalid_min_{REVIEW_MIN_SCORE}_max_{REVIEW_MAX_SCORE}"
            return response

        description = req.description.strip()
        if len(description) > MAX_REVIEW:
            response.status = "error"
            response.message = f"Review must be {MAX_REVIEW} characters or fewer"
            response.code = f"review_too_long_max_{MAX_REVIEW}"
            return response

        self.repository.save_learner_review(db, view, req.score, description or None)
        response.data = LearnerReviewResponse(
            learner_username=view.learner_username, learner_score=view.learner_score, description=view.description
        )
        return response

    def find_coach_phone(
        self, db: Session, learner_username: str, coach_username: str, skill: str = ""
    ) -> Response_Model[PhoneResponse]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        learner = self.repository.find_learner(db, learner_username)
        if learner is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        coach = self.repository.find_coach(db, coach_username)
        if coach is None:
            response.status = "error"
            response.message = "Coach does not exist"
            response.code = "coach_not_found"
            return response

        if not (
            self.repository.learner_requested_coach_skill(db, learner_username, coach_username)
            or self.repository.learner_special_matches_coach(
                db, learner_username, coach_username, MATCH_SPECIAL_STATUSES
            )
        ):
            response.status = "error"
            response.message = "This coach does not match your requests"
            response.code = "coach_not_matched"
            return response

        if skill.strip():
            self.repository.save_view(db, learner_username, coach_username, skill.strip())
        response.data = PhoneResponse(username=coach.username, phone=coach.phone)
        return response

    def save_review(
        self, db: Session, learner_username: str, coach_username: str, req: ReviewRequest
    ) -> Response_Model[ReviewResponse]:
        response: Response_Model = Response_Model(status="success", message="Review saved successfully", code="review_saved")

        skill = req.skill.strip()
        if not self.repository.has_viewed_coach(db, learner_username, coach_username):
            response.status = "error"
            response.message = "View the coach phone number before writing a review"
            response.code = "review_not_allowed"
            return response

        if self.repository.find_skill(db, skill) is None:
            response.status = "error"
            response.message = "Skill does not exist"
            response.code = "skill_not_found"
            return response

        learner_skills = {r.skill for r in self.repository.find_learner_requests(db, learner_username)} | {
            s.skill_name
            for s in self.repository.find_special_by_learner(db, learner_username)
            if s.status in MATCH_SPECIAL_STATUSES
        }
        if skill not in learner_skills or not self.repository.coach_has_skill(db, coach_username, skill):
            response.status = "error"
            response.message = "This coach does not match your request for this skill"
            response.code = "coach_not_matched"
            return response

        if req.score < REVIEW_MIN_SCORE or req.score > REVIEW_MAX_SCORE:
            response.status = "error"
            response.message = f"Score must be between {REVIEW_MIN_SCORE} and {REVIEW_MAX_SCORE}"
            response.code = f"review_score_invalid_min_{REVIEW_MIN_SCORE}_max_{REVIEW_MAX_SCORE}"
            return response

        description = req.description.strip()
        if len(description) > MAX_REVIEW:
            response.status = "error"
            response.message = f"Review must be {MAX_REVIEW} characters or fewer"
            response.code = f"review_too_long_max_{MAX_REVIEW}"
            return response

        self.repository.save_view(db, learner_username, coach_username, skill)
        view = self.repository.find_view(db, learner_username, coach_username, skill)
        self.repository.save_review(db, view, req.score, description or None)
        response.data = ReviewResponse(
            coach_username=view.coach_username, skill=view.skill, coach_score=view.coach_score, description=view.description
        )
        return response

    def create_special_request(self, db: Session, req: SpecialRequestCreate) -> Response_Model[SpecialRequestResponse]:
        response: Response_Model = Response_Model(status="success", message="Requested, waiting for admin", code="special_requested")

        learner = self.repository.find_learner(db, req.username)
        if learner is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        skill_name: str = req.skill_name.strip()
        if not skill_name:
            response.status = "error"
            response.message = "Skill name is required"
            response.code = "skill_name_required"
            return response

        if len(skill_name) > MAX_NAME:
            response.status = "error"
            response.message = f"Skill name must be {MAX_NAME} characters or fewer"
            response.code = f"skill_name_too_long_max_{MAX_NAME}"
            return response

        category: str = req.category.strip()
        if category != OTHER_CATEGORY and not self.repository.category_exists(db, category):
            response.status = "error"
            response.message = "Category does not exist"
            response.code = "category_not_found"
            return response

        description: str = req.description.strip()
        if len(description) > MAX_DESCRIPTION:
            response.status = "error"
            response.message = f"Description must be {MAX_DESCRIPTION} characters or fewer"
            response.code = f"description_too_long_max_{MAX_DESCRIPTION}"
            return response

        if self.repository.waiting_special_exists(db, req.username, skill_name):
            response.status = "error"
            response.message = "You already have a waiting request for this skill"
            response.code = "special_waiting_exists"
            return response

        request = self.repository.create_special_request(db, req.username, skill_name, category, description)

        response.data = self.to_special_response(request)
        return response

    def find_special_by_learner(self, db: Session, username: str) -> Response_Model[list[SpecialRequestResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        learner = self.repository.find_learner(db, username)
        if learner is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        items: list[SpecialRequestResponse] = []
        for request in self.repository.find_special_by_learner(db, username):
            items.append(self.to_special_response(request))

        response.data = items
        return response

    def find_all_special(self, db: Session) -> Response_Model[list[AdminSpecialRequestResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        rows = self.repository.find_all_special(db)

        by_request: dict[UUID, list[InterestedCoachResponse]] = defaultdict(list)
        if rows:
            for interest, coach in self.repository.find_interests(db, [r.uuid for r, *_ in rows]):
                by_request[interest.learner_request_uuid].append(self.to_interest(interest, coach))

        items: list[AdminSpecialRequestResponse] = []
        for request, learner, skill_name_th, category_th in rows:
            items.append(
                AdminSpecialRequestResponse(
                    uuid=request.uuid,
                    skill_name=request.skill_name,
                    skill_name_th=skill_name_th,
                    category=request.category,
                    category_th=category_th,
                    description=request.description,
                    status=request.status,
                    create_date=request.create_date,
                    username=learner.username,
                    firstname=learner.firstname,
                    lastname=learner.lastname,
                    image_path=learner.image_path,
                    interests=by_request.get(request.uuid, []),
                )
            )

        response.data = items
        return response

    def start_finding(self, db: Session, request_uuid: UUID) -> Response_Model[SpecialRequestResponse]:
        response: Response_Model = Response_Model(status="success", message="Finding a coach", code="finding_coach")

        request: LearnerSpecialRequest = self.repository.find_special_by_uuid(db, request_uuid)
        if request is None:
            response.status = "error"
            response.message = "Request does not exist"
            response.code = "request_not_found"
            return response

        if request.status != "waiting":
            response.status = "error"
            response.message = "Only a waiting request can start finding a coach"
            response.code = "request_not_waiting"
            return response

        request = self.repository.set_special_status(db, request, "finding_coach")

        response.data = self.to_special_response(request)
        return response

    def find_special_for_coach(self, db: Session, username: str) -> Response_Model[list[CoachSpecialResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")    
        coach = self.repository.find_coach(db, username)
        if coach is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response
        rows = self.repository.find_finding_special(db)
        requests: list[LearnerSpecialRequest] = [r for r, _, _ in rows]
        th_names: dict[UUID, tuple[str | None, str | None]] = {r.uuid: (s, c) for r, s, c in rows}
        if not requests:
            response.data = []
            return response
        count: dict[UUID, int] = defaultdict(int)
        own: dict[UUID, CoachInterest] = {}
        for interest, _ in self.repository.find_interests(db, [r.uuid for r in requests]):
            count[interest.learner_request_uuid] += 1
            if interest.username == username:
                own[interest.learner_request_uuid] = interest
 
        skills: list[str] = list({r.skill_name for r in requests})
        sessions = self.repository.find_open_special_sessions(db, skills)
        booked: set[UUID] = (
            self.repository.find_booked_sessions(db, username, [s.uuid for s in sessions]) if sessions else set()
        )
        passed: set[str] = self.repository.find_passed_skills(db, username)
        
        exams_by_skill: dict[str, list[SpecialExamResponse]] = defaultdict(list)
        for session in sessions:
            exams_by_skill[session.skill].append(
                SpecialExamResponse(
                    uuid=session.uuid,
                    exam_time=session.exam_time,
                    total_score=session.total_score,
                    pass_percent=session.pass_percent,
                    pass_score=-(-session.total_score * session.pass_percent // PASS_PERCENT_ROUNDING),
                    booked=session.uuid in booked,
                    passed=session.skill in passed,
                )
            )
        
        items: list[CoachSpecialResponse] = []
        for request in requests:
            mine = own.get(request.uuid)
            items.append(
                CoachSpecialResponse(
                    uuid=request.uuid,
                    skill_name=request.skill_name,
                    skill_name_th=th_names[request.uuid][0],
                    category=request.category,
                    category_th=th_names[request.uuid][1],
                    description=request.description,
                    create_date=request.create_date,
                    interest_count=count.get(request.uuid, 0),
                    interested=mine is not None,
                    interest_date=mine.date.isoformat() if mine else None,
                    interest_time=mine.time.strftime("%H:%M") if mine else None,
                    exams=exams_by_skill.get(request.skill_name, []),
                )
            )
        response.data = items
        return response

    def create_interest(self, db: Session, req: CoachInterestCreate) -> Response_Model[InterestedCoachResponse]:
        response: Response_Model = Response_Model(status="success", message="Interest saved", code="interest_saved")

        coach = self.repository.find_coach(db, req.username)
        if coach is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        request: LearnerSpecialRequest = self.repository.find_special_by_uuid(db, req.request_uuid)
        if request is None:
            response.status = "error"
            response.message = "Request does not exist"
            response.code = "request_not_found"
            return response

        if request.status != "finding_coach":
            response.status = "error"
            response.message = "This request is not looking for a coach"
            response.code = "request_not_finding"
            return response

        try:
            day: dt_date = dt_date.fromisoformat(req.date)
            slot: dt_time = dt_time.fromisoformat(req.time)
        except ValueError:
            response.status = "error"
            response.message = "Date or time is not valid"
            response.code = "datetime_invalid"
            return response

        minutes: int = slot.hour * 60 + slot.minute
        if (
            slot.second != 0
            or slot.microsecond != 0
            or slot.minute % 15 != 0
            or minutes < INTEREST_FIRST_MINUTE
            or minutes > INTEREST_LAST_MINUTE
        ):
            response.status = "error"
            response.message = "Time must be between 08:00 and 21:00 in 15-minute steps"
            response.code = "time_slot_invalid"
            return response

        when: datetime = datetime.combine(day, slot, tzinfo=INTEREST_TIMEZONE)
        if when <= datetime.now(timezone.utc):
            response.status = "error"
            response.message = "Date and time must be in the future"
            response.code = "datetime_past"
            return response

        try:
            interest = self.repository.create_interest(db, req.username, req.request_uuid, day, slot)
        except IntegrityError:
            db.rollback()
            response.status = "error"
            response.message = "You have already shown interest in this request"
            response.code = "already_interested"
            return response

        response.data = self.to_interest(interest, coach)
        return response


    def to_interest(self, interest: CoachInterest, coach) -> InterestedCoachResponse:
        return InterestedCoachResponse(
            username=coach.username,
            firstname=coach.firstname,
            lastname=coach.lastname,
            image_path=coach.image_path,
            date=interest.date.isoformat(),
            time=interest.time.strftime("%H:%M"),
        )