from typing import Literal
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models.class_model import (
    AdminLearningClassResponse, ClassCommentData, ClassPartner, CommentRequest, InviteRequest, LearningClass,
    LearningClassResponse, RespondRequest,
)
from models.response_model import Response_Model
from repositories.class_repository import ClassRepository
from repositories.request_repository import RequestRepository

Role = Literal["coach", "learner"]

MATCH_SPECIAL_STATUSES = ("finding_coach", "approved")
CONTACT_STATUSES = ("processing", "finish")
SCORE_MIN = 1
SCORE_MAX = 5
MAX_COMMENT = 1000


class ClassService:

    def __init__(self):
        self.repository = ClassRepository()
        self.request_repository = RequestRepository()

    def to_response(self, learning_class: LearningClass, partner, skill_th, comment) -> LearningClassResponse:
        return LearningClassResponse(
            uuid=learning_class.uuid,
            skill=learning_class.skill,
            skill_th=skill_th,
            request_from=learning_class.request_from,
            coach_status=learning_class.coach_status,
            learner_status=learning_class.learner_status,
            class_status=learning_class.class_status,
            create_date=learning_class.create_date,
            update_date=learning_class.update_date,
            partner=ClassPartner(
                username=partner.username,
                firstname=partner.firstname,
                lastname=partner.lastname,
                image_path=partner.image_path,
                phone=partner.phone if learning_class.class_status in CONTACT_STATUSES else None,
            ),
            comment=ClassCommentData(
                coach_score=comment.coach_score,
                learner_score=comment.learner_score,
                coach_description=comment.coach_description,
                learner_description=comment.learner_description,
            )
            if comment
            else None,
        )

    def is_matched(self, db: Session, coach_username: str, learner_username: str, skill: str) -> bool:
        learner_skills = {r.skill for r in self.request_repository.find_learner_requests(db, learner_username)} | {
            s.skill_name
            for s in self.request_repository.find_special_by_learner(db, learner_username)
            if s.status in MATCH_SPECIAL_STATUSES
        }
        return skill in learner_skills and self.request_repository.coach_has_skill(db, coach_username, skill)

    def invite(self, db: Session, role: Role, username: str, req: InviteRequest) -> Response_Model[dict]:
        response: Response_Model = Response_Model(status="success", message="Invitation sent", code="class_invited")

        coach_username = username if role == "coach" else req.username.strip()
        learner_username = req.username.strip() if role == "coach" else username
        skill = req.skill.strip()

        if self.request_repository.find_coach(db, coach_username) is None:
            response.status = "error"
            response.message = "Coach does not exist"
            response.code = "coach_not_found"
            return response

        if self.request_repository.find_learner(db, learner_username) is None:
            response.status = "error"
            response.message = "Learner does not exist"
            response.code = "learner_not_found"
            return response

        if self.request_repository.find_skill(db, skill) is None:
            response.status = "error"
            response.message = "Skill does not exist"
            response.code = "skill_not_found"
            return response

        viewed = (
            self.request_repository.find_learner_view(db, coach_username, learner_username) is not None
            if role == "coach"
            else self.request_repository.has_viewed_coach(db, learner_username, coach_username)
        )
        if not viewed:
            response.status = "error"
            response.message = "View the phone number before sending an invitation"
            response.code = "invite_view_first"
            return response

        if not self.is_matched(db, coach_username, learner_username, skill):
            response.status = "error"
            response.message = "This coach does not match the learner request for this skill"
            response.code = "coach_not_matched"
            return response

        if self.repository.find_pair(db, coach_username, learner_username, skill) is not None:
            response.status = "error"
            response.message = "An invitation for this skill already exists"
            response.code = "class_exists"
            return response

        try:
            created = self.repository.create_class(
                db,
                LearningClass(
                    coach_username=coach_username,
                    learner_username=learner_username,
                    skill=skill,
                    request_from=role,
                    coach_status="requested" if role == "coach" else "pending",
                    learner_status="requested" if role == "learner" else "pending",
                    class_status="pending",
                ),
            )
        except IntegrityError:
            db.rollback()
            response.status = "error"
            response.message = "An invitation for this skill already exists"
            response.code = "class_exists"
            return response

        response.data = {"uuid": created.uuid, "class_status": created.class_status}
        return response

    def find_classes(self, db: Session, role: Role, username: str) -> Response_Model[list[LearningClassResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        user = (
            self.request_repository.find_coach(db, username)
            if role == "coach"
            else self.request_repository.find_learner(db, username)
        )
        if user is None:
            response.status = "error"
            response.message = "User does not exist"
            response.code = "user_not_found"
            return response

        rows = (
            self.repository.find_coach_classes(db, username)
            if role == "coach"
            else self.repository.find_learner_classes(db, username)
        )
        response.data = [self.to_response(c, partner, skill_th, comment) for c, partner, skill_th, comment in rows]
        return response

    def find_all(self, db: Session) -> Response_Model[list[AdminLearningClassResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        response.data = [
            AdminLearningClassResponse(
                uuid=c.uuid,
                skill=c.skill,
                skill_th=skill_th,
                coach_username=coach.username,
                coach_name=f"{coach.firstname} {coach.lastname}",
                learner_username=learner.username,
                learner_name=f"{learner.firstname} {learner.lastname}",
                request_from=c.request_from,
                coach_status=c.coach_status,
                learner_status=c.learner_status,
                class_status=c.class_status,
                special=special,
                create_date=c.create_date,
                update_date=c.update_date,
                comment=ClassCommentData(
                    coach_score=comment.coach_score,
                    learner_score=comment.learner_score,
                    coach_description=comment.coach_description,
                    learner_description=comment.learner_description,
                )
                if comment
                else None,
            )
            for c, coach, learner, skill_th, comment, special in self.repository.find_all_classes(db)
        ]
        return response

    def find_owned(self, db: Session, role: Role, username: str, class_uuid: UUID) -> LearningClass | None:
        learning_class = self.repository.find_class(db, class_uuid)
        if learning_class is None:
            return None
        owner = learning_class.coach_username if role == "coach" else learning_class.learner_username
        return learning_class if owner == username else None

    def respond(self, db: Session, role: Role, username: str, class_uuid: UUID, req: RespondRequest) -> Response_Model[dict]:
        approved = req.action == "approve"
        response: Response_Model = Response_Model(
            status="success",
            message="Class approved" if approved else "Class rejected",
            code="class_approved" if approved else "class_rejected",
        )

        learning_class = self.find_owned(db, role, username, class_uuid)
        if learning_class is None:
            response.status = "error"
            response.message = "Class does not exist"
            response.code = "class_not_found"
            return response

        own_status = learning_class.coach_status if role == "coach" else learning_class.learner_status
        if learning_class.class_status != "pending" or own_status != "pending":
            response.status = "error"
            response.message = "This invitation cannot be answered"
            response.code = "class_not_pending"
            return response

        new_status = "approve" if approved else "reject"
        if role == "coach":
            learning_class.coach_status = new_status
        else:
            learning_class.learner_status = new_status
        learning_class.class_status = "processing" if approved else "reject"
        self.repository.respond(db, learning_class)

        response.data = {"uuid": learning_class.uuid, "class_status": learning_class.class_status}
        return response

    def finish(self, db: Session, username: str, class_uuid: UUID) -> Response_Model[dict]:
        response: Response_Model = Response_Model(status="success", message="Class finished", code="class_finished")

        learning_class = self.find_owned(db, "coach", username, class_uuid)
        if learning_class is None:
            response.status = "error"
            response.message = "Class does not exist"
            response.code = "class_not_found"
            return response

        if learning_class.class_status != "processing":
            response.status = "error"
            response.message = "Only a class in progress can be finished"
            response.code = "class_not_processing"
            return response

        learning_class.class_status = "finish"
        self.repository.save(db, learning_class)
        response.data = {"uuid": learning_class.uuid, "class_status": learning_class.class_status}
        return response

    def comment(
        self, db: Session, role: Role, username: str, class_uuid: UUID, req: CommentRequest
    ) -> Response_Model[ClassCommentData]:
        response: Response_Model = Response_Model(status="success", message="Comment saved", code="comment_saved")

        learning_class = self.find_owned(db, role, username, class_uuid)
        if learning_class is None:
            response.status = "error"
            response.message = "Class does not exist"
            response.code = "class_not_found"
            return response

        comment = self.repository.find_comment(db, learning_class.uuid)
        if comment is None:
            response.status = "error"
            response.message = "You can comment after the invitation is answered"
            response.code = "comment_not_allowed"
            return response

        if req.score < SCORE_MIN or req.score > SCORE_MAX:
            response.status = "error"
            response.message = f"Score must be between {SCORE_MIN} and {SCORE_MAX}"
            response.code = f"review_score_invalid_min_{SCORE_MIN}_max_{SCORE_MAX}"
            return response

        description = req.description.strip()
        if len(description) > MAX_COMMENT:
            response.status = "error"
            response.message = f"Comment must be {MAX_COMMENT} characters or fewer"
            response.code = f"review_too_long_max_{MAX_COMMENT}"
            return response

        if role == "learner":
            comment.coach_score = req.score
            comment.coach_description = description or None
        else:
            comment.learner_score = req.score
            comment.learner_description = description or None
        self.repository.save(db, comment)

        response.data = ClassCommentData(
            coach_score=comment.coach_score,
            learner_score=comment.learner_score,
            coach_description=comment.coach_description,
            learner_description=comment.learner_description,
        )
        return response