from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models.response_model import Response_Model
from models.skill_model import (
    CategoryRequest, CategoryResponse, Skill, SkillCategory, SkillCoachResponse, SkillRequest, SkillResponse,
)
from repositories.skill_repository import SkillRepository

class SkillService:

    def __init__(self):
        self.repository = SkillRepository()

    def to_category_response(self, category: SkillCategory) -> CategoryResponse:
        return CategoryResponse(
            id=category.id,
            category_name=category.category_name,
            category_name_th=category.category_name_th,
            create_date=category.create_date,
        )

    def to_skill_response(self, skill: Skill) -> SkillResponse:
        return SkillResponse(
            id=skill.id,
            skill_name=skill.skill_name,
            skill_name_th=skill.skill_name_th,
            category_name=skill.category_name,
            create_date=skill.create_date,
        )

    def list_categories(self, db: Session) -> Response_Model[list[CategoryResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        categories: list[CategoryResponse] = []
        for category in self.repository.list_categories(db):
            categories.append(self.to_category_response(category))

        response.data = categories
        return response

    def create_category(self, db: Session, req: CategoryRequest) -> Response_Model[CategoryResponse]:
        response: Response_Model = Response_Model(status="success", message="Category created successfully", code="category_created")

        name: str = req.category_name.strip()
        if not name:
            response.status = "error"
            response.message = "Category name is required"
            response.code = "category_required"
            return response

        name_th: str = req.category_name_th.strip()
        if not name_th:
            response.status = "error"
            response.message = "Thai category name is required"
            response.code = "category_th_required"
            return response

        if len(name_th) > 100:
            response.status = "error"
            response.message = "Thai category name must be 100 characters or fewer"
            response.code = "category_th_too_long_max_100"
            return response

        if self.repository.find_category(db, name):
            response.status = "error"
            response.message = "Category already exists"
            response.code = "category_exists"
            return response

        if self.repository.find_category_th(db, name_th):
            response.status = "error"
            response.message = "Thai category name already exists"
            response.code = "category_th_exists"
            return response

        try:
            category = self.repository.create_category(db, name, name_th)
        except IntegrityError:
            db.rollback()
            response.status = "error"
            response.message = "Category already exists"
            response.code = "category_exists"
            return response

        response.data = self.to_category_response(category)
        return response

    def list_skills(self, db: Session) -> Response_Model[list[SkillResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        skills: list[SkillResponse] = []
        for skill in self.repository.list_skills(db):
            skills.append(self.to_skill_response(skill))

        response.data = skills
        return response

    def create_skill(self, db: Session, req: SkillRequest) -> Response_Model[SkillResponse]:
        response: Response_Model = Response_Model(status="success", message="Skill created successfully", code="skill_created")

        name: str = req.skill_name.strip()
        if not name:
            response.status = "error"
            response.message = "Skill name is required"
            response.code = "skill_name_required"
            return response

        name_th: str = req.skill_name_th.strip()
        if not name_th:
            response.status = "error"
            response.message = "Thai skill name is required"
            response.code = "skill_th_required"
            return response

        if len(name_th) > 100:
            response.status = "error"
            response.message = "Thai skill name must be 100 characters or fewer"
            response.code = "skill_th_too_long_max_100"
            return response

        if self.repository.find_category(db, req.category_name) is None:
            response.status = "error"
            response.message = "Category does not exist"
            response.code = "category_not_found"
            return response

        if self.repository.find_skill(db, name):
            response.status = "error"
            response.message = "Skill already exists"
            response.code = "skill_exists"
            return response

        if self.repository.find_skill_th(db, name_th):
            response.status = "error"
            response.message = "Thai skill name already exists"
            response.code = "skill_th_exists"
            return response

        try:
            skill = self.repository.create_skill(db, name, name_th, req.category_name)
        except IntegrityError:
            db.rollback()
            response.status = "error"
            response.message = "Skill already exists"
            response.code = "skill_exists"
            return response

        response.data = self.to_skill_response(skill)
        return response

    def list_skill_coaches(self, db: Session, skill_name: str) -> Response_Model[list[SkillCoachResponse]]:
        response: Response_Model = Response_Model(status="success", message="OK", code="ok")

        if self.repository.find_skill(db, skill_name) is None:
            response.status = "error"
            response.message = "Skill does not exist"
            response.code = "skill_not_found"
            return response

        rows = self.repository.find_skill_assessments(db, skill_name)
        if not rows:
            response.data = []
            return response

        attempts = self.repository.find_attempts_with_total(db, [a.uuid for a, _ in rows])

        best: dict[UUID, tuple[int, int]] = {}
        for attempt, total in attempts:
            total_score: int = total or 100
            current = best.get(attempt.assessment_uuid)
            if current is None or attempt.score * current[1] > current[0] * total_score:
                best[attempt.assessment_uuid] = (attempt.score, total_score)

        coaches: list[SkillCoachResponse] = []
        for assessment, coach in rows:
            score, total_score = best.get(assessment.uuid, (0, 100))
            coaches.append(
                SkillCoachResponse(
                    username=coach.username,
                    firstname=coach.firstname,
                    lastname=coach.lastname,
                    image_path=coach.image_path,
                    status=assessment.status,
                    best_score=score,
                    best_total_score=total_score,
                    best_percent=round(score * 100 / total_score),
                    total_attempt=assessment.total_attempt,
                )
            )

        coaches.sort(key=lambda c: (c.status != "pass", -c.best_percent, -c.best_score, c.username))

        response.data = coaches
        return response