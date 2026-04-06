from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user, get_db_interface, require_roles
from app.schemas.domain import DedupRequest
from backend_db.db_interface import DBInterface
from backend_db.db_models import User, UserRole

router = APIRouter()


# -------------------------------------------------------------------------
# 12.1 POST /dedup/projects/{project_id}
# -------------------------------------------------------------------------
@router.post("/projects/{project_id}")
async def dedup_project(
    project_id: int,
    payload: DedupRequest,
    current_user: User = Depends(require_roles(UserRole.EMPLOYER, UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    project = await dbi.get_project(project_id=project_id)
    if not project or project.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    if current_user.role == UserRole.EMPLOYER and project.created_by != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    # TODO: Implement actual Milvus-based semantic dedup
    from sqlalchemy import func, select
    from backend_db.db_models import Task
    total = (await dbi.pg.execute(
        select(func.count(Task.id)).where(Task.project_id == project_id)
    )).scalar() or 0

    return {
        "project_id": project_id,
        "total_tasks_scanned": int(total),
        "duplicate_groups": [],
        "total_duplicates_found": 0,
    }
