"""Hybrid policy retriever: BM25 keyword search + (optional) dense embeddings, fused with RRF.

Why hybrid?  Policy language is full of exact terms ("FSSAI", "18650", "first copy") that
keyword search nails, while sellers paraphrase ("cures sugar") which dense vectors catch.
Reciprocal Rank Fusion merges both rankings without having to calibrate their scores.

The index is built from the policy_chunks table and cached in memory; uploading a new
policy document invalidates the cache.
"""
import math
import re
import threading
from collections import Counter
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.db.models import PolicyChunk
from app.llm import gemini
from app.policies.catalog import POLICY_BY_CODE

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = set("a an and are as at be by for from has in is it its may must not of on or such that the their "
            "this to with without any can cannot all only other into than they be been".split())


def _stem(t: str) -> str:
    """Tiny suffix stripper (vapes→vape, batteries→battery, cured→cure); enough for policy text."""
    if len(t) > 4:
        for suf, rep in (("ies", "y"), ("ing", ""), ("es", "e"), ("ed", "e"), ("s", "")):
            if t.endswith(suf) and not t.endswith("ss"):
                return t[: -len(suf)] + rep
    return t


def tokenize(text: str) -> list[str]:
    return [_stem(t) for t in _TOKEN.findall(text.lower()) if t not in _STOP and len(t) > 1]


def _keywords(code: str) -> str:
    """Built-in policies also index the vocabulary of their rule patterns (e.g. 'juul', 'nic salt')."""
    p = POLICY_BY_CODE.get(code)
    return " ".join(re.findall(r"[a-z]{3,}", " ".join(p["patterns"]))) if p else ""


@dataclass
class Hit:
    chunk_id: int
    code: str
    title: str
    category: str
    severity: str
    text: str
    score: float
    keyword_rank: int | None
    semantic_rank: int | None


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.docs, self.k1, self.b = docs, k1, b
        self.n = len(docs)
        self.avgdl = sum(map(len, docs)) / max(self.n, 1)
        self.tf = [Counter(d) for d in docs]
        df: Counter = Counter()
        for d in docs:
            df.update(set(d))
        self.idf = {t: math.log(1 + (self.n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: list[str]) -> list[float]:
        out = []
        for tf, doc in zip(self.tf, self.docs):
            s, dl = 0.0, len(doc)
            for q in query:
                if q in tf:
                    f = tf[q]
                    s += self.idf[q] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            out.append(s)
        return out


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


class PolicyRetriever:
    _lock = threading.Lock()
    _chunks: list[PolicyChunk] | None = None
    _bm25: BM25 | None = None

    @classmethod
    def invalidate(cls) -> None:
        with cls._lock:
            cls._chunks, cls._bm25 = None, None

    @classmethod
    def _ensure(cls, db: Session) -> None:
        with cls._lock:
            if cls._chunks is None:
                chunks = db.query(PolicyChunk).all()
                db.expunge_all()
                cls._chunks = chunks
                cls._bm25 = BM25([tokenize(f"{c.title} {c.title} {c.category} {c.text} {_keywords(c.policy_code)}") for c in chunks])

    @classmethod
    def search(cls, db: Session, query: str, k: int = 5) -> list[Hit]:
        cls._ensure(db)
        chunks, bm25 = cls._chunks or [], cls._bm25
        if not chunks:
            return []

        kw_scores = bm25.scores(tokenize(query))
        kw_order = [i for i in sorted(range(len(chunks)), key=lambda i: -kw_scores[i]) if kw_scores[i] > 0]
        kw_rank = {i: r for r, i in enumerate(kw_order)}

        sem_rank: dict[int, int] = {}
        embedded = [i for i, c in enumerate(chunks) if c.embedding]
        if embedded:
            q = gemini.embed([query], task="RETRIEVAL_QUERY")
            if q:
                sims = sorted(embedded, key=lambda i: -_cosine(q[0], chunks[i].embedding))
                sem_rank = {i: r for r, i in enumerate(sims[:20])}

        # Reciprocal Rank Fusion (k=60 is the standard constant from Cormack et al.)
        fused: dict[int, float] = {}
        for ranks in (kw_rank, sem_rank):
            for i, r in ranks.items():
                fused[i] = fused.get(i, 0.0) + 1.0 / (60 + r + 1)

        best = sorted(fused, key=lambda i: -fused[i])
        top_possible = (2 if sem_rank else 1) / 61
        hits, seen = [], set()
        for i in best:
            c = chunks[i]
            if c.policy_code in seen:  # one hit per policy keeps the LLM context diverse
                continue
            seen.add(c.policy_code)
            hits.append(Hit(c.id, c.policy_code, c.title, c.category, c.severity, c.text,
                            round(fused[i] / top_possible, 3), kw_rank.get(i), sem_rank.get(i)))
            if len(hits) == k:
                break
        return hits


def chunk_text(text: str, size: int = 900, overlap: int = 150) -> list[str]:
    """Paragraph-aware chunker: packs paragraphs up to `size` chars, splitting long ones with overlap."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, buf = [], ""
    for p in paras:
        if len(buf) + len(p) + 2 <= size:
            buf = f"{buf}\n\n{p}" if buf else p
            continue
        if buf:
            chunks.append(buf)
        while len(p) > size:
            cut = p.rfind(". ", 0, size)
            cut = cut + 1 if cut > size // 2 else size
            chunks.append(p[:cut].strip())
            p = p[max(cut - overlap, 0):].strip()
        buf = p
    if buf:
        chunks.append(buf)
    return chunks
