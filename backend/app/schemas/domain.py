from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from backend_db.db_models import (
    AnnotationType,
    AttemptStatus,
    ExportStatus,
    Modality,
    ProjectStatus,
    QualityMetricType,
    TaskStatus,
    UserRole,
)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class UserRegister(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    organization_id: int


class UserLogin(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int
    username: str
    email: EmailStr
    role: UserRole
    points: int
    is_active: bool
    created_at: datetime


class UserUpdateMe(BaseModel):
    email: EmailStr | None = None


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(min_length=6, max_length=128)


class AdminCreateUser(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    role: UserRole
    organization_id: int


class UpdateRoleRequest(BaseModel):
    role: UserRole


class UpdateActiveRequest(BaseModel):
    is_active: bool


class UpdatePointsRequest(BaseModel):
    delta: int
    reason: str | None = None


# ---------------------------------------------------------------------------
# Project
# ---------------------------------------------------------------------------

class ProjectCreate(BaseModel):
    name: str
    client_name: str
    description: str | None = None
    modality: Modality = Modality.TEXT
    annotation_type: AnnotationType = AnnotationType.RATING
    required_annotations_per_task: int = 1
    show_ai_suggestions: bool = True


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int
    name: str
    client_name: str
    description: str | None
    modality: Modality
    annotation_type: AnnotationType
    status: ProjectStatus
    progress: float
    total_tasks: int
    completed_tasks: int
    required_annotations_per_task: int
    show_ai_suggestions: bool
    created_by: int
    created_at: datetime
    updated_at: datetime


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    status: ProjectStatus | None = None
    show_ai_suggestions: bool | None = None


class ImportTaskContentsRequest(BaseModel):
    task_contents: list[dict[str, Any]]


# ---------------------------------------------------------------------------
# Task
# ---------------------------------------------------------------------------

class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    content_doc_id: str
    status: TaskStatus
    modality: Modality
    annotation_type: AnnotationType
    required_annotations: int
    current_annotations: int
    is_golden: bool = False
    golden_doc_id: str | None = None
    created_at: datetime


class TaskSquareItem(BaseModel):
    id: int
    project_id: int
    project_name: str | None = None
    status: TaskStatus
    modality: Modality
    annotation_type: AnnotationType
    required_annotations: int
    current_annotations: int
    created_at: datetime


class CursorPage(BaseModel):
    items: list[Any]
    next_cursor: str | None = None
    has_more: bool = False


class TaskSubmitRequest(BaseModel):
    annotation_payload: dict[str, Any]


class SaveDraftRequest(BaseModel):
    draft_payload: dict[str, Any]


class ReleaseTaskRequest(BaseModel):
    attempt_id: int
    reason: str | None = None


class RejectTaskRequest(BaseModel):
    attempt_id: int
    reason: str


# ---------------------------------------------------------------------------
# AnnotationAttempt
# ---------------------------------------------------------------------------

class AttemptRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    annotator_id: int
    revision: int
    status: AttemptStatus
    result_doc_id: str | None = None
    lease_expires_at: datetime | None = None
    started_at: datetime | None = None
    submitted_at: datetime | None = None


class MyAttemptItem(BaseModel):
    attempt_id: int
    task_id: int
    project_id: int
    project_name: str | None = None
    annotator_id: int
    revision: int
    status: AttemptStatus
    modality: Modality
    annotation_type: AnnotationType
    result_doc_id: str | None = None
    lease_expires_at: datetime | None = None
    started_at: datetime | None = None
    submitted_at: datetime | None = None


# ---------------------------------------------------------------------------
# Quality
# ---------------------------------------------------------------------------

class GoldenCreateRequest(BaseModel):
    task_id: int
    golden_annotation: dict[str, Any]


class ArbitrationClaimRequest(BaseModel):
    task_id: int


class ArbitrationSubmitRequest(BaseModel):
    task_id: int
    decision: str  # approved / rejected / revised
    revised_annotation: dict[str, Any] | None = None
    comment: str | None = None


class QualityMetricCreate(BaseModel):
    task_id: int
    annotator_id: int
    reviewer_id: int | None = None
    metric_type: QualityMetricType
    score: float
    detail_json: dict[str, Any] = Field(default_factory=dict)
    note: str | None = None


class QualityMetricRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    annotator_id: int
    reviewer_id: int | None
    metric_type: QualityMetricType
    score: float
    detail_json: dict[str, Any]
    note: str | None
    created_at: datetime


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

class CreateVersionRequest(BaseModel):
    version: str
    format: str  # jsonl / coco
    filters: dict[str, Any] | None = None


class DatasetVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    version: str
    format: str
    status: ExportStatus
    total_records: int
    file_path: str | None
    filters_snapshot: dict[str, Any]
    error_message: str | None
    celery_task_id: str | None = None
    created_by: int
    created_at: datetime


# ---------------------------------------------------------------------------
# AI
# ---------------------------------------------------------------------------

class PreAnnotateRequest(BaseModel):
    task_ids: list[int]
    model: str | None = None
    project_id: int


class AIForwardRequest(BaseModel):
    model: str
    messages: list[dict[str, Any]]
    stream: bool = False
    project_id: int


# ---------------------------------------------------------------------------
# Dedup
# ---------------------------------------------------------------------------

class DedupRequest(BaseModel):
    similarity_threshold: float = 0.95


# ---------------------------------------------------------------------------
# Organization
# ---------------------------------------------------------------------------

class OrganizationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)


class OrganizationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created_at: datetime


class OrganizationUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=128)


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------

class PaginatedResponse(BaseModel):
    items: list[Any]
    total: int
    page: int
    page_size: int
    total_pages: int
