from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse

from app.api.deps import get_current_user, get_mongo, require_roles
from backend_db.db_models import User, UserRole

router = APIRouter()


# -------------------------------------------------------------------------
# 9.1 POST /files/upload
# -------------------------------------------------------------------------
@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile = File(...),
    project_id: int | None = Form(None),
    category: str | None = Form(None),
    current_user: User = Depends(require_roles(UserRole.EMPLOYER, UserRole.ADMIN)),
    mongo=Depends(get_mongo),
):
    import hashlib
    from datetime import datetime, timezone

    content = await file.read()
    file_id = hashlib.sha256(content + str(datetime.now(timezone.utc)).encode()).hexdigest()[:24]

    await mongo["files"].insert_one({
        "_id": file_id,
        "filename": file.filename,
        "content_type": file.content_type,
        "file_size": len(content),
        "data": content,
        "project_id": project_id,
        "category": category,
        "organization_id": current_user.organization_id,
        "uploaded_by": current_user.id,
        "uploaded_at": datetime.now(timezone.utc),
    })

    return {
        "file_id": file_id,
        "filename": file.filename,
        "file_size": len(content),
        "content_type": file.content_type,
        "download_url": f"/api/v1/files/{file_id}",
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }


# -------------------------------------------------------------------------
# 9.2 GET /files/{file_id}
# -------------------------------------------------------------------------
@router.get("/{file_id}")
async def download_file(
    file_id: str,
    current_user: User = Depends(get_current_user),
    mongo=Depends(get_mongo),
):
    doc = await mongo["files"].find_one({"_id": file_id})
    if not doc or doc.get("organization_id") != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")

    import io
    return StreamingResponse(
        io.BytesIO(doc["data"]),
        media_type=doc.get("content_type", "application/octet-stream"),
        headers={"Content-Disposition": f'attachment; filename="{doc.get("filename", "file")}"'},
    )
