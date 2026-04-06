import base64
import json
import math
from datetime import datetime, timezone

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user, get_db_interface, get_redis, require_roles
from app.schemas.domain import (
    RejectTaskRequest,
    ReleaseTaskRequest,
    SaveDraftRequest,
    TaskRead,
    TaskSubmitRequest,
)
from backend_db.db_interface import DBInterface
from backend_db.db_models import (
    AnnotationType,
    AttemptStatus,
    Modality,
    Task,
    User,
    UserRole,
)

router = APIRouter()


# -------------------------------------------------------------------------
# 4.1 GET /tasks/square
# -------------------------------------------------------------------------
@router.get("/square")
async def task_square(
    current_user: User = Depends(require_roles(UserRole.ANNOTATOR)),
    dbi: DBInterface = Depends(get_db_interface),
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=50),
    modality: Modality | None = Query(None),
    annotation_type: AnnotationType | None = Query(None),
    project_id: int | None = Query(None),
):
    cursor_id = None
    if cursor:
        try:
            cursor_data = json.loads(base64.b64decode(cursor))
            cursor_id = cursor_data.get("id")
        except Exception:
            pass

    items, next_cursor, has_more = await dbi.list_task_square(
        organization_id=current_user.organization_id,
        cursor=cursor_id,
        limit=limit,
        modality=modality,
        annotation_type=annotation_type,
        project_id=project_id,
    )

    return {
        "items": items,
        "next_cursor": next_cursor,
        "has_more": has_more,
    }


# -------------------------------------------------------------------------
# 4.2 GET /tasks/my
# -------------------------------------------------------------------------
@router.get("/my")
async def my_tasks(
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: AttemptStatus | None = Query(None, alias="status"),
    project_id: int | None = Query(None),
):
    items, total = await dbi.list_my_attempts(
        user_id=current_user.id,
        page=page,
        page_size=page_size,
        status=status_filter,
        project_id=project_id,
    )
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total > 0 else 0,
    }


