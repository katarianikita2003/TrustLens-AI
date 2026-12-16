"""Idempotent start-up tasks: create tables, seed the policy knowledge base and the reviewer account."""
import logging

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.models import PolicyChunk, PolicyDocument, User
from app.db.session import Base, SessionLocal, engine
from app.llm import gemini
from app.policies.catalog import POLICIES

log = logging.getLogger("trustlens.bootstrap")


def seed_policies(db: Session) -> None:
    if db.query(PolicyDocument).filter_by(source="builtin").first():
        return
    doc = PolicyDocument(name="TrustLens Marketplace Policy Handbook", source="builtin")
    db.add(doc)
    db.flush()
    for p in POLICIES:
        db.add(PolicyChunk(document_id=doc.id, policy_code=p["code"], title=p["title"],
                           category=p["category"], severity=p["severity"], text=p["text"]))
    db.commit()
    log.info("Seeded %d built-in policies", len(POLICIES))


def backfill_embeddings(db: Session) -> None:
    missing = db.query(PolicyChunk).filter(PolicyChunk.embedding.is_(None)).all()
    if not missing or not settings.llm_enabled:
        return
    vectors = gemini.embed([f"{c.title}. {c.text}" for c in missing])
    if vectors:
        for c, v in zip(missing, vectors):
            c.embedding = v
        db.commit()
        log.info("Embedded %d policy chunks", len(missing))


def seed_admin(db: Session) -> None:
    if not db.query(User).filter_by(email=settings.ADMIN_EMAIL).first():
        db.add(User(email=settings.ADMIN_EMAIL, name="Demo Reviewer",
                    password_hash=hash_password(settings.ADMIN_PASSWORD), role="admin"))
        db.commit()


def bootstrap() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_policies(db)
        seed_admin(db)
        backfill_embeddings(db)
    finally:
        db.close()
