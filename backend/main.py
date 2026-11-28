import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from routers import admin, auth, books, borrowings, groups, health, schedule
from routers.books import create_book, get_book, list_books
from routers.borrowings import create_borrowing, get_borrowing, return_borrowing
from services.schedule_service import DEFAULT_SCHEDULE, _schedule_file

app = FastAPI(
    title="Library Management System API",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

_cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:4173").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(schedule.router)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(books.router)
app.include_router(borrowings.router)
app.include_router(groups.router)


@app.get("/docs", include_in_schema=False)
def swagger_ui_redirect_alias():
    """Serve Swagger UI at /docs as well as /api/docs."""
    return get_swagger_ui_html(
        openapi_url="/api/openapi.json",
        title=f"{app.title} - Swagger UI",
    )


@app.get("/redoc", include_in_schema=False)
def redoc_alias():
    """Serve ReDoc at /redoc as well as /api/redoc."""
    return get_redoc_html(
        openapi_url="/api/openapi.json",
        title=f"{app.title} - ReDoc",
    )


@app.get("/openapi.json", include_in_schema=False)
def openapi_alias():
    """Serve the OpenAPI schema at /openapi.json as well as /api/openapi.json."""
    return app.openapi()


@app.get("/api", include_in_schema=False)
@app.get("/api/", include_in_schema=False)
def api_root():
    """Return API metadata and documentation links."""
    return {
        "name": app.title,
        "docs": "/api/docs",
        "redoc": "/api/redoc",
        "openapi": "/api/openapi.json",
        "health": "/api/health/database",
    }


@app.get("/")
def root():
    """Serve the built frontend entrypoint if available, otherwise API metadata."""
    _dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    index_file = _dist / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "Library Management System API"}


# ── Production Static Assets & SPA Fallback ──
_dist_dir = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if (_dist_dir / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(_dist_dir / "assets")), name="static_assets")

if _dist_dir.exists():
    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        target_file = _dist_dir / full_path
        if full_path and target_file.exists() and target_file.is_file():
            return FileResponse(target_file)
        return FileResponse(_dist_dir / "index.html")


__all__ = [
    "app",
    "_schedule_file",
    "DEFAULT_SCHEDULE",
    "create_book",
    "get_book",
    "list_books",
    "create_borrowing",
    "get_borrowing",
    "return_borrowing",
]
