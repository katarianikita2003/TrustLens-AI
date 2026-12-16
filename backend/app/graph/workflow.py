"""LangGraph orchestration.

            ┌──► rules ─────┐
   START ───┼──► retrieve ──┼──► compliance ──► risk ──► report ──► END
            └──► vision ────┘
The three evidence-gathering agents are independent, so they fan out in parallel and the
compliance agent joins on all of them. Each node reports progress through an `emit`
callback (passed via RunnableConfig) so the UI can render a live timeline.
"""
import time
from typing import Any, Callable, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from app.agents import llm_agents
from app.agents.risk_agent import assess
from app.agents.rules_agent import run_rules
from app.db.session import SessionLocal
from app.policies.catalog import POLICY_BY_CODE
from app.rag.retriever import PolicyRetriever

Emit = Callable[[str, str, str | None, int | None], None]


class State(TypedDict, total=False):
    listing: dict
    image_bytes: bytes | None
    duplicates: list[dict]
    signals: list[dict]
    policies: list[dict]
    vision: dict
    compliance: dict
    engine: str
    guardrail_notes: list[str]
    risk: dict
    report: dict


def _emit(config: RunnableConfig) -> Emit:
    return config.get("configurable", {}).get("emit") or (lambda *a, **k: None)


def _timed(agent: str, fn):
    """Decorator: emits running/completed/failed events with timing around a node."""
    def node(state: State, config: RunnableConfig) -> dict:
        emit = _emit(config)
        emit(agent, "running", None, None)
        t0 = time.perf_counter()
        try:
            update, detail, status = fn(state)
        except Exception as exc:
            emit(agent, "failed", str(exc)[:300], int((time.perf_counter() - t0) * 1000))
            raise
        emit(agent, status, detail, int((time.perf_counter() - t0) * 1000))
        return update
    return node


def rules_node(state: State):
    listing = state["listing"]
    signals = run_rules(listing["title"], listing["description"], listing.get("price"))
    detail = (f"{len(signals)} red flag(s): " + ", ".join(s["code"] for s in signals)) if signals else "No red flags"
    return {"signals": signals}, detail, "completed"


def retrieve_node(state: State):
    listing = state["listing"]
    query = f"{listing['title']}\n{listing.get('category') or ''}\n{listing['description']}"
    db = SessionLocal()
    try:
        hits = PolicyRetriever.search(db, query, k=5)
    finally:
        db.close()
    policies = [{"code": h.code, "title": h.title, "category": h.category, "severity": h.severity,
                 "text": h.text, "relevance": h.score, "keyword_rank": h.keyword_rank,
                 "semantic_rank": h.semantic_rank} for h in hits]
    mode = "hybrid BM25 + embeddings" if any(h.semantic_rank is not None for h in hits) else "BM25"
    return {"policies": policies}, f"{len(policies)} policies retrieved ({mode})", "completed"


def vision_node(state: State):
    vision, status = llm_agents.analyse_image(state["listing"]["title"], state.get("image_bytes"))
    dups = state.get("duplicates") or []
    if dups:
        vision["duplicate_of"] = dups
    detail = vision.get("reason") if status == "skipped" else f"{vision.get('risk')} risk: {vision.get('description', '')}"
    if dups:
        detail = f"{detail} | image matches {len(dups)} earlier listing(s)"
    return {"vision": vision}, detail, status


def compliance_node(state: State):
    listing, signals, vision = state["listing"], state.get("signals", []), state.get("vision", {})
    policies = list(state.get("policies", []))

    # Rule-matched policies are always in context, even if the retriever ranked them low.
    codes = {p["code"] for p in policies}
    for s in signals:
        if s["code"] not in codes and s["code"] in POLICY_BY_CODE:
            p = POLICY_BY_CODE[s["code"]]
            policies.append({"code": p["code"], "title": p["title"], "category": p["category"],
                             "severity": p["severity"], "text": p["text"], "relevance": None,
                             "keyword_rank": None, "semantic_rank": None, "added_by": "rules"})
            codes.add(s["code"])

    notes: list[str] = []
    decision = llm_agents.decide_with_llm(listing, signals, vision, policies)
    if decision is not None:
        decision, notes = llm_agents.apply_guardrails(decision, listing, codes)
        engine = "gemini"
    else:
        decision = llm_agents.decide_offline(listing, signals, vision)
        engine = "offline-rules"
    result = decision.model_dump()
    verdict = "Violation" if result["violation"] else "No violation"
    return ({"compliance": result, "engine": engine, "guardrail_notes": notes, "policies": policies},
            f"{verdict} ({result['confidence']}% confidence, engine: {engine})", "completed")


def risk_node(state: State):
    risk = assess(state["compliance"], state.get("signals", []), state.get("vision", {}),
                  state.get("duplicates") or [], state["engine"])
    return {"risk": risk}, f"Score {risk['risk_score']} → {risk['decision'].replace('_', ' ')}", "completed"


def report_node(state: State):
    c, r = state["compliance"], state["risk"]
    cited = []
    for v in c["violated_policies"]:
        p = POLICY_BY_CODE.get(v["code"])
        cited.append({**v, "title": p["title"] if p else v["code"], "severity": p["severity"] if p else None})
    report = {
        "summary": c["summary"],
        "violation": c["violation"],
        "violated_policies": cited,
        "seller_guidance": c.get("seller_guidance", ""),
        "risk": r,
        "signals": state.get("signals", []),
        "retrieved_policies": state.get("policies", []),
        "vision": state.get("vision", {}),
        "engine": state["engine"],
        "guardrail_notes": state.get("guardrail_notes", []),
    }
    return {"report": report}, "Report compiled", "completed"


def build_graph():
    g = StateGraph(State)
    g.add_node("rules", _timed("Rules Agent", rules_node))
    g.add_node("retrieve", _timed("Policy Retrieval Agent", retrieve_node))
    g.add_node("vision", _timed("Vision Agent", vision_node))
    g.add_node("compliance", _timed("Compliance Agent", compliance_node))
    g.add_node("risk", _timed("Risk & Routing Agent", risk_node))
    g.add_node("report", _timed("Report Agent", report_node))

    for n in ("rules", "retrieve", "vision"):
        g.add_edge(START, n)
    g.add_edge(["rules", "retrieve", "vision"], "compliance")
    g.add_edge("compliance", "risk")
    g.add_edge("risk", "report")
    g.add_edge("report", END)
    return g.compile()


workflow = build_graph()


def run_pipeline(listing: dict, image_bytes: bytes | None, duplicates: list[dict], emit: Emit) -> dict[str, Any]:
    final = workflow.invoke(
        {"listing": listing, "image_bytes": image_bytes, "duplicates": duplicates},
        config={"configurable": {"emit": emit}},
    )
    return final["report"]
