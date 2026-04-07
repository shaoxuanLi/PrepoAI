import math

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user, get_db_interface, require_roles
from app.schemas.domain import OrganizationCreate, OrganizationRead, OrganizationUpdate, UserRead
from backend_db.db_interface import DBInterface
from backend_db.db_models import User, UserRole

router = APIRouter()


# -------------------------------------------------------------------------
# 1.1 POST /organizations
# -------------------------------------------------------------------------
@router.post("", response_model=OrganizationRead, status_code=status.HTTP_201_CREATED)
async def create_organization(
    payload: OrganizationCreate,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    """Create a new organization. Admin only."""
    return await dbi.create_organization(name=payload.name)


# -------------------------------------------------------------------------
# 1.2 GET /organizations
# -------------------------------------------------------------------------
@router.get("")
async def list_organizations(
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
):
    """List all organizations. Admin only."""
    orgs, total = await dbi.list_organizations(
        page=page,
        page_size=page_size,
        search=search,
    )
    return {
        "items": [OrganizationRead.model_validate(o) for o in orgs],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total > 0 else 0,
    }


# -------------------------------------------------------------------------
# 1.3 GET /organizations/{org_id}
# -------------------------------------------------------------------------
@router.get("/{org_id}", response_model=OrganizationRead)
async def get_organization(
    org_id: int,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    """Get organization details. Admin only."""
    org = await dbi.get_organization(org_id=org_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    return org


# -------------------------------------------------------------------------
# 1.4 PATCH /organizations/{org_id}
# -------------------------------------------------------------------------
@router.patch("/{org_id}", response_model=OrganizationRead)
async def update_organization(
    org_id: int,
    payload: OrganizationUpdate,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    """Update organization details. Admin only."""
    org = await dbi.get_organization(org_id=org_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return org

    return await dbi.update_organization(org=org, **updates)


# -------------------------------------------------------------------------
# 1.5 DELETE /organizations/{org_id}
# -------------------------------------------------------------------------
@router.delete("/{org_id}", status_code=status.HTTP_200_OK)
async def delete_organization(
    org_id: int,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    """Delete an organization. Admin only. Cannot delete if users or projects exist."""
    org = await dbi.get_organization(org_id=org_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    try:
        await dbi.delete_organization(org_id=org_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"message": "Organization deleted"}


# -------------------------------------------------------------------------
# 1.6 GET /organizations/{org_id}/members
# -------------------------------------------------------------------------
@router.get("/{org_id}/members")
async def list_organization_members(
    org_id: int,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    role: UserRole | None = Query(None),
    is_active: bool | None = Query(None),
    search: str | None = Query(None),
    sort_by: str = Query("id"),
    order: str = Query("asc"),
):
    """List members of an organization. Admin only."""
    org = await dbi.get_organization(org_id=org_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    users, total = await dbi.list_users(
        organization_id=org_id,
        page=page,
        page_size=page_size,
        role=role,
        is_active=is_active,
        search=search,
        sort_by=sort_by,
        order=order,
    )
    return {
        "items": [UserRead.model_validate(u) for u in users],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total > 0 else 0,
    }


# -------------------------------------------------------------------------
# 1.7 GET /organizations/{org_id}/stats
# -------------------------------------------------------------------------
@router.get("/{org_id}/stats")
async def get_organization_stats(
    org_id: int,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    dbi: DBInterface = Depends(get_db_interface),
):
    """Get organization statistics including user counts, project counts, and breakdowns. Admin only."""
    org = await dbi.get_organization(org_id=org_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    return await dbi.get_organization_stats(org_id=org_id)
