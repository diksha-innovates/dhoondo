"""The HTTP layer. Kept thin on purpose: every route just validates input,
calls into app.service.Dhoondo, and shapes the response. The actual
import/search/AI logic lives in service.py and its collaborators.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Optional

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import get_settings
from app.importers import ImportErrorForUser
from app.service import Dhoondo, NotAllowed, NotFound, is_valid_workspace

logger = logging.getLogger("dhoondo.api")

settings = get_settings()
core = Dhoondo(settings)

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    added = core.seed_demo()
    logger.info("Seeded %d demo reels", added)
    yield


app = FastAPI(
    title="Dhoondo",
    version="1.1.0",
    description="Search the Instagram reels you saved or reposted, in plain words.",
    lifespan=lifespan,
)


@app.exception_handler(ImportErrorForUser)
async def handle_import_error(request, exc: ImportErrorForUser):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(NotAllowed)
async def handle_not_allowed(request, exc: NotAllowed):
    return JSONResponse(status_code=403, content={"detail": str(exc)})


@app.exception_handler(NotFound)
async def handle_not_found(request, exc: NotFound):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


def workspace(x_workspace: Optional[str] = Header(default=None)) -> str:
    """Resolve the caller's private library.

    Each browser gets its own library, identified by a random id it
    keeps in local storage - no account, no login. Swap this for a real
    auth dependency later without touching any route body.
    """
    if not x_workspace or not is_valid_workspace(x_workspace):
        raise HTTPException(status_code=400, detail="Missing or invalid X-Workspace header.")
    return x_workspace


class AddReelRequest(BaseModel):
    url: str
    caption: str = ""
    notes: str = ""
    creator: str = ""
    source: Literal["saved", "reposted"] = "saved"


class EditReelRequest(BaseModel):
    caption: Optional[str] = None
    notes: Optional[str] = None
    creator: Optional[str] = None
    collection: Optional[str] = None


@app.get("/api/health")
def health():
    return {"ok": True, "ai_enabled": core.ai.enabled}


@app.get("/api/stats")
def stats(ws: str = Depends(workspace)):
    return core.stats(ws)


@app.get("/api/search")
def search(
    q: str = "",
    topic: Optional[str] = None,
    source: Optional[Literal["saved", "reposted"]] = None,
    limit: int = 30,
    ws: str = Depends(workspace),
):
    if len(q) > 200:
        raise HTTPException(status_code=422, detail="Search text is too long.")
    if topic and len(topic) > 60:
        raise HTTPException(status_code=422, detail="Topic name is too long.")
    if not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100.")
    results = core.search(ws, query=q, topic=topic, limit=limit, source=source)
    return {"query": q, "topic": topic, "source": source, "count": len(results), "results": results}


@app.get("/api/reels")
def list_reels(offset: int = 0, limit: int = 50, ws: str = Depends(workspace)):
    if offset < 0:
        raise HTTPException(status_code=422, detail="offset must be 0 or more.")
    if not 1 <= limit <= 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100.")
    return {"results": core.recent(ws, offset=offset, limit=limit)}


@app.post("/api/reels", status_code=201)
def add_reel(body: AddReelRequest, background_tasks: BackgroundTasks, ws: str = Depends(workspace)):
    reel = core.add_reel(
        ws, body.url, caption=body.caption, notes=body.notes, creator=body.creator, source=body.source
    )
    background_tasks.add_task(core.enrich_with_ai, ws)
    return reel.to_public()


@app.patch("/api/reels/{reel_id}")
def edit_reel(
    reel_id: int, body: EditReelRequest, background_tasks: BackgroundTasks, ws: str = Depends(workspace)
):
    reel = core.edit_reel(
        ws,
        reel_id,
        caption=body.caption,
        notes=body.notes,
        creator=body.creator,
        collection=body.collection,
    )
    background_tasks.add_task(core.enrich_with_ai, ws)
    return reel.to_public()


@app.delete("/api/reels/{reel_id}", status_code=204)
def delete_reel(reel_id: int, ws: str = Depends(workspace)):
    if not core.delete_reel(ws, reel_id):
        raise HTTPException(status_code=404, detail="Reel not found.")
    return None


@app.post("/api/import")
async def import_reels(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    source: Optional[Literal["saved", "reposted"]] = Form(default=None),
    ws: str = Depends(workspace),
):
    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=(
                f"File is over {settings.max_upload_mb} MB. "
                "Upload just saved_posts.json instead of the whole export."
            ),
        )
    result = core.import_file(ws, file.filename or "", data, source=source)
    background_tasks.add_task(core.enrich_with_ai, ws)
    return result


@app.delete("/api/workspace")
def delete_workspace(ws: str = Depends(workspace)):
    return {"deleted": core.wipe(ws)}


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(str(STATIC_DIR / "index.html"))
