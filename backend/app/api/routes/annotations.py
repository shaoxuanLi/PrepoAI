from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user, get_db_interface
from backend_db.db_interface import DBInterface
from backend_db.db_models import AnnotationAttempt, Task, User, UserRole

router = APIRouter()


# -------------------------------------------------------------------------
# 5.1 GET /annotations/{attempt_id}
# -------------------------------------------------------------------------
@router.get("/{attempt_id}")
async def get_annotation(
    attempt_id: int,
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
):
    attempt = await dbi.pg.get(AnnotationAttempt, attempt_id)
    if not attempt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attempt not found")

    # Permission: owner, auditor, or admin
    if (
        current_user.role == UserRole.ANNOTATOR
        and attempt.annotator_id != current_user.id
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    result = await dbi.get_annotation_result(attempt_id=attempt_id)
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Annotation result not found")
    return result


# -------------------------------------------------------------------------
# 5.2 GET /annotations/task/{task_id}
# -------------------------------------------------------------------------
@router.get("/task/{task_id}")
async def get_task_annotations(
    task_id: int,
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
):
    if current_user.role not in (UserRole.AUDITOR, UserRole.ADMIN):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    task = await dbi.get_task(task_id=task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    results = await dbi.get_task_annotation_results(task_id=task_id)
    return {
        "task_id": task_id,
        "annotation_type": task.annotation_type.value,
        "results": results,
    }


# -------------------------------------------------------------------------
# 5.3 POST /annotations/{attempt_id}/accept-ai
# -------------------------------------------------------------------------
@router.post("/{attempt_id}/accept-ai")
async def accept_ai_suggestion(
    attempt_id: int,
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
):
    attempt = await dbi.pg.get(AnnotationAttempt, attempt_id)
    if not attempt or attempt.annotator_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    task = await dbi.get_task(task_id=attempt.task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    project = await dbi.get_project(project_id=task.project_id)
    if not project or not project.show_ai_suggestions:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="AI suggestions disabled for this project")

    # Get AI pre-annotation from task content
    from bson import ObjectId
    doc = await dbi.mongo["task_content"].find_one({"_id": ObjectId(task.content_doc_id)})
    if not doc or "ai_pre_annotation" not in doc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No AI pre-annotation available")

    ai_annotation = doc["ai_pre_annotation"]
    return {
        "message": "AI suggestion accepted",
        "attempt_id": attempt_id,
        "annotation_payload": ai_annotation,
    }
