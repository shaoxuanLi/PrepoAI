from datetime import datetime, timedelta, timezone
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from sqlalchemy import Select, func, select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from backend_db.db_models import (
    AnnotationAttempt,
    AnnotationType,
    AttemptStatus,
    DatasetVersion,
    ExportStatus,
    Modality,
    Organization,
    PointsLog,
    Project,
    ProjectStatus,
    QualityMetric,
    QualityMetricType,
    Task,
    TaskStatus,
    User,
    UserRole,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


class DBInterface:
    """Hybrid DB interface: relational metadata in PostgreSQL, flexible content in MongoDB."""

    def __init__(self, pg: AsyncSession, mongo: AsyncIOMotorDatabase):
        self.pg = pg
        self.mongo = mongo

    # =====================================================================
    # Organization
    # =====================================================================

    async def get_organization(self, *, org_id: int) -> Organization | None:
        return await self.pg.get(Organization, org_id)

    async def list_organizations(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
    ) -> tuple[list[Organization], int]:
        base = select(Organization)
        count_base = select(func.count(Organization.id))

        if search:
            pattern = f"%{search}%"
            base = base.where(Organization.name.ilike(pattern))
            count_base = count_base.where(Organization.name.ilike(pattern))

        base = base.order_by(Organization.id.desc()).offset((page - 1) * page_size).limit(page_size)
        total = (await self.pg.execute(count_base)).scalar() or 0
        rows = await self.pg.execute(base)
        return list(rows.scalars().all()), int(total)

    async def create_organization(self, *, name: str) -> Organization:
        org = Organization(name=name)
        self.pg.add(org)
        await self.pg.commit()
        await self.pg.refresh(org)
        return org

    async def update_organization(self, *, org: Organization, name: str | None = None) -> Organization:
        if name is not None:
            org.name = name
        await self.pg.commit()
        await self.pg.refresh(org)
        return org

    async def delete_organization(self, *, org_id: int) -> None:
        # Check for existing users
        user_count = (await self.pg.execute(
            select(func.count(User.id)).where(User.organization_id == org_id)
        )).scalar() or 0
        if user_count > 0:
            raise ValueError("Cannot delete organization with existing users")

        # Check for existing projects
        project_count = (await self.pg.execute(
            select(func.count(Project.id)).where(Project.organization_id == org_id)
        )).scalar() or 0
        if project_count > 0:
            raise ValueError("Cannot delete organization with existing projects")

        org = await self.pg.get(Organization, org_id)
        if org:
            await self.pg.delete(org)
            await self.pg.commit()

    async def get_organization_stats(self, *, org_id: int) -> dict[str, Any]:
        total_users = (await self.pg.execute(
            select(func.count(User.id)).where(User.organization_id == org_id)
        )).scalar() or 0

        active_users = (await self.pg.execute(
            select(func.count(User.id)).where(User.organization_id == org_id, User.is_active == True)
        )).scalar() or 0

        total_projects = (await self.pg.execute(
            select(func.count(Project.id)).where(Project.organization_id == org_id)
        )).scalar() or 0

        # Get user role breakdown
        role_stmt = (
            select(User.role, func.count(User.id))
            .where(User.organization_id == org_id)
            .group_by(User.role)
        )
        role_rows = (await self.pg.execute(role_stmt)).all()
        role_breakdown = {row[0].value: int(row[1]) for row in role_rows}

        # Get project status breakdown
        status_stmt = (
            select(Project.status, func.count(Project.id))
            .where(Project.organization_id == org_id)
            .group_by(Project.status)
        )
        status_rows = (await self.pg.execute(status_stmt)).all()
        status_breakdown = {row[0].value: int(row[1]) for row in status_rows}

        return {
            "organization_id": org_id,
            "total_users": int(total_users),
            "active_users": int(active_users),
            "total_projects": int(total_projects),
            "user_role_breakdown": role_breakdown,
            "project_status_breakdown": status_breakdown,
        }

    # =====================================================================
    # Auth / Users
    # =====================================================================

    async def create_user(
        self,
        *,
        username: str,
        email: str,
        password_hash: str,
        role: UserRole,
        organization_id: int,
    ) -> User:
        user = User(
            username=username,
            email=email,
            password_hash=password_hash,
            role=role,
            organization_id=organization_id,
        )
        self.pg.add(user)
        await self.pg.commit()
        await self.pg.refresh(user)
        return user

    async def get_user(self, *, user_id: int | None = None, username: str | None = None) -> User | None:
        if user_id is not None:
            return await self.pg.get(User, user_id)
        if username is not None:
            stmt = select(User).where(User.username == username)
            row = await self.pg.execute(stmt)
            return row.scalars().first()
        raise ValueError("Provide either user_id or username")

    async def check_user_exists(self, *, username: str, email: str) -> bool:
        stmt = select(User).where(or_(User.username == username, User.email == email))
        result = await self.pg.execute(stmt)
        return result.scalars().first() is not None

    async def check_email_in_use(self, *, email: str, exclude_user_id: int) -> bool:
        stmt = select(User).where(User.email == email, User.id != exclude_user_id)
        result = await self.pg.execute(stmt)
        return result.scalars().first() is not None

    async def update_user_email(self, *, user: User, email: str) -> User:
        user.email = email
        await self.pg.commit()
        await self.pg.refresh(user)
        return user

    async def update_user_password(self, *, user: User, password_hash: str) -> None:
        user.password_hash = password_hash
        await self.pg.commit()

    async def list_users(
        self,
        *,
        organization_id: int,
        page: int = 1,
        page_size: int = 20,
        role: UserRole | None = None,
        is_active: bool | None = None,
        search: str | None = None,
        sort_by: str = "id",
        order: str = "asc",
    ) -> tuple[list[User], int]:
        base = select(User).where(User.organization_id == organization_id)
        count_base = select(func.count(User.id)).where(User.organization_id == organization_id)

        if role is not None:
            base = base.where(User.role == role)
            count_base = count_base.where(User.role == role)
        if is_active is not None:
            base = base.where(User.is_active == is_active)
            count_base = count_base.where(User.is_active == is_active)
        if search:
            pattern = f"%{search}%"
            cond = or_(User.username.ilike(pattern), User.email.ilike(pattern))
            base = base.where(cond)
            count_base = count_base.where(cond)

        sort_col = getattr(User, sort_by, User.id)
        base = base.order_by(sort_col.asc() if order == "asc" else sort_col.desc())
        base = base.offset((page - 1) * page_size).limit(page_size)

        total = (await self.pg.execute(count_base)).scalar() or 0
        rows = await self.pg.execute(base)
        return list(rows.scalars().all()), int(total)

    async def update_user_role(self, *, user: User, role: UserRole) -> User:
        user.role = role
        await self.pg.commit()
        await self.pg.refresh(user)
        return user

    async def update_user_active(self, *, user: User, is_active: bool) -> User:
        user.is_active = is_active
        await self.pg.commit()
        await self.pg.refresh(user)
        return user

    async def adjust_user_points(self, *, user: User, delta: int, reason: str | None = None) -> User:
        new_points = user.points + delta
        if new_points < 0:
            raise ValueError("Points cannot be negative")
        user.points = new_points
        log = PointsLog(user_id=user.id, delta=delta, reason=reason)
        self.pg.add(log)
        await self.pg.commit()
        await self.pg.refresh(user)
        return user

    async def delete_user(self, *, user: User, hard: bool = False) -> None:
        if hard:
            await self.pg.delete(user)
        else:
            user.is_active = False
        await self.pg.commit()

    async def get_user_stats(self, *, user_id: int, start_date: datetime | None = None, end_date: datetime | None = None) -> dict[str, Any]:
        completed_base = select(func.count(AnnotationAttempt.id)).where(
            AnnotationAttempt.annotator_id == user_id,
            AnnotationAttempt.status.in_([AttemptStatus.SUBMITTED, AttemptStatus.APPROVED]),
        )
        in_progress_base = select(func.count(AnnotationAttempt.id)).where(
            AnnotationAttempt.annotator_id == user_id,
            AnnotationAttempt.status == AttemptStatus.CLAIMED,
        )

        if start_date:
            completed_base = completed_base.where(AnnotationAttempt.submitted_at >= start_date)
        if end_date:
            completed_base = completed_base.where(AnnotationAttempt.submitted_at <= end_date)

        total_completed = (await self.pg.execute(completed_base)).scalar() or 0
        total_in_progress = (await self.pg.execute(in_progress_base)).scalar() or 0

        user = await self.pg.get(User, user_id)

        return {
            "user_id": user_id,
            "username": user.username if user else "",
            "role": user.role.value if user else "",
            "total_tasks_completed": int(total_completed),
            "total_tasks_in_progress": int(total_in_progress),
            "avg_completion_time_seconds": 0,
            "quality_scores": {
                "weighted_kappa_avg": 0,
                "pairwise_agreement_avg": 0,
                "golden_match_accuracy": 0,
                "arbitration_pass_rate": 0,
            },
            "points_total": user.points if user else 0,
            "points_earned_period": 0,
            "earnings": {
                "total_earnings": 0,
                "period_earnings": 0,
                "currency": "CNY",
            },
            "daily_output": [],
        }

    # =====================================================================
    # Projects
    # =====================================================================

    async def create_project(
        self,
        *,
        name: str,
        client_name: str,
        description: str | None = None,
        modality: Modality = Modality.TEXT,
        annotation_type: AnnotationType = AnnotationType.RATING,
        required_annotations_per_task: int = 1,
        show_ai_suggestions: bool = True,
        created_by: int,
        organization_id: int,
    ) -> Project:
        project = Project(
            name=name,
            client_name=client_name,
            description=description,
            modality=modality,
            annotation_type=annotation_type,
            required_annotations_per_task=required_annotations_per_task,
            show_ai_suggestions=show_ai_suggestions,
            created_by=created_by,
            organization_id=organization_id,
        )
        self.pg.add(project)
        await self.pg.commit()
        await self.pg.refresh(project)
        return project

    async def get_project(self, *, project_id: int) -> Project | None:
        return await self.pg.get(Project, project_id)

    async def list_projects(
        self,
        *,
        organization_id: int,
        created_by: int | None = None,
        page: int = 1,
        page_size: int = 20,
        status: ProjectStatus | None = None,
        modality: Modality | None = None,
        annotation_type: AnnotationType | None = None,
        search: str | None = None,
    ) -> tuple[list[Project], int]:
        base = select(Project).where(Project.organization_id == organization_id)
        count_base = select(func.count(Project.id)).where(Project.organization_id == organization_id)

        if created_by is not None:
            base = base.where(Project.created_by == created_by)
            count_base = count_base.where(Project.created_by == created_by)
        if status is not None:
            base = base.where(Project.status == status)
            count_base = count_base.where(Project.status == status)
        if modality is not None:
            base = base.where(Project.modality == modality)
            count_base = count_base.where(Project.modality == modality)
        if annotation_type is not None:
            base = base.where(Project.annotation_type == annotation_type)
            count_base = count_base.where(Project.annotation_type == annotation_type)
        if search:
            pattern = f"%{search}%"
            cond = or_(Project.name.ilike(pattern), Project.client_name.ilike(pattern))
            base = base.where(cond)
            count_base = count_base.where(cond)

        base = base.order_by(Project.id.desc()).offset((page - 1) * page_size).limit(page_size)
        total = (await self.pg.execute(count_base)).scalar() or 0
        rows = await self.pg.execute(base)
        return list(rows.scalars().all()), int(total)

    async def update_project(self, *, project: Project, **kwargs: Any) -> Project:
        for k, v in kwargs.items():
            if v is not None:
                setattr(project, k, v)
        await self.pg.commit()
        await self.pg.refresh(project)
        return project

    async def delete_project(self, *, project_id: int) -> None:
        # Check for active tasks
        active_count = (await self.pg.execute(
            select(func.count(Task.id)).where(
                Task.project_id == project_id,
                Task.status.in_([TaskStatus.IN_PROGRESS, TaskStatus.UNDER_REVIEW]),
            )
        )).scalar() or 0
        if active_count > 0:
            raise ValueError("Project has active tasks")

        project = await self.pg.get(Project, project_id)
        if project:
            await self.pg.delete(project)
            await self.pg.commit()

    async def update_project_progress(self, *, project_id: int) -> None:
        total_stmt = select(func.count(Task.id)).where(Task.project_id == project_id)
        finalized_stmt = select(func.count(Task.id)).where(
            Task.project_id == project_id,
            Task.status == TaskStatus.FINALIZED,
        )
        total = (await self.pg.execute(total_stmt)).scalar() or 0
        finalized = (await self.pg.execute(finalized_stmt)).scalar() or 0

        project = await self.pg.get(Project, project_id)
        if project and total > 0:
            project.progress = round(finalized / total, 4)
            project.completed_tasks = finalized
            project.total_tasks = total
            if finalized == total:
                project.status = ProjectStatus.COMPLETED
            await self.pg.commit()

    async def get_project_stats(self, *, project_id: int) -> dict[str, Any]:
        project = await self.pg.get(Project, project_id)
        if not project:
            return {}

        status_stmt = (
            select(Task.status, func.count(Task.id))
            .where(Task.project_id == project_id)
            .group_by(Task.status)
        )
        status_rows = (await self.pg.execute(status_stmt)).all()
        breakdown = {row[0].value: int(row[1]) for row in status_rows}

        total = sum(breakdown.values())
        finalized = breakdown.get("finalized", 0)

        return {
            "project_id": project_id,
            "project_name": project.name,
            "status": project.status.value,
            "progress": round(finalized / total, 4) if total > 0 else 0,
            "total_tasks": total,
            "task_breakdown": {
                "pending": breakdown.get("pending", 0),
                "in_progress": breakdown.get("in_progress", 0),
                "annotated": breakdown.get("annotated", 0),
                "under_review": breakdown.get("under_review", 0),
                "finalized": finalized,
            },
            "annotator_stats": [],
            "quality_summary": {
                "avg_consistency_metric": 0,
                "avg_golden_accuracy": 0,
                "arbitration_total": 0,
                "arbitration_approved": 0,
            },
            "cost_summary": {
                "total_points_spent": 0,
                "total_cost_cny": 0,
                "total_ai_tokens": 0,
            },
            "daily_progress": [],
        }

    # =====================================================================
    # Task content & import
    # =====================================================================

    async def import_task_contents(
        self,
        *,
        project_id: int,
        task_contents: list[dict[str, Any]],
    ) -> list[Task]:
        project = await self.pg.get(Project, project_id)
        if not project:
            raise ValueError("Project not found")

        inserted = await self.mongo["task_content"].insert_many(
            [
                {
                    **item,
                    "project_id": project_id,
                    "annotation_type": project.annotation_type.value,
                    "created_at": _now(),
                }
                for item in task_contents
            ]
        )

        tasks = [
            Task(
                project_id=project_id,
                modality=project.modality,
                annotation_type=project.annotation_type,
                content_doc_id=str(doc_id),
                required_annotations=project.required_annotations_per_task,
                status=TaskStatus.PENDING,
            )
            for doc_id in inserted.inserted_ids
        ]
        self.pg.add_all(tasks)

        if project.status == ProjectStatus.BLANK:
            project.status = ProjectStatus.IN_PROGRESS
        project.total_tasks += len(tasks)

        await self.pg.commit()
        for t in tasks:
            await self.pg.refresh(t)
        return tasks

    # =====================================================================
    # Task square & content
    # =====================================================================

    async def list_task_square(
        self,
        *,
        organization_id: int,
        cursor: int | None = None,
        limit: int = 20,
        modality: Modality | None = None,
        annotation_type: AnnotationType | None = None,
        project_id: int | None = None,
    ) -> tuple[list[dict[str, Any]], str | None, bool]:
        """Return tasks for the task square with cursor pagination."""
        import base64
        import json

        base = (
            select(Task, Project.name.label("project_name"))
            .join(Project, Task.project_id == Project.id)
            .where(
                Project.organization_id == organization_id,
                or_(
                    Task.status == TaskStatus.PENDING,
                    and_(
                        Task.status == TaskStatus.IN_PROGRESS,
                        Task.current_annotations < Task.required_annotations,
                    ),
                ),
            )
        )

        if cursor is not None:
            base = base.where(Task.id < cursor)
        if modality is not None:
            base = base.where(Task.modality == modality)
        if annotation_type is not None:
            base = base.where(Task.annotation_type == annotation_type)
        if project_id is not None:
            base = base.where(Task.project_id == project_id)

        base = base.order_by(Task.id.desc()).limit(limit + 1)
        rows = (await self.pg.execute(base)).all()

        has_more = len(rows) > limit
        items = rows[:limit]

        result_items = []
        for row in items:
            task = row[0]
            pname = row[1]
            result_items.append({
                "id": task.id,
                "project_id": task.project_id,
                "project_name": pname,
                "status": task.status.value,
                "modality": task.modality.value,
                "annotation_type": task.annotation_type.value,
                "required_annotations": task.required_annotations,
                "current_annotations": task.current_annotations,
                "created_at": task.created_at.isoformat() if task.created_at else None,
            })

        next_cursor = None
        if has_more and result_items:
            cursor_data = {"id": result_items[-1]["id"]}
            next_cursor = base64.b64encode(json.dumps(cursor_data).encode()).decode()

        return result_items, next_cursor, has_more

    async def list_my_attempts(
        self,
        *,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
        status: AttemptStatus | None = None,
        project_id: int | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        base = (
            select(AnnotationAttempt, Task, Project.name.label("project_name"))
            .join(Task, AnnotationAttempt.task_id == Task.id)
            .join(Project, Task.project_id == Project.id)
            .where(AnnotationAttempt.annotator_id == user_id)
        )
        count_base = (
            select(func.count(AnnotationAttempt.id))
            .where(AnnotationAttempt.annotator_id == user_id)
        )

        if status is not None:
            base = base.where(AnnotationAttempt.status == status)
            count_base = count_base.where(AnnotationAttempt.status == status)
        if project_id is not None:
            base = base.where(Task.project_id == project_id)
            count_base = count_base.join(Task, AnnotationAttempt.task_id == Task.id).where(Task.project_id == project_id)

        base = base.order_by(AnnotationAttempt.id.desc()).offset((page - 1) * page_size).limit(page_size)
        total = (await self.pg.execute(count_base)).scalar() or 0
        rows = (await self.pg.execute(base)).all()

        items = []
        for row in rows:
            attempt = row[0]
            task = row[1]
            pname = row[2]
            items.append({
                "attempt_id": attempt.id,
                "task_id": attempt.task_id,
                "project_id": task.project_id,
                "project_name": pname,
                "annotator_id": attempt.annotator_id,
                "revision": attempt.revision,
                "status": attempt.status.value,
                "modality": task.modality.value,
                "annotation_type": task.annotation_type.value,
                "result_doc_id": attempt.result_doc_id,
                "lease_expires_at": attempt.lease_expires_at.isoformat() if attempt.lease_expires_at else None,
                "started_at": attempt.started_at.isoformat() if attempt.started_at else None,
                "submitted_at": attempt.submitted_at.isoformat() if attempt.submitted_at else None,
            })

        return items, int(total)

    async def get_task(self, *, task_id: int) -> Task | None:
        return await self.pg.get(Task, task_id)

    async def get_task_content(self, *, task: Task, user_role: UserRole, show_ai: bool) -> dict[str, Any] | None:
        doc = await self.mongo["task_content"].find_one({"_id": ObjectId(task.content_doc_id)})
        if not doc:
            return None
        doc["_id"] = str(doc["_id"])

        # View isolation
        if user_role == UserRole.ANNOTATOR:
            doc.pop("is_golden", None)
            doc.pop("golden_doc_id", None)
            if not show_ai:
                doc.pop("ai_pre_annotation", None)

        return doc

    # =====================================================================
    # Annotator actions
    # =====================================================================

    async def claim_task(self, *, task_id: int, user_id: int) -> AnnotationAttempt:
        task = await self.pg.get(Task, task_id)
        if not task:
            raise ValueError("Task not found")
        if task.current_annotations >= task.required_annotations:
            raise ValueError("No available annotation slots")

        # Check if user already has an active attempt
        existing = (await self.pg.execute(
            select(AnnotationAttempt).where(
                AnnotationAttempt.task_id == task_id,
                AnnotationAttempt.annotator_id == user_id,
                AnnotationAttempt.status == AttemptStatus.CLAIMED,
            )
        )).scalars().first()
        if existing:
            raise ValueError("You already have an active attempt for this task")

        now = _now()
        attempt = AnnotationAttempt(
            task_id=task_id,
            annotator_id=user_id,
            revision=1,
            status=AttemptStatus.CLAIMED,
            lease_expires_at=now + timedelta(hours=2),
            started_at=now,
        )

        # Check for previous rejected attempt to get the right revision
        prev = (await self.pg.execute(
            select(AnnotationAttempt)
            .where(
                AnnotationAttempt.task_id == task_id,
                AnnotationAttempt.annotator_id == user_id,
            )
            .order_by(AnnotationAttempt.revision.desc())
            .limit(1)
        )).scalars().first()
        if prev:
            attempt.revision = prev.revision + 1

        self.pg.add(attempt)

        if task.status == TaskStatus.PENDING:
            task.status = TaskStatus.IN_PROGRESS

        await self.pg.commit()
        await self.pg.refresh(attempt)
        return attempt

    async def heartbeat_task(self, *, task_id: int, user_id: int) -> AnnotationAttempt:
        attempt = (await self.pg.execute(
            select(AnnotationAttempt).where(
                AnnotationAttempt.task_id == task_id,
                AnnotationAttempt.annotator_id == user_id,
                AnnotationAttempt.status == AttemptStatus.CLAIMED,
            )
        )).scalars().first()
        if not attempt:
            raise ValueError("No active attempt for this task")
        if attempt.lease_expires_at and attempt.lease_expires_at < _now():
            raise ValueError("Lease already expired")

        attempt.lease_expires_at = _now() + timedelta(minutes=30)
        await self.pg.commit()
        await self.pg.refresh(attempt)
        return attempt

    async def submit_annotation(
        self,
        *,
        task_id: int,
        user_id: int,
        annotation_payload: dict[str, Any],
    ) -> dict[str, Any]:
        attempt = (await self.pg.execute(
            select(AnnotationAttempt).where(
                AnnotationAttempt.task_id == task_id,
                AnnotationAttempt.annotator_id == user_id,
                AnnotationAttempt.status == AttemptStatus.CLAIMED,
            )
        )).scalars().first()
        if not attempt:
            raise ValueError("No active attempt for this task")
        if attempt.lease_expires_at and attempt.lease_expires_at < _now():
            raise ValueError("Lease expired, attempt reclaimed")

        task = await self.pg.get(Task, task_id)
        if not task:
            raise ValueError("Task not found")

        # Write to MongoDB
        result = await self.mongo["annotation_result"].insert_one({
            "task_id": task_id,
            "project_id": task.project_id,
            "attempt_id": attempt.id,
            "annotator_id": user_id,
            "revision": attempt.revision,
            "payload": annotation_payload,
            "submitted_at": _now(),
        })

        attempt.result_doc_id = str(result.inserted_id)
        attempt.status = AttemptStatus.SUBMITTED
        attempt.submitted_at = _now()

        task.current_annotations += 1
        if task.current_annotations >= task.required_annotations:
            task.status = TaskStatus.ANNOTATED

        await self.pg.commit()
        await self.pg.refresh(attempt)

        return {
            "attempt_id": attempt.id,
            "task_id": task_id,
            "status": attempt.status.value,
            "result_doc_id": attempt.result_doc_id,
            "submitted_at": attempt.submitted_at.isoformat() if attempt.submitted_at else None,
            "task_status": task.status.value,
        }

    async def release_task(self, *, task_id: int, attempt_id: int) -> dict[str, Any]:
        attempt = await self.pg.get(AnnotationAttempt, attempt_id)
        if not attempt or attempt.task_id != task_id:
            raise ValueError("Attempt not found")

        attempt.status = AttemptStatus.REJECTED

        task = await self.pg.get(Task, task_id)
        # Check if any other active attempts exist
        active = (await self.pg.execute(
            select(func.count(AnnotationAttempt.id)).where(
                AnnotationAttempt.task_id == task_id,
                AnnotationAttempt.status == AttemptStatus.CLAIMED,
                AnnotationAttempt.id != attempt_id,
            )
        )).scalar() or 0

        task_status = task.status.value if task else "pending"
        if task and active == 0:
            task.status = TaskStatus.PENDING
            task_status = "pending"

        await self.pg.commit()
        return {
            "attempt_id": attempt_id,
            "task_id": task_id,
            "attempt_status": "rejected",
            "task_status": task_status,
            "draft_preserved": True,
        }

    # =====================================================================
    # Review actions
    # =====================================================================

    async def mark_under_review(self, *, task_id: int) -> Task:
        task = await self.pg.get(Task, task_id)
        if not task:
            raise ValueError("Task not found")
        task.status = TaskStatus.UNDER_REVIEW
        await self.pg.commit()
        await self.pg.refresh(task)
        return task

    async def finalize_task(self, *, task_id: int) -> Task:
        task = await self.pg.get(Task, task_id)
        if not task:
            raise ValueError("Task not found")
        if task.status not in (TaskStatus.ANNOTATED, TaskStatus.UNDER_REVIEW):
            raise ValueError("Task cannot be finalized from current status")

        task.status = TaskStatus.FINALIZED

        # Approve all submitted attempts
        submitted = (await self.pg.execute(
            select(AnnotationAttempt).where(
                AnnotationAttempt.task_id == task_id,
                AnnotationAttempt.status == AttemptStatus.SUBMITTED,
            )
        )).scalars().all()

        for attempt in submitted:
            attempt.status = AttemptStatus.APPROVED

        await self.pg.commit()
        await self.pg.refresh(task)
        await self.update_project_progress(project_id=task.project_id)
        return task

    async def reject_attempt(
        self,
        *,
        task_id: int,
        attempt_id: int,
        reason: str,
    ) -> dict[str, Any]:
        attempt = await self.pg.get(AnnotationAttempt, attempt_id)
        if not attempt or attempt.task_id != task_id:
            raise ValueError("Attempt not found")

        attempt.status = AttemptStatus.REJECTED

        # Create new attempt for same annotator
        now = _now()
        new_attempt = AnnotationAttempt(
            task_id=task_id,
            annotator_id=attempt.annotator_id,
            revision=attempt.revision + 1,
            status=AttemptStatus.CLAIMED,
            lease_expires_at=now + timedelta(hours=2),
            started_at=now,
        )
        self.pg.add(new_attempt)

        task = await self.pg.get(Task, task_id)
        if task:
            task.status = TaskStatus.IN_PROGRESS
            task.current_annotations = max(0, task.current_annotations - 1)

        await self.pg.commit()
        await self.pg.refresh(new_attempt)

        return {
            "rejected_attempt_id": attempt_id,
            "new_attempt_id": new_attempt.id,
            "new_revision": new_attempt.revision,
            "task_id": task_id,
            "task_status": "in_progress",
        }

    async def get_task_attempts(self, *, task_id: int, user_id: int | None = None) -> list[dict[str, Any]]:
        base = (
            select(AnnotationAttempt, User.username)
            .join(User, AnnotationAttempt.annotator_id == User.id)
            .where(AnnotationAttempt.task_id == task_id)
        )
        if user_id is not None:
            base = base.where(AnnotationAttempt.annotator_id == user_id)
        base = base.order_by(AnnotationAttempt.id.asc())

        rows = (await self.pg.execute(base)).all()
        return [
            {
                "attempt_id": row[0].id,
                "annotator_id": row[0].annotator_id,
                "annotator_username": row[1],
                "revision": row[0].revision,
                "status": row[0].status.value,
                "result_doc_id": row[0].result_doc_id,
                "started_at": row[0].started_at.isoformat() if row[0].started_at else None,
                "submitted_at": row[0].submitted_at.isoformat() if row[0].submitted_at else None,
            }
            for row in rows
        ]

    # =====================================================================
    # Annotations
    # =====================================================================

    async def get_annotation_result(self, *, attempt_id: int) -> dict[str, Any] | None:
        attempt = await self.pg.get(AnnotationAttempt, attempt_id)
        if not attempt or not attempt.result_doc_id:
            return None
        result = await self.mongo["annotation_result"].find_one(
            {"_id": ObjectId(attempt.result_doc_id)}
        )
        if result:
            result["_id"] = str(result["_id"])
        return result

    async def get_task_annotation_results(self, *, task_id: int) -> list[dict[str, Any]]:
        task = await self.pg.get(Task, task_id)
        if not task:
            return []

        attempts = (await self.pg.execute(
            select(AnnotationAttempt).where(
                AnnotationAttempt.task_id == task_id,
                AnnotationAttempt.result_doc_id.isnot(None),
            ).order_by(AnnotationAttempt.id.asc())
        )).scalars().all()

        results = []
        for attempt in attempts:
            doc = await self.mongo["annotation_result"].find_one(
                {"_id": ObjectId(attempt.result_doc_id)}
            )
            annotation = doc.get("payload", {}) if doc else {}
            results.append({
                "attempt_id": attempt.id,
                "annotator_id": attempt.annotator_id,
                "revision": attempt.revision,
                "annotation": annotation,
                "submitted_at": attempt.submitted_at.isoformat() if attempt.submitted_at else None,
            })

        return results

    # =====================================================================
    # Quality — Golden standard
    # =====================================================================

    async def create_golden(self, *, task_id: int, golden_annotation: dict[str, Any]) -> dict[str, Any]:
        task = await self.pg.get(Task, task_id)
        if not task:
            raise ValueError("Task not found")

        result = await self.mongo["golden_standard"].insert_one({
            "task_id": task_id,
            "project_id": task.project_id,
            "annotation": golden_annotation,
            "created_at": _now(),
        })

        task.is_golden = True
        task.golden_doc_id = str(result.inserted_id)
        await self.pg.commit()

        return {
            "message": "Golden standard created",
            "task_id": task_id,
            "golden_doc_id": str(result.inserted_id),
        }

    async def list_golden(
        self,
        *,
        organization_id: int,
        page: int = 1,
        page_size: int = 20,
        project_id: int | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        base = (
            select(Task, Project.name.label("project_name"))
            .join(Project, Task.project_id == Project.id)
            .where(
                Project.organization_id == organization_id,
                Task.is_golden == True,
            )
        )
        count_base = (
            select(func.count(Task.id))
            .join(Project, Task.project_id == Project.id)
            .where(
                Project.organization_id == organization_id,
                Task.is_golden == True,
            )
        )

        if project_id is not None:
            base = base.where(Task.project_id == project_id)
            count_base = count_base.where(Task.project_id == project_id)

        base = base.order_by(Task.id.desc()).offset((page - 1) * page_size).limit(page_size)
        total = (await self.pg.execute(count_base)).scalar() or 0
        rows = (await self.pg.execute(base)).all()

        items = []
        for row in rows:
            task = row[0]
            pname = row[1]
            items.append({
                "task_id": task.id,
                "project_id": task.project_id,
                "project_name": pname,
                "golden_doc_id": task.golden_doc_id,
                "created_at": task.created_at.isoformat() if task.created_at else None,
            })

        return items, int(total)

    # =====================================================================
    # Quality — Arbitration
    # =====================================================================

    async def list_arbitration_pending(
        self,
        *,
        organization_id: int,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        base = (
            select(Task, Project.name.label("project_name"))
            .join(Project, Task.project_id == Project.id)
            .where(
                Project.organization_id == organization_id,
                Task.status == TaskStatus.UNDER_REVIEW,
            )
        )
        count_base = (
            select(func.count(Task.id))
            .join(Project, Task.project_id == Project.id)
            .where(
                Project.organization_id == organization_id,
                Task.status == TaskStatus.UNDER_REVIEW,
            )
        )

        base = base.order_by(Task.id.desc()).offset((page - 1) * page_size).limit(page_size)
        total = (await self.pg.execute(count_base)).scalar() or 0
        rows = (await self.pg.execute(base)).all()

        items = []
        for row in rows:
            task = row[0]
            pname = row[1]
            items.append({
                "task_id": task.id,
                "project_id": task.project_id,
                "project_name": pname,
                "annotation_type": task.annotation_type.value,
                "status": task.status.value,
                "trigger_reason": "manual",
                "claimed_by_arbitrator": None,
                "created_at": task.created_at.isoformat() if task.created_at else None,
            })

        return items, int(total)

    async def submit_arbitration(
        self,
        *,
        task_id: int,
        arbitrator_id: int,
        decision: str,
        revised_annotation: dict[str, Any] | None = None,
        comment: str | None = None,
    ) -> dict[str, Any]:
        task = await self.pg.get(Task, task_id)
        if not task:
            raise ValueError("Task not found")
        if task.status != TaskStatus.UNDER_REVIEW:
            raise ValueError("Task is not under review")

        new_task_status = task.status.value
        if decision == "approved":
            task.status = TaskStatus.FINALIZED
            new_task_status = "finalized"
            # Approve all submitted attempts
            submitted = (await self.pg.execute(
                select(AnnotationAttempt).where(
                    AnnotationAttempt.task_id == task_id,
                    AnnotationAttempt.status == AttemptStatus.SUBMITTED,
                )
            )).scalars().all()
            for att in submitted:
                att.status = AttemptStatus.APPROVED

        elif decision == "rejected":
            # Find the submitted attempt and reject + create new
            submitted = (await self.pg.execute(
                select(AnnotationAttempt).where(
                    AnnotationAttempt.task_id == task_id,
                    AnnotationAttempt.status == AttemptStatus.SUBMITTED,
                ).order_by(AnnotationAttempt.id.desc()).limit(1)
            )).scalars().first()
            if submitted:
                submitted.status = AttemptStatus.REJECTED
                now = _now()
                new_att = AnnotationAttempt(
                    task_id=task_id,
                    annotator_id=submitted.annotator_id,
                    revision=submitted.revision + 1,
                    status=AttemptStatus.CLAIMED,
                    lease_expires_at=now + timedelta(hours=2),
                    started_at=now,
                )
                self.pg.add(new_att)
            task.status = TaskStatus.IN_PROGRESS
            task.current_annotations = max(0, task.current_annotations - 1)
            new_task_status = "in_progress"

        elif decision == "revised":
            if revised_annotation:
                # Store revised annotation in MongoDB
                await self.mongo["annotation_result"].insert_one({
                    "task_id": task_id,
                    "project_id": task.project_id,
                    "annotator_id": arbitrator_id,
                    "revision": 0,
                    "payload": revised_annotation,
                    "is_arbitration_revision": True,
                    "submitted_at": _now(),
                })
            task.status = TaskStatus.FINALIZED
            new_task_status = "finalized"

        # Record quality metric
        metric = QualityMetric(
            task_id=task_id,
            annotator_id=arbitrator_id,
            reviewer_id=arbitrator_id,
            metric_type=QualityMetricType.ARBITRATION,
            score=1.0 if decision == "approved" else 0.0,
            detail_json={"decision": decision, "comment": comment or ""},
        )
        self.pg.add(metric)

        await self.pg.commit()
        await self.pg.refresh(metric)

        if decision in ("approved", "revised"):
            await self.update_project_progress(project_id=task.project_id)

        return {
            "message": "Arbitration submitted",
            "task_id": task_id,
            "decision": decision,
            "new_task_status": new_task_status,
            "quality_metric_id": metric.id,
        }

    # =====================================================================
    # Quality — Metrics
    # =====================================================================

    async def record_quality_metric(
        self,
        *,
        task_id: int,
        annotator_id: int,
        metric_type: QualityMetricType,
        score: float,
        reviewer_id: int | None = None,
        detail_json: dict[str, Any] | None = None,
        note: str | None = None,
    ) -> QualityMetric:
        metric = QualityMetric(
            task_id=task_id,
            annotator_id=annotator_id,
            reviewer_id=reviewer_id,
            metric_type=metric_type,
            score=score,
            detail_json=detail_json or {},
            note=note,
        )
        self.pg.add(metric)
        await self.pg.commit()
        await self.pg.refresh(metric)
        return metric

    async def get_quality_metrics_overview(self, *, organization_id: int) -> dict[str, Any]:
        total = (await self.pg.execute(select(func.count(QualityMetric.id)))).scalar() or 0
        avg_score = (await self.pg.execute(select(func.avg(QualityMetric.score)))).scalar() or 0.0

        return {
            "summary": {
                "avg_golden_accuracy": round(float(avg_score), 4),
                "total_arbitrations": int(total),
                "arbitration_approved": 0,
                "arbitration_rejected": 0,
                "arbitration_revised": 0,
            },
            "by_annotation_type": {},
            "annotator_quality": [],
            "trend": [],
        }

    # =====================================================================
    # Export
    # =====================================================================

    async def create_dataset_version(
        self,
        *,
        project_id: int,
        version: str,
        format: str,
        filters: dict[str, Any] | None = None,
        created_by: int,
    ) -> DatasetVersion:
        # Check duplicate version
        existing = (await self.pg.execute(
            select(DatasetVersion).where(
                DatasetVersion.project_id == project_id,
                DatasetVersion.version == version,
            )
        )).scalars().first()
        if existing:
            raise ValueError("Version already exists")

        dv = DatasetVersion(
            project_id=project_id,
            version=version,
            format=format,
            filters_snapshot=filters or {},
            created_by=created_by,
        )
        self.pg.add(dv)
        await self.pg.commit()
        await self.pg.refresh(dv)
        return dv

    async def list_dataset_versions(
        self,
        *,
        project_id: int,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[DatasetVersion], int]:
        base = select(DatasetVersion).where(DatasetVersion.project_id == project_id)
        count_base = select(func.count(DatasetVersion.id)).where(DatasetVersion.project_id == project_id)

        base = base.order_by(DatasetVersion.id.desc()).offset((page - 1) * page_size).limit(page_size)
        total = (await self.pg.execute(count_base)).scalar() or 0
        rows = await self.pg.execute(base)
        return list(rows.scalars().all()), int(total)

    async def get_dataset_version(self, *, version_id: int) -> DatasetVersion | None:
        return await self.pg.get(DatasetVersion, version_id)

    async def export_finalized_tasks(self, *, project_id: int) -> list[dict[str, Any]]:
        stmt = select(Task).where(
            Task.project_id == project_id,
            Task.status == TaskStatus.FINALIZED,
        )
        rows = await self.pg.execute(stmt)
        tasks = list(rows.scalars().all())

        export = []
        for task in tasks:
            content = await self.mongo["task_content"].find_one(
                {"_id": ObjectId(task.content_doc_id)}
            )
            if content:
                content["_id"] = str(content["_id"])

            # Get all approved annotations for this task
            attempts = (await self.pg.execute(
                select(AnnotationAttempt).where(
                    AnnotationAttempt.task_id == task.id,
                    AnnotationAttempt.status == AttemptStatus.APPROVED,
                )
            )).scalars().all()

            annotations = []
            for att in attempts:
                if att.result_doc_id:
                    ann = await self.mongo["annotation_result"].find_one(
                        {"_id": ObjectId(att.result_doc_id)}
                    )
                    if ann:
                        ann["_id"] = str(ann["_id"])
                        annotations.append(ann)

            export.append({
                "task_id": task.id,
                "project_id": task.project_id,
                "modality": task.modality.value,
                "content": content,
                "annotations": annotations,
            })

        return export
