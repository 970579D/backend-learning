from unittest import result

from sqlalchemy import exists, select, update
from sqlalchemy.orm import Session

from models.exam_model import ExamBooking, ExamSession
from models.user_model import User, CoachProfile
from models.coach_detail_model import CoachDetail
from models.skill_model import AssessmentAttempt, Assessment, Skill, SkillCategory, coach_skill
from uuid import UUID
class CoachRepository:

    def find_user(self, db: Session, user: CoachProfile, isPassword: bool) -> User:
        user: User | None = db.scalars(select(CoachProfile).where(
        CoachProfile.username == user["username"],
        CoachProfile.password == user["password"]
    ) if isPassword else
    select(CoachProfile).where(
        CoachProfile.username == user["username"]
    )).one_or_none()
        
        return user

    def create(
        self,
        db: Session,
        user: User,
    ) -> bool:
        
        db.add(user)
        db.commit()
        db.refresh(user)

        return True

    def update_image(self, db: Session, username: str, image_path: str | None) -> bool:
        result = db.execute(
            update(CoachProfile)
            .where(CoachProfile.username == username)
            .values(image_path=image_path)
        )
        db.commit()
        return result.rowcount > 0
    

    def find_skills(self, db: Session, username: str) -> list[dict]:
        rows = db.execute(
            select(
                coach_skill.c.skill_name,
                coach_skill.c.status,
                Skill.skill_name_th,
                exists()
                .where(
                    ExamBooking.username == coach_skill.c.username,
                    ExamSession.uuid == ExamBooking.session_uuid,
                    ExamSession.skill == coach_skill.c.skill_name,
                    ExamSession.session_type == "special",
                )
                .label("special"),
            )
            .join(Skill, Skill.skill_name == coach_skill.c.skill_name)
            .where(coach_skill.c.username == username)
            .order_by(coach_skill.c.skill_name)
        ).all()

        return [{"skill_name": r.skill_name, "skill_name_th": r.skill_name_th, "status": r.status, "special": r.special} for r in rows]


    def find_assessment(self, db: Session, username: str):
        return db.execute(
                select(
                    Assessment,
                    Skill.category_name,
                    Skill.skill_name_th,
                    SkillCategory.category_name_th,
                    exists()
                    .where(
                        ExamBooking.username == Assessment.username,
                        ExamSession.uuid == ExamBooking.session_uuid,
                        ExamSession.skill == Assessment.assessment_skill,
                        ExamSession.session_type == "special",
                    )
                    .label("special"),
                )
                .join(Skill, Skill.skill_name == Assessment.assessment_skill)
                .join(SkillCategory, SkillCategory.category_name == Skill.category_name)
                .where(Assessment.username == username)
                .order_by(Assessment.assessment_skill)
               ).all()


    def find_assessment_by_skill(self, db: Session, username: str, skill: str) -> Assessment | None:
        return db.scalar(
            select(Assessment).where(Assessment.username == username, Assessment.assessment_skill == skill)
        )

    def update_cost(self, db: Session, assessment: Assessment, cost: int) -> None:
        assessment.cost = cost
        db.commit()
        db.refresh(assessment)

    def find_assessment_attempts(self, db: Session, assessment_uuids: list[UUID]):
        return db.execute(
            select(AssessmentAttempt, ExamSession.total_score)
            .outerjoin(ExamBooking, ExamBooking.attempt_id == AssessmentAttempt.id)
            .outerjoin(ExamSession, ExamSession.uuid == ExamBooking.session_uuid)
            .where(AssessmentAttempt.assessment_uuid.in_(assessment_uuids))
            .order_by(AssessmentAttempt.assessment_uuid, AssessmentAttempt.round_attempt)
        ).all()

    def create_with_detail(self, db: Session, coach: CoachProfile, detail: CoachDetail) -> None:
        db.add(coach)
        db.flush()
        db.add(detail)
        db.commit()