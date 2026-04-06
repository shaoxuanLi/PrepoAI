import math

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db_interface, get_mongo, get_pg_session, require_roles
from backend_db.db_interface import DBInterface
from backend_db.db_models import (
    AnnotationAttempt,
    AttemptStatus,
    Project,
    ProjectStatus,
    Task,
    TaskStatus,
    User,
    UserRole,
)

router = APIRouter()


# -------------------------------------------------------------------------
# 7.1 GET /dashboard/overview
# -------------------------------------------------------------------------
@router.get("/overview")
async def dashboard_overview(
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.EMPLOYER)),
    pg: AsyncSession = Depends(get_pg_session),
):
    org_id = current_user.organization_id

    # Base project filter
    proj_filter = [Project.organization_id == org_id]
    if current_user.role == UserRole.EMPLOYER:
        proj_filter.append(Project.created_by == current_user.id)

    total_projects = (await pg.execute(
        select(func.count(Project.id)).where(*proj_filter)
    )).scalar() or 0

    active_projects = (await pg.execute(
        select(func.count(Project.id)).where(
            *proj_filter,
            Project.status == ProjectStatus.IN_PROGRESS,
        )
    )).scalar() or 0

    # Task counts via project join
    task_base = (
        select(func.count(Task.id))
        .join(Project, Task.project_id == Project.id)
        .where(*proj_filter)
    )
    total_tasks = (await pg.execute(task_base)).scalar() or 0
    finalized_tasks = (await pg.execute(
        task_base.where(Task.status == TaskStatus.FINALIZED)
    )).scalar() or 0

    # Annotator counts
    total_annotators = (await pg.execute(
        select(func.count(User.id)).where(
            User.organization_id == org_id,
            User.role == UserRole.ANNOTATOR,
        )
    )).scalar() or 0
    active_annotators = (await pg.execute(
        select(func.count(User.id)).where(
            User.organization_id == org_id,
            User.role == UserRole.ANNOTATOR,
            User.is_active == True,
        )
    )).scalar() or 0

    return {
        "total_projects": int(total_projects),
        "active_projects": int(active_projects),
        "total_tasks": int(total_tasks),
        "finalized_tasks": int(finalized_tasks),
        "total_annotators": int(total_annotators),
        "active_annotators": int(active_annotators),
        "avg_quality_metric": 0,
        "total_cost_cny": 0,
        "total_ai_tokens_used": 0,
        "daily_summary": [],
    }


# -------------------------------------------------------------------------
# 7.2 GET /dashboard/annotators
# -------------------------------------------------------------------------
@router.get("/annotators")
async def annotator_leaderboard(
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    pg: AsyncSession = Depends(get_pg_session),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("tasks_completed"),
    order: str = Query("desc"),
    project_id: int | None = Query(None),
):
    org_id = current_user.organization_id

    # Get annotators with their completed task counts
    annotators = (await pg.execute(
        select(User).where(
            User.organization_id == org_id,
            User.role == UserRole.ANNOTATOR,
        ).order_by(User.points.desc() if order == "desc" else User.points.asc())
        .offset((page - 1) * page_size).limit(page_size)
    )).scalars().all()

    total = (await pg.execute(
        select(func.count(User.id)).where(
            User.organization_id == org_id,
            User.role == UserRole.ANNOTATOR,
        )
    )).scalar() or 0

    items = []
    for ann in annotators:
        completed = (await pg.execute(
            select(func.count(AnnotationAttempt.id)).where(
                AnnotationAttempt.annotator_id == ann.id,
                AnnotationAttempt.status.in_([AttemptStatus.SUBMITTED, AttemptStatus.APPROVED]),
            )
        )).scalar() or 0
        items.append({
            "user_id": ann.id,
            "username": ann.username,
            "tasks_completed": int(completed),
            "points": ann.points,
            "quality_avg": 0,
        })

    return {
        "items": items,
        "total": int(total),
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(int(total) / page_size) if total > 0 else 0,
    }


# -------------------------------------------------------------------------
# 7.3 GET /dashboard/costs
# -------------------------------------------------------------------------
@router.get("/costs")
async def cost_monitor(
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.EMPLOYER)),
    project_id: int | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    group_by: str = Query("day"),
):
    return {
        "total_cost_cny": 0,
        "period_cost_cny": 0,
        "ai_token_cost": {
            "total_tokens": 0,
            "estimated_cost_cny": 0,
        },
        "cost_by_project": [],
        "cost_trend": [],
    }


# -------------------------------------------------------------------------
# 7.4 GET /dashboard/distribution
# -------------------------------------------------------------------------
@router.get("/distribution")
async def data_distribution(
    project_id: int = Query(...),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.EMPLOYER)),
    dbi: DBInterface = Depends(get_db_interface),
):
    project = await dbi.get_project(project_id=project_id)
    if not project:
        return {"project_id": project_id, "annotation_type": "unknown", "total_annotations": 0}

    base = {
        "project_id": project_id,
        "annotation_type": project.annotation_type.value,
        "total_annotations": 0,
    }

    if project.annotation_type.value == "rating":
        base.update({
            "score_distribution": {},
            "dimension_distributions": {},
        })
    elif project.annotation_type.value == "comparison":
        base.update({
            "preference_distribution": {},
            "model_win_rates": {},
        })
    else:
        base.update({
            "avg_response_length": 0,
            "ai_acceptance_rate": 0,
            "response_length_distribution": {},
        })

    return base


# -------------------------------------------------------------------------
# 7.5 GET /dashboard/progress
# -------------------------------------------------------------------------
@router.get("/progress")
async def progress_overview(
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.EMPLOYER)),
    pg: AsyncSession = Depends(get_pg_session),
):
    org_id = current_user.organization_id
    proj_filter = [Project.organization_id == org_id]
    if current_user.role == UserRole.EMPLOYER:
        proj_filter.append(Project.created_by == current_user.id)

    projects = (await pg.execute(
        select(Project).where(*proj_filter).order_by(Project.id.desc())
    )).scalars().all()

    project_items = []
    for p in projects:
        status_stmt = (
            select(Task.status, func.count(Task.id))
            .where(Task.project_id == p.id)
            .group_by(Task.status)
        )
        status_rows = (await pg.execute(status_stmt)).all()
        breakdown = {row[0].value: int(row[1]) for row in status_rows}
        total = sum(breakdown.values())

        project_items.append({
            "project_id": p.id,
            "project_name": p.name,
            "status": p.status.value,
            "progress": p.progress,
            "total_tasks": total,
            "pending": breakdown.get("pending", 0),
            "in_progress": breakdown.get("in_progress", 0),
            "annotated": breakdown.get("annotated", 0),
            "under_review": breakdown.get("under_review", 0),
            "finalized": breakdown.get("finalized", 0),
            "estimated_completion": None,
        })

    return {
        "projects": project_items,
        "annotator_progress": [],
    }
