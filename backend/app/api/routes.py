"""REST API. All routes live under /api; the React build is served from / by main.py."""
import csv
import io
from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
)
from sqlalchemy import func, or_, text
from sqlalchemy.orm import Session, selectinload

from app.api.schemas import (
    BatchOut,
    InvestigationDetail,
    InvestigationSummary,
    LoginIn,
    Page,
    ReviewIn,
    TokenOut,
)
from app.core.config import settings
from app.core.ratelimit import rate_limit
from app.core.security import create_access_token, current_user, verify_password
from app.db.models import (
    Batch,
    Investigation,
    PolicyChunk,
    PolicyDocument,
    Review,
    User,
)
from app.db.session import get_db
from app.rag.retriever import PolicyRetriever, chunk_text
from app.services.bootstrap import backfill_embeddings
from app.services.images import normalise_image
from app.services.investigations import (
    create_investigation,
    execute_batch,
    execute_investigation,
)

router = APIRouter(prefix="/api")

DECISIONS = ["auto_approved", "auto_rejected", "pending_review", "approved", "rejected"]


def _summary(inv: Investigation) -> InvestigationSummary:
    s = InvestigationSummary.model_validate(inv)
    s.has_image = inv.image_hash is not None
    return s


# ─────────────────────────────── health & meta ───────────────────────────────
@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "llm": settings.GEMINI_MODEL if settings.llm_enabled else "offline-rules",
            "embeddings": settings.llm_enabled and settings.USE_EMBEDDINGS,
            "database": settings.sqlalchemy_url.split(":")[0]}


@router.get("/config")
def public_config():
    return {"llm_enabled": settings.llm_enabled, "model": settings.GEMINI_MODEL if settings.llm_enabled else None,
            "thresholds": {"auto_approve_below": settings.AUTO_APPROVE_BELOW,
                           "auto_reject_at_or_above": settings.AUTO_REJECT_AT_OR_ABOVE,
                           "min_confidence": settings.MIN_CONFIDENCE_FOR_AUTOMATION},
            "max_image_mb": settings.MAX_IMAGE_MB, "max_batch_rows": settings.MAX_BATCH_ROWS}


# ─────────────────────────────────── auth ────────────────────────────────────
@router.post("/auth/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(func.lower(User.email) == body.email.lower().strip()).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Incorrect email or password.")
    return TokenOut(access_token=create_access_token(user),
                    user={"id": user.id, "name": user.name, "email": user.email, "role": user.role})


