"""Investigation lifecycle: create -> run pipeline in background -> persist events & outcome."""
import logging
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.db.models import Batch, Investigation, InvestigationEvent
from app.db.session import SessionLocal
from app.services.images import dhash, hamming

log = logging.getLogger("trustlens.pipeline")


def find_duplicates(db: Session, image_hash: str, exclude_id: int | None = None, max_distance: int = 6) -> list[dict]:
    """Same (or near-same) photo used on other listings: a common fraud / counterfeit-ring signal."""
    since = datetime.now(timezone.utc) - timedelta(days=180)
    rows = (db.query(Investigation.id, Investigation.title, Investigation.image_hash)
            .filter(Investigation.image_hash.isnot(None), Investigation.created_at >= since)
            .order_by(Investigation.id.desc()).limit(5000).all())
    out = []
    for rid, title, h in rows:
        if rid != exclude_id and hamming(h, image_hash) <= max_distance:
            out.append({"id": rid, "title": title, "distance": hamming(h, image_hash)})
    return out[:5]


def create_investigation(db: Session, *, title: str, description: str, category: str | None,
                         price: float | None, image_bytes: bytes | None, batch_id: int | None = None) -> Investigation:
    inv = Investigation(title=title.strip(), description=description.strip(), category=category or None,
                        price=price, image_bytes=image_bytes, batch_id=batch_id, status="queued",
                        image_hash=dhash(image_bytes) if image_bytes else None)
    db.add(inv)
    db.commit()
    db.refresh(inv)
    return inv


def execute_investigation(investigation_id: int) -> None:
    """Runs in a worker thread (FastAPI BackgroundTasks). Uses its own DB session."""
    db = SessionLocal()
    t0 = time.perf_counter()
    inv = None
    try:
        inv = db.get(Investigation, investigation_id)
        if inv is None:
            return
        inv.status = "running"
        db.commit()
        image_bytes = inv.image_bytes
        duplicates = find_duplicates(db, inv.image_hash, exclude_id=inv.id) if inv.image_hash else []

        def emit(agent: str, status: str, detail: str | None, duration_ms: int | None) -> None:
            # Separate short-lived session: emit is called from LangGraph worker threads.
            s = SessionLocal()
            try:
                s.add(InvestigationEvent(investigation_id=investigation_id, agent=agent, status=status,
                                         detail=detail, duration_ms=duration_ms))
                s.commit()
            finally:
                s.close()

        from app.graph.workflow import (
            run_pipeline,  # lazy: LangGraph import is slow on small instances
        )

        listing = {"title": inv.title, "description": inv.description, "category": inv.category, "price": inv.price}
        report = run_pipeline(listing, image_bytes, duplicates, emit)

        risk = report["risk"]
        inv.report = report
        inv.violation = report["violation"]
        inv.risk_score = risk["risk_score"]
        inv.severity = risk["severity"]
        inv.confidence = risk["confidence"]
        inv.decision = risk["decision"]
        inv.engine = report["engine"]
        inv.primary_policy = report["violated_policies"][0]["title"] if report["violated_policies"] else None
        inv.status = "completed"
    except Exception as exc:
        log.exception("Investigation %s failed", investigation_id)
        db.rollback()
        inv = db.get(Investigation, investigation_id)
        if inv is not None:
            inv.status, inv.decision, inv.error = "failed", "pending_review", str(exc)[:1000]
    finally:
        if inv is not None:
            inv.duration_ms = int((time.perf_counter() - t0) * 1000)
            inv.completed_at = datetime.now(timezone.utc)
            db.commit()
            if inv.batch_id:
                _refresh_batch(db, inv.batch_id)
        db.close()


def execute_batch(ids: list[int]) -> None:
    for i in ids:
        execute_investigation(i)


def _refresh_batch(db: Session, batch_id: int) -> None:
    batch = db.get(Batch, batch_id)
    pending = (db.query(Investigation).filter(Investigation.batch_id == batch_id,
                                              Investigation.status.in_(["queued", "running"])).count())
    if batch and pending == 0:
        batch.status = "completed"
        db.commit()
