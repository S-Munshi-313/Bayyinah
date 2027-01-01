from html import escape
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.investigations import require_local_development, require_direct_loopback
from fastapi import Request
from fastapi.responses import JSONResponse, RedirectResponse
from app.api.v1.router import api_router
from app.api.v1.desk import router as desk_router
from app.core.config import settings
from app.connectors.builtin import register_builtin_connectors


# Register built-in connectors when the application loads.
register_builtin_connectors()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description='A local-first investigation and evidence workspace.',
    debug=False,
)

app.include_router(
    api_router,
    prefix=settings.api_v1_prefix,
)


@app.middleware("http")
async def protect_local(request: Request, call_next):
    if settings.environment == "local":
        size = request.headers.get("content-length")
        if size and (not size.isdigit() or len(size) > 9 or int(size) > 32 * 1024 * 1024):
            return JSONResponse({"detail": "Request too large. Split the investigation before saving."}, 413)
        try:
            require_direct_loopback(request)
            origin = request.headers.getlist("origin")
            if ((origin and origin != [str(request.base_url).rstrip("/")]) or
                    request.headers.get("sec-fetch-site", "none") not in {"same-origin", "none"}):
                raise HTTPException(403)
            if request.method not in {"GET", "HEAD"} and "sec-fetch-site" in request.headers and not origin:
                raise HTTPException(403)
        except HTTPException:
            return JSONResponse({"detail": "Open Bayyinah directly on this computer."}, 403)
    response = await call_next(request)
    if settings.environment == "local":
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
            "frame-ancestors 'self'; object-src 'none'; base-uri 'none'; form-action 'self'"
        )
    return response


@app.get("/", tags=["Root"])
async def root():
    if settings.environment == "local":
        return RedirectResponse("/workspace/")
    return {
        "application": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "documentation": "/docs",
    }

app.include_router(desk_router, prefix=settings.api_v1_prefix)
workspace_dist = Path(__file__).resolve().parents[2] / "frontend" / "bundle"
if not (workspace_dist / "index.html").is_file():
    workspace_dist = workspace_dist.parent / "dist"


@app.get("/favicon.ico", include_in_schema=False)
@app.get("/workspace/favicon.ico", include_in_schema=False)
def favicon():
    icon = workspace_dist / "favicon.ico"
    if not icon.is_file():
        icon = workspace_dist.parent / "public" / "favicon.ico"
    return FileResponse(icon, media_type="image/x-icon")


@app.get("/workspace/", response_class=HTMLResponse, include_in_schema=False,
         dependencies=[Depends(require_local_development)])
def workspace():
    index = workspace_dist / "index.html"
    if not index.is_file():
        raise HTTPException(404, "Build the frontend before opening the workspace.")
    html = index.read_text(encoding="utf-8")
    return HTMLResponse(
        html.replace("__BAYYINAH_API_PREFIX__", escape(settings.api_v1_prefix, quote=True)),
        headers={"Cache-Control": "no-store"},
    )


if (workspace_dist / "assets").is_dir():
    app.mount("/workspace/assets", StaticFiles(directory=workspace_dist / "assets"), name="workspace_assets")
