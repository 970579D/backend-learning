from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from models.class_model import CommentRequest, InviteRequest, RespondRequest
from services.class_service import ClassService

router = APIRouter(prefix="/class", tags=["Class"])

class_service = ClassService()


@router.get("/admin")
def find_all(db: Session = Depends(get_db)):
    return class_service.find_all(db)


@router.post("/{role}/{username}/invite")
def invite(role: Literal["coach", "learner"], username: str, req: InviteRequest, db: Session = Depends(get_db)):
    return class_service.invite(db, role, username, req)


@router.get("/{role}/{username}")
def find_classes(role: Literal["coach", "learner"], username: str, db: Session = Depends(get_db)):
    return class_service.find_classes(db, role, username)


@router.put("/{role}/{username}/{class_uuid}/respond")
def respond(
    role: Literal["coach", "learner"], username: str, class_uuid: UUID, req: RespondRequest, db: Session = Depends(get_db)
):
    return class_service.respond(db, role, username, class_uuid, req)


@router.put("/coach/{username}/{class_uuid}/finish")
def finish(username: str, class_uuid: UUID, db: Session = Depends(get_db)):
    return class_service.finish(db, username, class_uuid)


@router.put("/{role}/{username}/{class_uuid}/comment")
def comment(
    role: Literal["coach", "learner"], username: str, class_uuid: UUID, req: CommentRequest, db: Session = Depends(get_db)
):
    return class_service.comment(db, role, username, class_uuid, req)