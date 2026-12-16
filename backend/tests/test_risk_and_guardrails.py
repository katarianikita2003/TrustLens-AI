from app.agents.llm_agents import apply_guardrails, decide_offline
from app.agents.risk_agent import assess
from app.agents.schemas import ComplianceDecision, PolicyViolation

LISTING = {"title": "Rolex master copy", "description": "First copy watch, AAA quality", "price": 2000}


def test_guardrail_removes_hallucinated_policy_code():
    d = ComplianceDecision(violation=True, confidence=90, summary="x", violated_policies=[
        PolicyViolation(code="TL-CFT-01", reason="replica", evidence="First copy"),
        PolicyViolation(code="MADE-UP-99", reason="?", evidence="AAA quality"),
    ])
    d, notes = apply_guardrails(d, LISTING, {"TL-CFT-01"})
    assert [v.code for v in d.violated_policies] == ["TL-CFT-01"]
    assert any("MADE-UP-99" in n for n in notes)


def test_guardrail_penalises_paraphrased_evidence():
    d = ComplianceDecision(violation=True, confidence=90, summary="x", violated_policies=[
        PolicyViolation(code="TL-CFT-01", reason="replica", evidence="an imitation timepiece")])
    d, _ = apply_guardrails(d, LISTING, {"TL-CFT-01"})
    assert d.confidence == 80


def test_offline_clean_listing_auto_approves():
    c = decide_offline(LISTING | {"title": "Steel bottle", "description": "1 litre insulated bottle"}, [], {})
    r = assess(c.model_dump(), [], {}, [], "offline-rules")
    assert r["decision"] == "auto_approved" and r["risk_score"] < 30


def test_critical_violation_auto_rejects():
    signals = [{"code": "TL-WPN-01", "title": "Weapons", "severity": "Critical", "weight": 60, "matches": ["pistol"]}]
    c = decide_offline({"title": "Air pistol", "description": "pistol with ammo"}, signals, {})
    r = assess(c.model_dump(), signals, {}, [], "offline-rules")
    assert r["decision"] == "auto_rejected" and r["severity"] == "Critical"


def test_llm_rules_disagreement_goes_to_human():
    signals = [{"code": "TL-WPN-01", "title": "Weapons", "severity": "Critical", "weight": 60, "matches": ["gun"]}]
    llm = {"violation": False, "confidence": 95, "violated_policies": []}
    r = assess(llm, signals, {}, [], "gemini")
    assert r["disagreement"] and r["decision"] == "pending_review"


def test_low_confidence_goes_to_human():
    llm = {"violation": True, "confidence": 40, "violated_policies": [{"code": "TL-MIS-01"}]}
    assert assess(llm, [], {}, [], "gemini")["decision"] == "pending_review"
