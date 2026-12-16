import logging
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.core.config import settings
from app.db.models import Investigation
from app.db.session import SessionLocal
from app.policies.samples import SAMPLES
from app.services.bootstrap import bootstrap
from app.services.investigations import create_investigation, execute_batch

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("trustlens")


def _seed_demo_listings() -> None:
    """A brand-new deployment gets a few investigations so the dashboard is not empty."""
    db = SessionLocal()
    try:
        if db.query(Investigation).count():
            return
        ids = [create_investigation(db, image_bytes=None, **s).id for s in SAMPLES]
    finally:
        db.close()
    threading.Thread(target=execute_batch, args=(ids,), daemon=True).start()


@asynccontextmanager
async def lifespan(app: FastAPI):
    bootstrap()
    if settings.ENV != "test":
        _seed_demo_listings()
        # Warm the agent graph off the request path so the port binds fast (Render health checks).
        threading.Thread(target=lambda: __import__("app.graph.workflow"), daemon=True).start()
    log.info("TrustLens ready | engine=%s", settings.GEMINI_MODEL if settings.llm_enabled else "offline-rules")
    yield


app = FastAPI(
    title="TrustLens AI",
    description="Multi-agent product-listing compliance & risk investigation platform",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    rid = request.headers.get("x-request-id", uuid.uuid4().hex[:12])
    t0 = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("Unhandled error rid=%s %s %s", rid, request.method, request.url.path)
        response = JSONResponse({"detail": "Internal server error", "request_id": rid}, status_code=500)
    response.headers["x-request-id"] = rid
    if request.url.path.startswith("/api"):
        log.info("%s %s %s %.0fms rid=%s", request.method, request.url.path, response.status_code,
                 (time.perf_counter() - t0) * 1000, rid)
    return response


app.include_router(router)


@app.get("/api/samples")
def samples():
    return SAMPLES


# ── Serve the React single-page app (one container = API + UI) ──
dist = (Path(__file__).resolve().parent.parent / settings.FRONTEND_DIST).resolve()
if dist.exists():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and dist in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(dist / "index.html")
