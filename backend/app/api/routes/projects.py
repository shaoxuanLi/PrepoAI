import math

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user, get_db_interface, require_roles
from app.schemas.domain import (
    ImportTaskContentsRequest,
    ProjectCreate,
    ProjectRead,
    ProjectUpdate,
    TaskRead,
)
from backend_db.db_interface import DBInterface
from backend_db.db_models import AnnotationType, Modality, Project, ProjectStatus, User, UserRole

router = APIRouter()


# -------------------------------------------------------------------------
# 3.1 POST /projects
# -------------------------------------------------------------------------
@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(require_roles(UserRole.EMPLOYER, UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    return await dbi.create_project(
        name=payload.name,
        client_name=payload.client_name,
        description=payload.description,
        modality=payload.modality,
        annotation_type=payload.annotation_type,
        required_annotations_per_task=payload.required_annotations_per_task,
        show_ai_suggestions=payload.show_ai_suggestions,
        created_by=current_user.id,
        organization_id=current_user.organization_id,
    )


# -------------------------------------------------------------------------
# 3.2 GET /projects
# -------------------------------------------------------------------------
@router.get("")
async def list_projects(
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: ProjectStatus | None = Query(None, alias="status"),
    modality: Modality | None = Query(None),
    annotation_type: AnnotationType | None = Query(None),
    search: str | None = Query(None),
):
    created_by = current_user.id if current_user.role == UserRole.EMPLOYER else None
    projects, total = await dbi.list_projects(
        organization_id=current_user.organization_id,
        created_by=created_by,
        page=page,
        page_size=page_size,
        status=status_filter,
        modality=modality,
        annotation_type=annotation_type,
        search=search,
    )
    return {
        "items": [ProjectRead.model_validate(p) for p in projects],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total > 0 else 0,
    }


# -------------------------------------------------------------------------
# 3.3 GET /projects/{project_id}
# -------------------------------------------------------------------------
@router.get("/{project_id}", response_model=ProjectRead)
async def get_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
):
    project = await dbi.get_project(project_id=project_id)
    if not project or project.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


# -------------------------------------------------------------------------
# 3.4 PATCH /projects/{project_id}
# -------------------------------------------------------------------------
@router.patch("/{project_id}", response_model=ProjectRead)
async def update_project(
    project_id: int,
    payload: ProjectUpdate,
    current_user: User = Depends(get_current_user),
    dbi: DBInterface = Depends(get_db_interface),
):
    project = await dbi.get_project(project_id=project_id)
    if not project or project.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    if current_user.role == UserRole.EMPLOYER and project.created_by != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    updates = payload.model_dump(exclude_unset=True)
    return await dbi.update_project(project=project, **updates)


# -------------------------------------------------------------------------
# 3.5 DELETE /projects/{project_id}
# -------------------------------------------------------------------------
@router.delete("/{project_id}", status_code=status.HTTP_200_OK)
async def delete_project(
    project_id: int,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    project = await dbi.get_project(project_id=project_id)
    if not project or project.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    try:
        await dbi.delete_project(project_id=project_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"message": "Project deleted"}


# -------------------------------------------------------------------------
# 3.6 POST /projects/{project_id}/import
# -------------------------------------------------------------------------
@router.post("/{project_id}/import")
async def import_project_data(
    project_id: int,
    payload: ImportTaskContentsRequest,
    current_user: User = Depends(require_roles(UserRole.EMPLOYER, UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    project = await dbi.get_project(project_id=project_id)
    if not project or project.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    if current_user.role == UserRole.EMPLOYER and project.created_by != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    if not payload.task_contents:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="task_contents is empty")

    tasks = await dbi.import_task_contents(
        project_id=project_id,
        task_contents=payload.task_contents,
    )

    # Refresh project to get updated status
    updated_project = await dbi.get_project(project_id=project_id)

    return {
        "imported_count": len(tasks),
        "project_status": updated_project.status.value if updated_project else "in_progress",
        "tasks": [TaskRead.model_validate(t) for t in tasks],
    }


# -------------------------------------------------------------------------
# 3.7 GET /projects/{project_id}/stats
# -------------------------------------------------------------------------
@router.get("/{project_id}/stats")
async def get_project_stats(
    project_id: int,
    current_user: User = Depends(require_roles(UserRole.EMPLOYER, UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    project = await dbi.get_project(project_id=project_id)
    if not project or project.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    if current_user.role == UserRole.EMPLOYER and project.created_by != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    return await dbi.get_project_stats(project_id=project_id)
