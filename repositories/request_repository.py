from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from models.coach_detail_model import CoachDetail
from models.exam_model import ExamBooking, ExamSession, CheckIn
from models.request_model import CoachViewLearner, LearnerRequest, LearnerViewCoach
from models.requirement_model import LearnerRequirement
from models.skill_model import Assessment, AssessmentAttempt, Skill, SkillCategory, coach_skill
from models.special_request_model import LearnerSpecialRequest, CoachInterest
from models.user_model import CoachProfile, Learner

class RequestRepository:

    def save_view(self, db: Session, learner_username: str, coach_username: str, skill: str) -> None:
        db.execute(
            pg_insert(LearnerViewCoach)
            .values(learner_username=learner_username, coach_username=coach_username, skill=skill)
            .on_conflict_do_nothing(index_elements=["learner_username", "coach_username", "skill"])
        )
        db.commit()

    def find_view(self, db: Session, learner_username: str, coach_username: str, skill: str) -> LearnerViewCoach | None:
        return db.scalar(
            select(LearnerViewCoach).where(
                LearnerViewCoach.learner_username == learner_username,
                LearnerViewCoach.coach_username == coach_username,
                LearnerViewCoach.skill == skill,
            )
        )

    def save_learner_view(self, db: Session, coach_username: str, learner_username: str) -> None:
        db.execute(
            pg_insert(CoachViewLearner)
            .values(coach_username=coach_username, learner_username=learner_username)
            .on_conflict_do_nothing(index_elements=["coach_username", "learner_username"])
        )
        db.commit()

    def find_learner_view(self, db: Session, coach_username: str, learner_username: str) -> CoachViewLearner | None:
        return db.scalar(
            select(CoachViewLearner).where(
                CoachViewLearner.coach_username == coach_username,
                CoachViewLearner.learner_username == learner_username,
            )
        )

    def find_learner_views(self, db: Session, coach_username: str) -> dict[str, CoachViewLearner]:
        rows = db.scalars(select(CoachViewLearner).where(CoachViewLearner.coach_username == coach_username)).all()
        return {v.learner_username: v for v in rows}

    def save_learner_review(self, db: Session, view: CoachViewLearner, score: int, description: str | None) -> None:
        view.learner_score = score
        view.description = description
        db.commit()
        db.refresh(view)

    def find_skill(self, db: Session, skill: str) -> Skill | None:
        return db.scalar(select(Skill).where(Skill.skill_name == skill))

    def coach_has_skill(self, db: Session, coach_username: str, skill: str) -> bool:
        return db.scalar(
            select(func.count()).select_from(coach_skill).where(
                coach_skill.c.username == coach_username,
                coach_skill.c.skill_name == skill,
                coach_skill.c.status == "active",
            )
        ) > 0

    def has_viewed_coach(self, db: Session, learner_username: str, coach_username: str) -> bool:
        return db.scalar(
            select(func.count(LearnerViewCoach.id)).where(
                LearnerViewCoach.learner_username == learner_username,
                LearnerViewCoach.coach_username == coach_username,
            )
        ) > 0

    def find_views(self, db: Session, learner_username: str) -> list[LearnerViewCoach]:
        return list(db.scalars(select(LearnerViewCoach).where(LearnerViewCoach.learner_username == learner_username)).all())

    def save_review(self, db: Session, view: LearnerViewCoach, score: int, description: str | None) -> None:
        view.coach_score = score
        view.description = description
        db.commit()
        db.refresh(view)

    def count_requests_by_skill(self, db: Session, limit: int):
        total = func.count(LearnerRequest.id)
        return db.execute(
            select(LearnerRequest.skill, Skill.skill_name_th, total.label("total"))
            .join(Skill, Skill.skill_name == LearnerRequest.skill)
            .group_by(LearnerRequest.skill, Skill.skill_name_th)
            .order_by(total.desc(), LearnerRequest.skill)
            .limit(limit)
        ).all()

    def find_learner(self, db: Session, username: str) -> Learner | None:
        return db.scalar(select(Learner).where(Learner.username == username))

    def find_coach(self, db: Session, username: str) -> CoachProfile | None:
        return db.scalar(select(CoachProfile).where(CoachProfile.username == username))

    def skill_exists(self, db: Session, skill: str) -> bool:
        return db.scalar(select(Skill.id).where(Skill.skill_name == skill)) is not None

    def category_exists(self, db: Session, name: str) -> bool:
        return db.scalar(select(SkillCategory.id).where(SkillCategory.category_name == name)) is not None

    def coach_has_skill(self, db: Session, username: str, skill: str) -> bool:
        return (
            db.scalar(
                select(coach_skill.c.id).where(
                    coach_skill.c.username == username,
                    coach_skill.c.skill_name == skill,
                    coach_skill.c.status == "active",
                )
            )
            is not None
        )

    def learner_requested_coach_skill(self, db: Session, learner_username: str, coach_username: str) -> bool:
        return (
            db.scalar(
                select(LearnerRequest.id)
                .join(coach_skill, coach_skill.c.skill_name == LearnerRequest.skill)
                .where(
                    LearnerRequest.username == learner_username,
                    coach_skill.c.username == coach_username,
                    coach_skill.c.status == "active",
                )
                .limit(1)
            )
            is not None
        )

    def find_skill_th(self, db: Session, skills: list[str]) -> dict[str, str | None]:
        rows = db.execute(select(Skill.skill_name, Skill.skill_name_th).where(Skill.skill_name.in_(skills))).all()
        return {name: name_th for name, name_th in rows}

    def learner_special_matches_coach(
        self, db: Session, learner_username: str, coach_username: str, statuses: tuple[str, ...]
    ) -> bool:
        return (
            db.scalar(
                select(LearnerSpecialRequest.id)
                .join(coach_skill, coach_skill.c.skill_name == LearnerSpecialRequest.skill_name)
                .where(
                    LearnerSpecialRequest.username == learner_username,
                    LearnerSpecialRequest.status.in_(statuses),
                    coach_skill.c.username == coach_username,
                    coach_skill.c.status == "active",
                )
                .limit(1)
            )
            is not None
        )

    def find_request_by_uuid(self, db: Session, request_uuid: UUID) -> LearnerRequest | None:
        return db.scalar(select(LearnerRequest).where(LearnerRequest.uuid == request_uuid))

    def create_request(self, db: Session, username: str, skill: str, description: str) -> LearnerRequest:
        request = LearnerRequest(username=username, skill=skill, description=description)
        db.add(request)
        db.commit()
        db.refresh(request)
        return request

    def find_learner_requests(self, db: Session, username: str) -> list[LearnerRequest]:
        return list(
            db.scalars(
                select(LearnerRequest)
                .where(LearnerRequest.username == username)
                .order_by(LearnerRequest.create_date.desc())
            ).all()
        )

    def find_request(self, db: Session, username: str):
        return db.execute(
            select(LearnerRequest, Learner, LearnerRequirement, Skill.skill_name_th)
            .join(Learner, Learner.username == LearnerRequest.username)
            .join(Skill, Skill.skill_name == LearnerRequest.skill)
            .outerjoin(LearnerRequirement, LearnerRequirement.username == LearnerRequest.username)
            .where(
                LearnerRequest.skill.in_(
                    select(coach_skill.c.skill_name).where(
                        coach_skill.c.username == username,
                        coach_skill.c.status == "active",
                    )
                )
            )
            .order_by(LearnerRequest.create_date.desc())
        ).all()

    def find_matching_coaches(self, db: Session, skills: list[str]):
        return db.execute(
            select(coach_skill.c.skill_name, CoachProfile, CoachDetail, Assessment.cost)
            .join(CoachProfile, CoachProfile.username == coach_skill.c.username)
            .outerjoin(CoachDetail, CoachDetail.username == CoachProfile.username)
            .outerjoin(
                Assessment,
                (Assessment.username == coach_skill.c.username)
                & (Assessment.assessment_skill == coach_skill.c.skill_name),
            )
            .where(coach_skill.c.skill_name.in_(skills), coach_skill.c.status == "active")
        ).all()

    def find_scores(self, db: Session, skills: list[str], usernames: list[str]):
        return db.execute(
            select(
                Assessment.username,
                Assessment.assessment_skill,
                Assessment.total_attempt,
                AssessmentAttempt.score,
                ExamSession.total_score,
            )
            .join(AssessmentAttempt, AssessmentAttempt.assessment_uuid == Assessment.uuid)
            .outerjoin(ExamBooking, ExamBooking.attempt_id == AssessmentAttempt.id)
            .outerjoin(ExamSession, ExamSession.uuid == ExamBooking.session_uuid)
            .where(Assessment.assessment_skill.in_(skills), Assessment.username.in_(usernames))
        ).all()

    def waiting_special_exists(self, db: Session, username: str, skill_name: str) -> bool:
        return (
            db.scalar(
                select(LearnerSpecialRequest.id).where(
                    LearnerSpecialRequest.username == username,
                    LearnerSpecialRequest.status == "waiting",
                    LearnerSpecialRequest.skill_name.ilike(skill_name),
                )
            )
            is not None
        )

    def create_special_request(
        self, db: Session, username: str, skill_name: str, category: str, description: str
        ) -> LearnerSpecialRequest:
        request = LearnerSpecialRequest(
            username=username, skill_name=skill_name, category=category, description=description
        )
        db.add(request)
        db.commit()
        db.refresh(request)
        return request

    def find_special_by_learner(self, db: Session, username: str) -> list[LearnerSpecialRequest]:
        return list(
            db.scalars(
                select(LearnerSpecialRequest)
                .where(LearnerSpecialRequest.username == username)
                .order_by(LearnerSpecialRequest.create_date.desc())
            ).all()
        )

    def find_all_special(self, db: Session):
        return db.execute(
            select(LearnerSpecialRequest, Learner, Skill.skill_name_th, SkillCategory.category_name_th)
            .join(Learner, Learner.username == LearnerSpecialRequest.username)
            .outerjoin(Skill, Skill.skill_name == LearnerSpecialRequest.skill_name)
            .outerjoin(SkillCategory, SkillCategory.category_name == LearnerSpecialRequest.category)
            .order_by(
                LearnerSpecialRequest.status != "waiting",
                LearnerSpecialRequest.create_date.desc(),
            )
        ).all()

    def find_special_by_uuid(self, db: Session, request_uuid: UUID) -> LearnerSpecialRequest | None:
        return db.scalar(
            select(LearnerSpecialRequest).where(LearnerSpecialRequest.uuid == request_uuid)
        )

    def set_special_status(
            self, db: Session, request: LearnerSpecialRequest, status: str
        ) -> LearnerSpecialRequest:
        request.status = status
        db.commit()
        db.refresh(request)
        return request

    def find_finding_special(self, db: Session):
        return list(
            db.execute(
                select(LearnerSpecialRequest, Skill.skill_name_th, SkillCategory.category_name_th)
                .outerjoin(Skill, Skill.skill_name == LearnerSpecialRequest.skill_name)
                .outerjoin(SkillCategory, SkillCategory.category_name == LearnerSpecialRequest.category)
                .where(LearnerSpecialRequest.status == "finding_coach")
                .order_by(LearnerSpecialRequest.create_date.desc())
            ).all()
        )

    def find_interests(self, db: Session, request_uuids: list[UUID]):
        return db.execute(
            select(CoachInterest, CoachProfile)
            .join(CoachProfile, CoachProfile.username == CoachInterest.username)
            .where(CoachInterest.learner_request_uuid.in_(request_uuids))
            .order_by(CoachInterest.date, CoachInterest.time)
        ).all()

    def create_interest(
            self, db: Session, username: str, request_uuid: UUID, day, slot
        ) -> CoachInterest:
        interest = CoachInterest(
            username=username, learner_request_uuid=request_uuid, date=day, time=slot
        )
        db.add(interest)
        db.commit()
        db.refresh(interest)
        return interest

    def find_open_special_sessions(self, db: Session, skills: list[str]) -> list[ExamSession]:
        return list(
            db.scalars(
                select(ExamSession)
                .where(
                    ExamSession.session_type == "special",
                    ExamSession.status == "open",
                    ExamSession.skill.in_(skills),
                    ExamSession.exam_time > func.now(),
                )
                .order_by(ExamSession.exam_time)
            ).all()
        )

    def find_booked_sessions(self, db: Session, username: str, session_uuids: list[UUID]) -> set[UUID]:
        return set(
            db.scalars(
                select(ExamBooking.session_uuid).where(
                    ExamBooking.username == username,
                    ExamBooking.session_uuid.in_(session_uuids),
            )
            ).all()
        )

    def find_passed_skills(self, db: Session, username: str) -> set[str]:
        return set(
            db.scalars(
                select(Assessment.assessment_skill).where(
                    Assessment.username == username, Assessment.status == "pass"
                )
            ).all()
        )