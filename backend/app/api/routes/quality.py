import math

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user, get_db_interface, get_redis, require_roles
from app.schemas.domain import (
    ArbitrationClaimRequest,
    ArbitrationSubmitRequest,
    GoldenCreateRequest,
    QualityMetricCreate,
    QualityMetricRead,
)
from backend_db.db_interface import DBInterface
from backend_db.db_models import User, UserRole

router = APIRouter()


# -------------------------------------------------------------------------
# 6.1 POST /quality/golden
# -------------------------------------------------------------------------
@router.post("/golden", status_code=status.HTTP_201_CREATED)
async def create_golden(
    payload: GoldenCreateRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANNOTATOR)),
    dbi: DBInterface = Depends(get_db_interface),
):
    try:
        return await dbi.create_golden(task_id=payload.task_id, golden_annotation=payload.golden_annotation)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


# -------------------------------------------------------------------------
# 6.2 GET /quality/golden
# -------------------------------------------------------------------------
@router.get("/golden")
async def list_golden(
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANNOTATOR)),
    dbi: DBInterface = Depends(get_db_interface),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    project_id: int | None = Query(None),
):
    items, total = await dbi.list_golden(
        organization_id=current_user.organization_id,
        page=page,
        page_size=page_size,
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
# 6.3 GET /quality/consistency
# -------------------------------------------------------------------------
@router.get("/consistency")
async def get_consistency(
    project_id: int = Query(...),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.AUDITOR)),
    dbi: DBInterface = Depends(get_db_interface),
    annotator_id: int | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
):
    project = await dbi.get_project(project_id=project_id)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    # Return structure based on annotation type
    base = {
        "project_id": project_id,
        "annotation_type": project.annotation_type.value,
    }

    if project.annotation_type.value == "rating":
        base.update({
            "metric_name": "weighted_kappa",
            "metric_description": "Cohen's Weighted Kappa ��� 有序分类变量一致性",
            "overall_value": 0,
            "annotator_pairs": [],
            "trend": [],
        })
    elif project.annotation_type.value == "comparison":
        base.update({
            "metric_name": "pairwise_agreement_and_kendall_tau",
            "metric_description": "偏好排序一致率 + Kendall 秩相关系数",
            "overall_pairwise_agreement": 0,
            "overall_kendall_tau": 0,
            "annotator_pairs": [],
            "trend": [],
        })
    else:  # sft
        base.update({
            "metric_name": "rubric_score",
            "metric_description": "评分量表 + 专家抽检复审",
            "avg_rubric_score": 0,
            "spot_check_rate": 0,
            "spot_check_pass_rate": 0,
            "rubric_distribution": {},
        })

    return base


# -------------------------------------------------------------------------
# 6.4 GET /quality/arbitration/pending
# -------------------------------------------------------------------------
@router.get("/arbitration/pending")
async def list_arbitration_pending(
    current_user: User = Depends(require_roles(UserRole.AUDITOR, UserRole.ANNOTATOR, UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    items, total = await dbi.list_arbitration_pending(
        organization_id=current_user.organization_id,
        page=page,
        page_size=page_size,
    )
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total > 0 else 0,
    }


# -------------------------------------------------------------------------
# 6.5 POST /quality/arbitration/claim
# -------------------------------------------------------------------------
@router.post("/arbitration/claim")
async def claim_arbitration(
    payload: ArbitrationClaimRequest,
    current_user: User = Depends(require_roles(UserRole.AUDITOR, UserRole.ANNOTATOR, UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
    redis: aioredis.Redis = Depends(get_redis),
):
    task = await dbi.get_task(task_id=payload.task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    if task.status.value != "under_review":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Task is not under review")

    lock_key = f"lock:arbitration:{payload.task_id}"
    acquired = await redis.set(lock_key, str(current_user.id), nx=True, ex=10)
    if not acquired:
        existing = await redis.get(lock_key)
        if existing and int(existing) != current_user.id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Arbitration already claimed by another user")

    return {
        "message": "Arbitration claimed",
        "task_id": payload.task_id,
        "arbitrator_id": current_user.id,
    }


# -------------------------------------------------------------------------
# 6.6 POST /quality/arbitration
# -------------------------------------------------------------------------
@router.post("/arbitration")
async def submit_arbitration(
    payload: ArbitrationSubmitRequest,
    current_user: User = Depends(require_roles(UserRole.AUDITOR, UserRole.ANNOTATOR, UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    try:
        return await dbi.submit_arbitration(
            task_id=payload.task_id,
            arbitrator_id=current_user.id,
            decision=payload.decision,
            revised_annotation=payload.revised_annotation,
            comment=payload.comment,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


# -------------------------------------------------------------------------
# 6.7 GET /quality/metrics
# -------------------------------------------------------------------------
@router.get("/metrics")
async def quality_metrics_overview(
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.AUDITOR)),
    dbi: DBInterface = Depends(get_db_interface),
):
    return await dbi.get_quality_metrics_overview(organization_id=current_user.organization_id)


# -------------------------------------------------------------------------
# POST /quality/metric (legacy convenience)
# -------------------------------------------------------------------------
@router.post("/metric", response_model=QualityMetricRead)
async def record_quality_metric(
    payload: QualityMetricCreate,
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.AUDITOR)),
    dbi: DBInterface = Depends(get_db_interface),
):
    return await dbi.record_quality_metric(
        task_id=payload.task_id,
        annotator_id=payload.annotator_id,
        reviewer_id=payload.reviewer_id,
        metric_type=payload.metric_type,
        score=payload.score,
        detail_json=payload.detail_json,
        note=payload.note,
    )
