from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models.exam_model import (
    BookingRequest, BookingResponse, CheckInRequest, ExamAssessmentResponse, ExamResultRequest,
    ExamResultResponse, ExamSession, ExamSessionRequest, ExamSessionResponse,
    ExamSessionStatusRequest, SpecialSessionRequest, SpecialSkillOption, SpecialTimeOption, VerifyRequest, ExamStatResponse,
)
from models.response_model import Response_Model
from repositories.exam_repository import ExamRepository

PASS_PERCENT = 50
CHECKIN_OPENS_BEFORE = timedelta(minutes=30)
EXAM_TIMEZONE = timezone(timedelta(hours=7))
EXAM_FIRST_MINUTE = 8 * 60
EXAM_LAST_MINUTE = 21 * 60
STAT_LIMIT = 10

class ExamService:

    def __init__(self):
        self.repository = ExamRepository()

    def pass_mark(self, total_score: int, pass_percent: int) -> int:
        return -(-total_score * pass_percent // 100)

    def to_session_response(
            self,
            session: ExamSession,
            booking_count: int = 0,
            booked: bool = False,
            passed: bool = False,
            skill_th: str | None = None,
            attended_count: int = 0,
            assessed_count: int = 0,
        ) -> ExamSessionResponse:
        return ExamSessionResponse(
            uuid=session.uuid,
            exam_time=session.exam_time,
            skill=session.skill,
            skill_th=skill_th,
            session_type=session.session_type,
            total_score=session.total_score,
            pass_percent=session.pass_percent,
            pass_score=self.pass_mark(session.total_score, session.pass_percent),
            status=session.status,
            booking_count=booking_count,
            attended_count=attended_count,
            assessed_count=assessed_count,
            booked=booked,
            passed=passed,
        )

    def to_booking_response(self, booking, session, check_in, skill_th: str | None = None) -> BookingResponse:
        return BookingResponse(
            uuid=booking.uuid,
            username=booking.username,
            session_uuid=booking.session_uuid,
            skill=session.skill,
            skill_th=skill_th,
            exam_time=session.exam_time,
            session_type=session.session_type,
            session_status=session.status,
            checked_in=check_in is not None,
            verified=bool(check_in and check_in.verify),
            assessed=booking.attempt_id is not None,
        )

    def create_session(self, db: Session, req: ExamSessionRequest) -> Response_Model[ExamSessionResponse]:
        response: Response_Model = Response_Model(status="success", message="Exam session created successfully", code="exam_created")

        exam_time: datetime = req.exam_time if req.exam_time.tzinfo else req.exam_time.replace(tzinfo=timezone.utc)

        local_time: datetime = exam_time.astimezone(EXAM_TIMEZONE)
        if local_time.minute % 15 != 0 or local_time.second != 0 or local_time.microsecond != 0:
            response.status = "error"
            response.message = "Exam time must be on a 15-minute step (00, 15, 30, 45)"
            response.code = "exam_time_step"
            return response

        minutes: int = local_time.hour * 60 + local_time.minute
        if minutes < EXAM_FIRST_MINUTE or minutes > EXAM_LAST_MINUTE:
            response.status = "error"
            response.message = "Exam time must be between 08:00 and 21:00"
            response.code = "exam_time_range"
            return response

        if exam_time <= datetime.now(timezone.utc):
            response.status = "error"
            response.message = "Exam time must be in the future"
            response.code = "exam_time_past"
            return response

        if not self.repository.skill_exists(db, req.skill):
            response.status = "error"
            response.message = "Skill does not exist"
            response.code = "skill_not_found"
            return response

        session: ExamSession = self.repository.create_session(
            db, exam_time, req.skill, req.total_score, req.pass_percent
        )

        response.data = self.to_session_response(session)
        return response

    def list_sessions(self, db: Session, session_type: str = "normal") -> Response_Model[list[ExamSessionResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")
        
        rows = self.repository.list_sessions(db, session_type)
        sessions: list[ExamSessionResponse] = []
        
        for session, booking_count, skill_th, attended_count, assessed_count in rows:
            sessions.append(
                self.to_session_response(
                    session,
                    booking_count=booking_count,
                    skill_th=skill_th,
                    attended_count=attended_count,
                    assessed_count=assessed_count,
                )
            )
        
        response.data = sessions
        return response

    def set_session_status(
        self, db: Session, session_uuid: UUID, req: ExamSessionStatusRequest
    ) -> Response_Model[ExamSessionResponse]:
        response: Response_Model = Response_Model(status="success", message="Status updated successfully", code="status_updated")

        session: ExamSession = self.repository.find_session(db, session_uuid)
        if session is None:
            response.status = "error"
            response.message = "Exam session does not exist"
            response.code = "exam_not_found"
            return response

        session = self.repository.set_session_status(db, session, req.status)

        response.data = self.to_session_response(session)
        return response

    def list_session_bookings(self, db: Session, session_uuid: UUID) -> Response_Model[list[BookingResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        rows = self.repository.list_bookings_by_session(db, session_uuid)
        bookings: list[BookingResponse] = []

        for booking, session, check_in in rows:
            bookings.append(self.to_booking_response(booking, session, check_in))

        response.data = bookings
        return response

    def list_open(self, db: Session, username: str) -> Response_Model[list[ExamSessionResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        rows = self.repository.list_open_sessions(db, username)
        passed_skills: set[str] = self.repository.list_passed_skills(db, username)
        sessions: list[ExamSessionResponse] = []

        for session, booking_uuid, skill_th in rows:
            sessions.append(
                self.to_session_response(
                    session,
                    booked=booking_uuid is not None,
                    passed=session.skill in passed_skills,
                    skill_th=skill_th,
                )
            )

        response.data = sessions
        return response

    def list_my_bookings(self, db: Session, username: str) -> Response_Model[list[BookingResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        rows = self.repository.list_bookings_by_user(db, username)
        bookings: list[BookingResponse] = []

        for booking, session, check_in, skill_th in rows:
            bookings.append(self.to_booking_response(booking, session, check_in, skill_th))

        response.data = bookings
        return response

    def book(self, db: Session, req: BookingRequest) -> Response_Model[BookingResponse]:
        response: Response_Model = Response_Model(status="success", message="Booking created successfully", code="booking_created")

        coach = self.repository.find_coach(db, req.username)
        if coach is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        session: ExamSession = self.repository.find_session(db, req.session_uuid)
        if session is None:
            response.status = "error"
            response.message = "Exam session does not exist"
            response.code = "exam_not_found"
            return response

        if session.status != "open" or session.exam_time <= datetime.now(timezone.utc):
            response.status = "error"
            response.message = "This exam session is not open for booking"
            response.code = "exam_not_open"
            return response

        assessment = self.repository.find_assessment(db, req.username, session.skill)
        if assessment is not None and assessment.status == "pass":
            response.status = "error"
            response.message = "You have already passed this skill"
            response.code = "already_passed"
            return response

        try:
            booking = self.repository.create_booking(db, req.username, req.session_uuid)
        except IntegrityError:
            db.rollback()
            response.status = "error"
            response.message = "You have already booked this session"
            response.code = "already_booked"
            return response

        response.data = self.to_booking_response(booking, session, None)
        return response

    def check_in(self, db: Session, req: CheckInRequest) -> Response_Model[BookingResponse]:
        response: Response_Model = Response_Model(
            status="success", message="Checked in, wait for the admin to verify you", code="checked_in"
        )

        row = self.repository.find_booking_row(db, req.booking_uuid)
        if row is None or row[0].username != req.username:
            response.status = "error"
            response.message = "Booking does not exist"
            response.code = "booking_not_found"
            return response

        booking, session, existing_check_in = row
        if existing_check_in is not None:
            response.status = "error"
            response.message = "You have already checked in"
            response.code = "already_checked_in"
            return response

        if session.status == "finished":
            response.status = "error"
            response.message = "This exam session is finished"
            response.code = "exam_finished"
            return response

        # if datetime.now(timezone.utc) < session.exam_time - CHECKIN_OPENS_BEFORE:
        #     response.status = "error"
        #     response.message = "Check-in opens 30 minutes before the exam"
        #     response.code = "checkin_too_early"
        #     return response

        check_in = self.repository.create_check_in(db, booking.uuid)

        response.data = self.to_booking_response(booking, session, check_in)
        return response

    def verify(self, db: Session, booking_uuid: UUID, req: VerifyRequest) -> Response_Model[BookingResponse]:
        response: Response_Model = Response_Model(status="success", message="Verification updated successfully", code="verification_updated")

        row = self.repository.find_booking_row(db, booking_uuid)
        if row is None:
            response.status = "error"
            response.message = "Booking does not exist"
            response.code = "booking_not_found"
            return response

        booking, session, check_in = row
        if check_in is None:
            response.status = "error"
            response.message = "This coach has not checked in yet"
            response.code = "coach_not_checked_in"
            return response

        if booking.attempt_id is not None and not req.verify:
            response.status = "error"
            response.message = "The result is already saved, verification cannot be removed"
            response.code = "verification_locked"
            return response

        check_in = self.repository.set_verify(db, check_in, req.verify)

        response.data = self.to_booking_response(booking, session, check_in)
        return response

    def exam_stats(self, db: Session) -> Response_Model[list[ExamStatResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        rows = self.repository.count_attempts_by_skill(db, STAT_LIMIT)
        response.data = [
            ExamStatResponse(
                skill=r.assessment_skill,
                skill_th=r.skill_name_th,
                total=r.total,
                passed=r.passed,
                failed=r.total - r.passed,
                pass_percent=round(r.passed * 100 / r.total, 1),
            )
            for r in rows
        ]
        return response

    def list_assessments(self, db: Session) -> Response_Model[list[ExamAssessmentResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        rows = self.repository.list_attended(db)
        items: list[ExamAssessmentResponse] = []

        for booking, session, attempt, skill_th in rows:
            items.append(
                ExamAssessmentResponse(
                    booking_uuid=booking.uuid,
                    username=booking.username,
                    skill=session.skill,
                    skill_th=skill_th,
                    exam_time=session.exam_time,
                    total_score=session.total_score,
                    assessed=attempt is not None,
                    round_attempt=attempt.round_attempt if attempt else None,
                    score=attempt.score if attempt else None,
                    pass_score=self.pass_mark(session.total_score, session.pass_percent),
                    result=attempt.status if attempt else None,
                    special=session.session_type == "special",
                )
            )

        response.data = items
        return response

    def record_result(self, db: Session, req: ExamResultRequest) -> Response_Model[ExamResultResponse]:
        response: Response_Model = Response_Model(status="success", message="Result saved successfully", code="result_saved")

        row = self.repository.find_booking_row(db, req.booking_uuid)
        if row is None:
            response.status = "error"
            response.message = "Booking does not exist"
            response.code = "booking_not_found"
            return response

        booking, session, check_in = row
        if check_in is None or not check_in.verify:
            response.status = "error"
            response.message = "This coach is not verified for this exam"
            response.code = "coach_not_verified"
            return response

        if req.score > session.total_score:
            response.status = "error"
            response.message = f"Score cannot be more than {session.total_score}"
            response.code = f"score_too_high_max_{session.total_score}"
            return response

        status: str = "pass" if req.score >= self.pass_mark(session.total_score, session.pass_percent) else "fail"
        attempt = self.repository.add_attempt(
            db, booking.uuid, booking.username, session.skill, req.score, status
        )
        if attempt is None:
            response.status = "error"
            response.message = "The result for this booking is already saved"
            response.code = "result_exists"
            return response

        result: ExamResultResponse = ExamResultResponse(
            username=booking.username,
            skill=session.skill,
            round_attempt=attempt.round_attempt,
            score=attempt.score,
            total_score=session.total_score,
            status=attempt.status,
        )

        response.data = result
        return response

    def list_special_options(self, db: Session) -> Response_Model[list[SpecialSkillOption]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        grouped: dict[str, dict[datetime, list[str]]] = {}
        skill_th_by_name: dict[str, str | None] = {}
        for skill, skill_th, day, slot, username in self.repository.find_special_interests(db):
            when: datetime = datetime.combine(day, slot, tzinfo=EXAM_TIMEZONE)
            grouped.setdefault(skill, {}).setdefault(when, []).append(username)
            skill_th_by_name[skill] = skill_th

        options: list[SpecialSkillOption] = []
        for skill, times in grouped.items():
            options.append(
                SpecialSkillOption(
                    skill=skill,
                    skill_th=skill_th_by_name.get(skill),
                    times=[
                        SpecialTimeOption(exam_time=when, coaches=sorted(set(names)))
                        for when, names in sorted(times.items())
                    ],
                )
            )

        response.data = options
        return response

    def create_special_session(self, db: Session, req: SpecialSessionRequest) -> Response_Model[ExamSessionResponse]:
        response: Response_Model = Response_Model(status="success", message="Special exam session created successfully", code="special_exam_created")
        exam_time: datetime = req.exam_time if req.exam_time.tzinfo else req.exam_time.replace(tzinfo=timezone.utc)

        if exam_time <= datetime.now(timezone.utc):
            response.status = "error"
            response.message = "Exam time must be in the future"
            response.code = "exam_time_past"
            return response

        if not self.repository.skill_exists(db, req.skill):
            response.status = "error"
            response.message = "Skill does not exist"
            response.code = "skill_not_found"
            return response

        session: ExamSession = self.repository.create_session(
            db, exam_time, req.skill, req.total_score, req.pass_percent, "special"
        )

        response.data = self.to_session_response(session)
        return response