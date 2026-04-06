from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user, get_db_interface, require_roles
from app.schemas.domain import AIForwardRequest, PreAnnotateRequest
from backend_db.db_interface import DBInterface
from backend_db.db_models import User, UserRole

router = APIRouter()


# -------------------------------------------------------------------------
# 10.1 POST /ai/pre-annotate
# -------------------------------------------------------------------------
@router.post("/pre-annotate", status_code=status.HTTP_202_ACCEPTED)
async def pre_annotate(
    payload: PreAnnotateRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.EMPLOYER)),
    dbi: DBInterface = Depends(get_db_interface),
):
    project = await dbi.get_project(project_id=payload.project_id)
    if not project or project.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    if current_user.role == UserRole.EMPLOYER and project.created_by != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    # TODO: Dispatch Celery task for actual AI pre-annotation
    return {
        "message": "Pre-annotation task created",
        "task_count": len(payload.task_ids),
        "status": "processing",
        "celery_task_id": None,
    }


# -------------------------------------------------------------------------
# 10.2 POST /ai/forward
# -------------------------------------------------------------------------
@router.post("/forward")
async def ai_forward(
    payload: AIForwardRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.EMPLOYER)),
    dbi: DBInterface = Depends(get_db_interface),
):
    project = await dbi.get_project(project_id=payload.project_id)
    if not project or project.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    # TODO: Implement actual LLM proxy with model whitelist and token quota
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="AI forward proxy not yet implemented",
    )
