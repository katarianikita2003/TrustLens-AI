"""Exercise the Gemini code path with a stubbed model (no network, deterministic)."""
from app.agents.schemas import ComplianceDecision, PolicyViolation
from app.graph.workflow import run_pipeline
from app.llm import gemini


def test_llm_path_with_guardrails(monkeypatch, client):
    def fake_generate(prompt, schema, image_bytes=None, retries=2):
        if schema is ComplianceDecision:
            return ComplianceDecision(
                violation=True, confidence=93, summary="Replica watch sold as Rolex.",
                seller_guidance="Remove the listing.",
                violated_policies=[PolicyViolation(code="TL-CFT-01", reason="replica", evidence="master copy"),
                                   PolicyViolation(code="FAKE-01", reason="invented", evidence="x")])
        return None

    monkeypatch.setattr(gemini, "generate_json", fake_generate)
    events = []
    report = run_pipeline({"title": "Rolex master copy", "description": "Rolex master copy watch, AAA quality",
                           "price": 2000}, None, [], lambda *a: events.append(a))
    assert report["engine"] == "gemini"
    assert [v["code"] for v in report["violated_policies"]] == ["TL-CFT-01"]
    assert report["guardrail_notes"]
    assert report["risk"]["decision"] == "auto_rejected"
    assert ("Compliance Agent", "completed") in [(a, s) for a, s, *_ in events]


def test_llm_failure_falls_back_to_rules(monkeypatch, client):
    monkeypatch.setattr(gemini, "generate_json", lambda *a, **k: None)
    report = run_pipeline({"title": "Vape pen", "description": "Disposable vape with nic salt"}, None, [], lambda *a: None)
    assert report["engine"] == "offline-rules" and report["violation"] is True
