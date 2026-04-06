import math

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse

from app.api.deps import get_current_user, get_db_interface, require_roles
from app.schemas.domain import CreateVersionRequest, DatasetVersionRead
from backend_db.db_interface import DBInterface
from backend_db.db_models import ExportStatus, User, UserRole

router = APIRouter()


# -------------------------------------------------------------------------
# 8.1 POST /export/projects/{project_id}/versions
# -------------------------------------------------------------------------
@router.post("/projects/{project_id}/versions", status_code=status.HTTP_202_ACCEPTED)
async def create_version(
    project_id: int,
    payload: CreateVersionRequest,
    current_user: User = Depends(require_roles(UserRole.EMPLOYER, UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    project = await dbi.get_project(project_id=project_id)
    if not project or project.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    if current_user.role == UserRole.EMPLOYER and project.created_by != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    try:
        dv = await dbi.create_dataset_version(
            project_id=project_id,
            version=payload.version,
            format=payload.format,
            filters=payload.filters,
            created_by=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    # Count estimated records
    from sqlalchemy import func, select
    from backend_db.db_models import Task, TaskStatus
    estimated = (await dbi.pg.execute(
        select(func.count(Task.id)).where(
            Task.project_id == project_id,
            Task.status == TaskStatus.FINALIZED,
        )
    )).scalar() or 0

    return {
        "message": "Export task created",
        "version_id": dv.id,
        "version": dv.version,
        "format": dv.format,
        "status": dv.status.value,
        "celery_task_id": dv.celery_task_id,
        "filters_snapshot": dv.filters_snapshot,
        "estimated_records": int(estimated),
    }


# -------------------------------------------------------------------------
# 8.2 GET /export/projects/{project_id}/versions
# -------------------------------------------------------------------------
@router.get("/projects/{project_id}/versions")
async def list_versions(
    project_id: int,
    current_user: User = Depends(require_roles(UserRole.EMPLOYER, UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    project = await dbi.get_project(project_id=project_id)
    if not project or project.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    versions, total = await dbi.list_dataset_versions(
        project_id=project_id,
        page=page,
        page_size=page_size,
    )

    items = []
    for v in versions:
        item = DatasetVersionRead.model_validate(v).model_dump()
        item["download_url"] = f"/api/v1/export/download/{v.id}"
        items.append(item)

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total > 0 else 0,
    }


# -------------------------------------------------------------------------
# 8.3 GET /export/download/{version_id}
# -------------------------------------------------------------------------
@router.get("/download/{version_id}")
async def download_export(
    version_id: int,
    current_user: User = Depends(require_roles(UserRole.EMPLOYER, UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    dv = await dbi.get_dataset_version(version_id=version_id)
    if not dv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version not found")

    if dv.status == ExportStatus.PROCESSING:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Export not completed")
    if dv.status == ExportStatus.FAILED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Export failed: {dv.error_message}")

    if not dv.file_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Export file not found")

    return FileResponse(
        path=dv.file_path,
        media_type="application/octet-stream",
        filename=f"{dv.version}.{dv.format}",
    )