@router.get("/auth/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role}


# ────────────────────────────── investigations ───────────────────────────────
@router.post("/investigations", response_model=InvestigationSummary, status_code=202,
             dependencies=[Depends(rate_limit)])
async def submit_investigation(
    background: BackgroundTasks,
    title: str = Form(..., min_length=3, max_length=300),
    description: str = Form(..., min_length=10, max_length=5000),
    category: str | None = Form(None, max_length=120),
    price: float | None = Form(None, ge=0, le=10_000_000),
    image: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    """Accepts a listing and returns immediately (202); the agent pipeline runs in the background.
    Clients poll GET /api/investigations/{id} to watch the live timeline."""
    image_bytes = None
    if image is not None and image.filename:
        image_bytes = normalise_image(await image.read())
    inv = create_investigation(db, title=title, description=description, category=category, price=price,
                               image_bytes=image_bytes)
    background.add_task(execute_investigation, inv.id)
    return _summary(inv)


@router.get("/investigations", response_model=Page)
def list_investigations(
    q: str | None = None,
    decision: str | None = Query(None, description="comma-separated decisions"),
    severity: str | None = None,
    violation: bool | None = None,
    batch_id: int | None = None,
    sort: str = Query("newest", pattern="^(newest|oldest|risk)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    qry = db.query(Investigation)
    if q:
        like = f"%{q.lower()}%"
        qry = qry.filter(or_(func.lower(Investigation.title).like(like), func.lower(Investigation.primary_policy).like(like)))
    if decision:
        qry = qry.filter(Investigation.decision.in_([d for d in decision.split(",") if d in DECISIONS]))
    if severity:
        qry = qry.filter(Investigation.severity == severity)
    if violation is not None:
        qry = qry.filter(Investigation.violation.is_(violation))
    if batch_id is not None:
        qry = qry.filter(Investigation.batch_id == batch_id)
    order = {"newest": Investigation.id.desc(), "oldest": Investigation.id.asc(),
             "risk": Investigation.risk_score.desc().nulls_last()}[sort]
    total = qry.count()
    rows = qry.order_by(order).offset((page - 1) * page_size).limit(page_size).all()
    return Page(items=[_summary(r) for r in rows], total=total, page=page, page_size=page_size)


@router.get("/investigations/{inv_id}", response_model=InvestigationDetail)
def get_investigation(inv_id: int, db: Session = Depends(get_db)):
    inv = (db.query(Investigation).options(selectinload(Investigation.events), selectinload(Investigation.reviews))
           .filter(Investigation.id == inv_id).first())
    if inv is None:
        raise HTTPException(404, "Investigation not found.")
    d = InvestigationDetail.model_validate(inv)
    d.has_image = inv.image_hash is not None
    return d


@router.get("/investigations/{inv_id}/image")
def get_image(inv_id: int, db: Session = Depends(get_db)):
    data = db.query(Investigation.image_bytes).filter(Investigation.id == inv_id).scalar()
    if not data:
        raise HTTPException(404, "No image for this investigation.")
    return Response(content=data, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


@router.post("/investigations/{inv_id}/review", response_model=InvestigationDetail)
def review(inv_id: int, body: ReviewIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    inv = db.get(Investigation, inv_id)
    if inv is None:
        raise HTTPException(404, "Investigation not found.")
    if inv.status not in ("completed", "failed"):
        raise HTTPException(409, "The AI pipeline is still running on this listing.")
    ai_says_violation = bool(inv.violation)
    db.add(Review(investigation_id=inv.id, reviewer_id=user.id, reviewer_name=user.name,
                  previous_decision=inv.decision, decision=body.decision, note=body.note.strip(),
                  agrees_with_ai=(body.decision == "rejected") == ai_says_violation))
    inv.decision = body.decision
    db.commit()
    return get_investigation(inv_id, db)


@router.post("/investigations/{inv_id}/rerun", response_model=InvestigationSummary, status_code=202)
def rerun(inv_id: int, background: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(current_user)):
    inv = db.get(Investigation, inv_id)
    if inv is None:
        raise HTTPException(404, "Investigation not found.")
    inv.events.clear()
    inv.status, inv.error, inv.report = "queued", None, None
    db.commit()
    background.add_task(execute_investigation, inv.id)
    return _summary(inv)


@router.delete("/investigations/{inv_id}", status_code=204)
def delete_investigation(inv_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    inv = db.get(Investigation, inv_id)
    if inv is None:
        raise HTTPException(404, "Investigation not found.")
    db.delete(inv)
    db.commit()


# ──────────────────────────────── batches ────────────────────────────────────
@router.post("/batches", status_code=202, dependencies=[Depends(rate_limit)])
async def upload_batch(background: BackgroundTasks, file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Screen a seller catalogue: CSV with columns title, description[, category, price]."""
    if not ((file.filename or "").lower().endswith(".csv") or (file.content_type or "") in ("text/csv", "application/vnd.ms-excel")):
        raise HTTPException(400, "Upload a .csv file.")
    raw = (await file.read()).decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(raw))
    headers = {h.strip().lower() for h in (reader.fieldnames or [])}
    if not {"title", "description"} <= headers:
        raise HTTPException(400, "CSV needs at least 'title' and 'description' columns.")
    rows = []
    for row in reader:
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        if len(row.get("title", "")) >= 3 and len(row.get("description", "")) >= 10:
            rows.append(row)
    if not rows:
        raise HTTPException(400, "No valid rows (title ≥ 3 chars, description ≥ 10 chars).")
    if len(rows) > settings.MAX_BATCH_ROWS:
        raise HTTPException(400, f"Max {settings.MAX_BATCH_ROWS} rows per batch.")

    batch = Batch(filename=file.filename, total=len(rows))
    db.add(batch)
    db.commit()
    ids = []
    for r in rows:
        try:
            price = float(r.get("price") or 0) or None
        except ValueError:
            price = None
        inv = create_investigation(db, title=r["title"][:300], description=r["description"][:5000],
                                   category=r.get("category") or None, price=price, image_bytes=None,
                                   batch_id=batch.id)
        ids.append(inv.id)
    background.add_task(execute_batch, ids)
    return {"id": batch.id, "total": len(rows)}


@router.get("/batches", response_model=list[BatchOut])
def list_batches(db: Session = Depends(get_db)):
    return [_batch_out(db, b) for b in db.query(Batch).order_by(Batch.id.desc()).limit(20).all()]


@router.get("/batches/{batch_id}", response_model=BatchOut)
def get_batch(batch_id: int, db: Session = Depends(get_db)):
    b = db.get(Batch, batch_id)
    if b is None:
        raise HTTPException(404, "Batch not found.")
    return _batch_out(db, b)


def _batch_out(db: Session, b: Batch) -> BatchOut:
    rows = db.query(Investigation.status, Investigation.decision).filter(Investigation.batch_id == b.id).all()
    done = sum(1 for s, _ in rows if s in ("completed", "failed"))
    counts = Counter(d for s, d in rows if d)
    return BatchOut(id=b.id, filename=b.filename, total=b.total, status=b.status, completed=done,
                    counts=dict(counts), created_at=b.created_at)


# ──────────────────────────────── policies ───────────────────────────────────
@router.get("/policies")
def list_policies(db: Session = Depends(get_db)):
    docs = db.query(PolicyDocument).options(selectinload(PolicyDocument.chunks)).order_by(PolicyDocument.id).all()
    return [{"id": d.id, "name": d.name, "source": d.source, "created_at": d.created_at.replace(tzinfo=d.created_at.tzinfo or timezone.utc).isoformat(),
             "chunks": [{"code": c.policy_code, "title": c.title, "category": c.category, "severity": c.severity,
                         "text": c.text, "embedded": c.embedding is not None} for c in d.chunks]} for d in docs]


@router.get("/policies/search")
def search_policies(q: str = Query(..., min_length=2), db: Session = Depends(get_db)):
    return [h.__dict__ for h in PolicyRetriever.search(db, q, k=5)]


@router.post("/policies/upload", status_code=201)
async def upload_policy(file: UploadFile = File(...), category: str = Form("Uploaded Policy"),
                        severity: str = Form("Medium"), db: Session = Depends(get_db),
                        user: User = Depends(current_user)):
    name = (file.filename or "policy").rsplit("/", 1)[-1].rsplit("\\", 1)[-1][:200]
    raw = await file.read()
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(413, "Policy file larger than 10 MB.")
    if name.lower().endswith(".pdf"):
        import fitz  # PyMuPDF

        try:
            with fitz.open(stream=raw, filetype="pdf") as pdf:
                text = "\n\n".join(page.get_text() for page in pdf)
        except Exception:
            raise HTTPException(400, "Could not read that PDF.")
    elif name.lower().endswith((".txt", ".md")):
        text = raw.decode("utf-8", errors="replace")
    else:
        raise HTTPException(400, "Upload a PDF, TXT or MD file.")
    chunks = chunk_text(text)
    if not chunks:
        raise HTTPException(400, "No extractable text found (scanned PDFs need OCR first).")
    if severity not in ("Low", "Medium", "High", "Critical"):
        severity = "Medium"

    doc = PolicyDocument(name=name, source="upload")
    db.add(doc)
    db.flush()
    prefix = f"UP-{doc.id:03d}"
    for i, c in enumerate(chunks, start=1):
        first_line = c.strip().split("\n", 1)[0][:120]
        db.add(PolicyChunk(document_id=doc.id, policy_code=f"{prefix}-{i:02d}", title=f"{name}: {first_line}",
                           category=category[:80], severity=severity, text=c))
    db.commit()
    backfill_embeddings(db)
    PolicyRetriever.invalidate()
    return {"id": doc.id, "name": name, "chunks": len(chunks)}


@router.delete("/policies/{doc_id}", status_code=204)
def delete_policy(doc_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    doc = db.get(PolicyDocument, doc_id)
    if doc is None:
        raise HTTPException(404, "Policy document not found.")
    if doc.source == "builtin":
        raise HTTPException(400, "Built-in policies cannot be deleted.")
    db.delete(doc)
    db.commit()
    PolicyRetriever.invalidate()


# ────────────────────────────────── stats ────────────────────────────────────
@router.get("/stats")
def stats(days: int = Query(14, ge=1, le=90), db: Session = Depends(get_db)):
    done = db.query(Investigation).filter(Investigation.status == "completed")
    total = db.query(func.count(Investigation.id)).scalar() or 0
    decisions = dict(db.query(Investigation.decision, func.count()).group_by(Investigation.decision).all())
    severities = dict(done.with_entities(Investigation.severity, func.count()).group_by(Investigation.severity).all())
    policies = (done.with_entities(Investigation.primary_policy, func.count())
                .filter(Investigation.primary_policy.isnot(None)).group_by(Investigation.primary_policy)
                .order_by(func.count().desc()).limit(6).all())
    avg_ms = done.with_entities(func.avg(Investigation.duration_ms)).scalar()
    automated = decisions.get("auto_approved", 0) + decisions.get("auto_rejected", 0)
    reviews = db.query(Review.agrees_with_ai).all()

    since = datetime.now(timezone.utc) - timedelta(days=days - 1)
    rows = db.query(Investigation.created_at, Investigation.violation).filter(Investigation.created_at >= since.replace(hour=0, minute=0, second=0, microsecond=0)).all()
    trend = {(since + timedelta(days=i)).date().isoformat(): {"total": 0, "violations": 0} for i in range(days)}
    for created, violation in rows:
        key = created.date().isoformat()
        if key in trend:
            trend[key]["total"] += 1
            trend[key]["violations"] += 1 if violation else 0

    finished = sum(v for k, v in decisions.items() if k)
    return {
        "total": total,
        "decisions": {k: decisions.get(k, 0) for k in DECISIONS},
        "pending_review": decisions.get("pending_review", 0),
        "violations": done.filter(Investigation.violation.is_(True)).count(),
        "automation_rate": round(100 * automated / finished, 1) if finished else 0,
        "ai_agreement_rate": round(100 * sum(1 for (a,) in reviews if a) / len(reviews), 1) if reviews else None,
        "reviews": len(reviews),
        "avg_duration_ms": int(avg_ms) if avg_ms else None,
        "severity": {k: severities.get(k, 0) for k in ("Low", "Medium", "High", "Critical")},
        "top_policies": [{"policy": p, "count": c} for p, c in policies],
        "trend": [{"date": d, **v} for d, v in trend.items()],
    }
