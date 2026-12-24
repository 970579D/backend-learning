from uuid import UUID

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from models.class_model import ClassComment, LearningClass
from models.skill_model import Skill
from models.special_request_model import LearnerSpecialRequest
from models.user_model import CoachProfile, Learner


class ClassRepository:

    def find_class(self, db: Session, class_uuid: UUID) -> LearningClass | None:
        return db.scalar(select(LearningClass).where(LearningClass.uuid == class_uuid))

    def find_pair(self, db: Session, coach_username: str, learner_username: str, skill: str) -> LearningClass | None:
        return db.scalar(
            select(LearningClass).where(
                LearningClass.coach_username == coach_username,
                LearningClass.learner_username == learner_username,
                LearningClass.skill == skill,
            )
        )

    def create_class(self, db: Session, learning_class: LearningClass) -> LearningClass:
        db.add(learning_class)
        db.commit()
        db.refresh(learning_class)
        return learning_class

    def respond(self, db: Session, learning_class: LearningClass) -> None:
        db.add(ClassComment(learning_class_uuid=learning_class.uuid))
        db.commit()
        db.refresh(learning_class)

    def save(self, db: Session, row) -> None:
        db.commit()
        db.refresh(row)

    def find_comment(self, db: Session, class_uuid: UUID) -> ClassComment | None:
        return db.scalar(select(ClassComment).where(ClassComment.learning_class_uuid == class_uuid))

    def find_coach_classes(self, db: Session, coach_username: str):
        return db.execute(
            select(LearningClass, Learner, Skill.skill_name_th, ClassComment)
            .join(Learner, Learner.username == LearningClass.learner_username)
            .join(Skill, Skill.skill_name == LearningClass.skill)
            .outerjoin(ClassComment, ClassComment.learning_class_uuid == LearningClass.uuid)
            .where(LearningClass.coach_username == coach_username)
            .order_by(LearningClass.update_date.desc(), LearningClass.id.desc())
        ).all()

    def find_learner_classes(self, db: Session, learner_username: str):
        return db.execute(
            select(LearningClass, CoachProfile, Skill.skill_name_th, ClassComment)
            .join(CoachProfile, CoachProfile.username == LearningClass.coach_username)
            .join(Skill, Skill.skill_name == LearningClass.skill)
            .outerjoin(ClassComment, ClassComment.learning_class_uuid == LearningClass.uuid)
            .where(LearningClass.learner_username == learner_username)
            .order_by(LearningClass.update_date.desc(), LearningClass.id.desc())
        ).all()

    def find_all_classes(self, db: Session):
        return db.execute(
            select(
                LearningClass,
                CoachProfile,
                Learner,
                Skill.skill_name_th,
                ClassComment,
                exists()
                .where(
                    LearnerSpecialRequest.username == LearningClass.learner_username,
                    LearnerSpecialRequest.skill_name == LearningClass.skill,
                )
                .label("special"),
            )
            .join(CoachProfile, CoachProfile.username == LearningClass.coach_username)
            .join(Learner, Learner.username == LearningClass.learner_username)
            .join(Skill, Skill.skill_name == LearningClass.skill)
            .outerjoin(ClassComment, ClassComment.learning_class_uuid == LearningClass.uuid)
            .order_by(LearningClass.create_date.desc(), LearningClass.id.desc())
        ).all()

    def class_status_by_coach(self, db: Session, learner_username: str) -> dict[tuple[str, str], tuple[str, str]]:
        rows = db.execute(
            select(
                LearningClass.coach_username, LearningClass.skill, LearningClass.class_status, LearningClass.request_from
            ).where(LearningClass.learner_username == learner_username)
        ).all()
        return {(r.coach_username, r.skill): (r.class_status, r.request_from) for r in rows}

    def class_status_by_learner(self, db: Session, coach_username: str) -> dict[tuple[str, str], tuple[str, str]]:
        rows = db.execute(
            select(
                LearningClass.learner_username, LearningClass.skill, LearningClass.class_status, LearningClass.request_from
            ).where(LearningClass.coach_username == coach_username)
        ).all()
        return {(r.learner_username, r.skill): (r.class_status, r.request_from) for r in rows}