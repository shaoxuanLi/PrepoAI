from fastapi import APIRouter

from app.api.routes import ai, annotations, auth, dashboard, dedup, export, files, organizations, projects, quality, system, tasks, ws

api_router = APIRouter()
api_router.include_router(system.router, tags=["system"])
api_router.include_router(organizations.router, prefix="/organizations", tags=["organizations"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(projects.router, prefix="/projects", tags=["projects"])
api_router.include_router(tasks.router, prefix="/tasks", tags=["tasks"])
api_router.include_router(annotations.router, prefix="/annotations", tags=["annotations"])
api_router.include_router(quality.router, prefix="/quality", tags=["quality"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
api_router.include_router(export.router, prefix="/export", tags=["export"])
api_router.include_router(files.router, prefix="/files", tags=["files"])
api_router.include_router(ai.router, prefix="/ai", tags=["ai"])
api_router.include_router(dedup.router, prefix="/dedup", tags=["dedup"])
api_router.include_router(ws.router, prefix="/ws", tags=["websocket"])