# -------------------------------------------------------------------------
# 4.3 GET /tasks/{task_id}
# -------------------------------------------------------------------------
@router.get("/{task_id}")
async def get_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
):
    task = await dbi.get_task(task_id=task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    project = await dbi.get_project(project_id=task.project_id)
    if not project or project.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    result = TaskRead.model_validate(task).model_dump()
    result["project_name"] = project.name

    # View isolation: annotator should not see is_golden and golden_doc_id
    if current_user.role == UserRole.ANNOTATOR:
        result.pop("is_golden", None)
        result.pop("golden_doc_id", None)

    return result


# -------------------------------------------------------------------------
# 4.4 GET /tasks/{task_id}/content
# -------------------------------------------------------------------------
@router.get("/{task_id}/content")
async def get_task_content(
    task_id: int,
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
):
    task = await dbi.get_task(task_id=task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    project = await dbi.get_project(project_id=task.project_id)
    if not project or project.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    show_ai = project.show_ai_suggestions or current_user.role in (UserRole.ADMIN, UserRole.AUDITOR)
    doc = await dbi.get_task_content(task=task, user_role=current_user.role, show_ai=show_ai)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task content not found")
    return doc


# -------------------------------------------------------------------------
# 4.5 POST /tasks/{task_id}/claim
# -------------------------------------------------------------------------
@router.post("/{task_id}/claim")
async def claim_task(
    task_id: int,
    current_user: User = Depends(require_roles(UserRole.ANNOTATOR)),
    dbi: DBInterface = Depends(get_db_interface),
    redis: aioredis.Redis = Depends(get_redis),
):
    # Redis distributed lock
    lock_key = f"lock:claim:{task_id}"
    acquired = await redis.set(lock_key, "1", nx=True, ex=10)
    if not acquired:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Concurrent claim conflict")

    try:
        attempt = await dbi.claim_task(task_id=task_id, user_id=current_user.id)
    except ValueError as exc:
        await redis.delete(lock_key)
        detail = str(exc)
        code = status.HTTP_400_BAD_REQUEST
        if "not found" in detail.lower():
            code = status.HTTP_404_NOT_FOUND
        raise HTTPException(status_code=code, detail=detail) from exc
    finally:
        await redis.delete(lock_key)

    # Check for draft in Redis
    draft_key = f"draft:{task_id}:{current_user.id}"
    draft_data = await redis.get(draft_key)
    draft = json.loads(draft_data) if draft_data else None

    return {
        "attempt_id": attempt.id,
        "task_id": attempt.task_id,
        "annotator_id": attempt.annotator_id,
        "revision": attempt.revision,
        "status": attempt.status.value,
        "lease_expires_at": attempt.lease_expires_at.isoformat() if attempt.lease_expires_at else None,
        "started_at": attempt.started_at.isoformat() if attempt.started_at else None,
        "draft": draft,
    }


# -------------------------------------------------------------------------
# 4.6 POST /tasks/{task_id}/heartbeat
# -------------------------------------------------------------------------
@router.post("/{task_id}/heartbeat")
async def heartbeat(
    task_id: int,
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
    redis: aioredis.Redis = Depends(get_redis),
):
    try:
        attempt = await dbi.heartbeat_task(task_id=task_id, user_id=current_user.id)
    except ValueError as exc:
        detail = str(exc)
        code = status.HTTP_400_BAD_REQUEST
        if "not found" in detail.lower():
            code = status.HTTP_404_NOT_FOUND
        raise HTTPException(status_code=code, detail=detail) from exc

    # Refresh draft TTL
    draft_key = f"draft:{task_id}:{current_user.id}"
    if await redis.exists(draft_key):
        await redis.expire(draft_key, 7200)

    return {
        "attempt_id": attempt.id,
        "lease_expires_at": attempt.lease_expires_at.isoformat() if attempt.lease_expires_at else None,
    }


# -------------------------------------------------------------------------
# 4.7 POST /tasks/{task_id}/submit
# -------------------------------------------------------------------------
@router.post("/{task_id}/submit")
async def submit_task(
    task_id: int,
    payload: TaskSubmitRequest,
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
    redis: aioredis.Redis = Depends(get_redis),
):
    try:
        result = await dbi.submit_annotation(
            task_id=task_id,
            user_id=current_user.id,
            annotation_payload=payload.annotation_payload,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    # Clear draft
    draft_key = f"draft:{task_id}:{current_user.id}"
    await redis.delete(draft_key)

    return result


# -------------------------------------------------------------------------
# 4.8 POST /tasks/{task_id}/save-draft
# -------------------------------------------------------------------------
@router.post("/{task_id}/save-draft")
async def save_draft(
    task_id: int,
    payload: SaveDraftRequest,
    current_user: User = Depends(get_current_user),
    redis: aioredis.Redis = Depends(get_redis),
):
    draft_key = f"draft:{task_id}:{current_user.id}"
    await redis.setex(draft_key, 7200, json.dumps(payload.draft_payload))
    return {
        "message": "Draft saved",
        "task_id": task_id,
        "saved_at": datetime.now(timezone.utc).isoformat(),
    }


# -------------------------------------------------------------------------
# 4.9 POST /tasks/{task_id}/release
# -------------------------------------------------------------------------
@router.post("/{task_id}/release")
async def release_task(
    task_id: int,
    payload: ReleaseTaskRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    try:
        return await dbi.release_task(task_id=task_id, attempt_id=payload.attempt_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


# -------------------------------------------------------------------------
# 4.10 POST /tasks/{task_id}/review
# -------------------------------------------------------------------------
@router.post("/{task_id}/review")
async def mark_review(
    task_id: int,
    current_user: User = Depends(require_roles(UserRole.AUDITOR, UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    try:
        task = await dbi.mark_under_review(task_id=task_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return {"task_id": task.id, "status": task.status.value}


# -------------------------------------------------------------------------
# 4.11 POST /tasks/{task_id}/finalize
# -------------------------------------------------------------------------
@router.post("/{task_id}/finalize")
async def finalize_task(
    task_id: int,
    current_user: User = Depends(require_roles(UserRole.AUDITOR, UserRole.ADMIN, UserRole.ANNOTATOR)),
    dbi: DBInterface = Depends(get_db_interface),
):
    try:
        task = await dbi.finalize_task(task_id=task_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"task_id": task.id, "status": task.status.value}


# -------------------------------------------------------------------------
# 4.12 POST /tasks/{task_id}/reject
# -------------------------------------------------------------------------
@router.post("/{task_id}/reject")
async def reject_task(
    task_id: int,
    payload: RejectTaskRequest,
    current_user: User = Depends(require_roles(UserRole.AUDITOR, UserRole.ADMIN, UserRole.ANNOTATOR)),
    dbi: DBInterface = Depends(get_db_interface),
):
    try:
        return await dbi.reject_attempt(
            task_id=task_id,
            attempt_id=payload.attempt_id,
            reason=payload.reason,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


# -------------------------------------------------------------------------
# 4.13 GET /tasks/{task_id}/attempts
# -------------------------------------------------------------------------
@router.get("/{task_id}/attempts")
async def get_task_attempts(
    task_id: int,
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
):
    task = await dbi.get_task(task_id=task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    # Annotator can only see own attempts
    user_id = current_user.id if current_user.role == UserRole.ANNOTATOR else None
    attempts = await dbi.get_task_attempts(task_id=task_id, user_id=user_id)

    return {
        "task_id": task_id,
        "required_annotations": task.required_annotations,
        "attempts": attempts,
    }
