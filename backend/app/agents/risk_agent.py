"""Risk Agent: turns evidence into a calibrated 0-100 score and a routing decision.

Routing is the business heart of the system: automate the clear cases, send the grey zone to
humans. Low confidence or disagreement between the LLM and the rules engine always goes to review.
"""
from app.core.config import settings
from app.policies.catalog import POLICY_BY_CODE

SEVERITY_POINTS = {"Low": 30, "Medium": 50, "High": 70, "Critical": 88}


def severity_for(score: int) -> str:
    if score >= 80:
        return "Critical"
    if score >= 60:
        return "High"
    if score >= 30:
        return "Medium"
    return "Low"


def assess(compliance: dict, signals: list[dict], vision: dict, duplicates: list[dict], engine: str) -> dict:
    factors: list[dict] = []
    rule_total = min(sum(s["weight"] for s in signals), 100)

    if compliance["violation"]:
        sev = [POLICY_BY_CODE.get(v["code"], {}).get("severity", "Medium") for v in compliance["violated_policies"]]
        base_sev = max(sev, key=lambda s: SEVERITY_POINTS[s]) if sev else "Medium"
        score = SEVERITY_POINTS[base_sev]
        factors.append({"factor": f"Violation of a {base_sev.lower()}-severity policy", "points": score})
        if len(sev) > 1:
            extra = min(4 * (len(sev) - 1), 10)
            score += extra
            factors.append({"factor": f"{len(sev)} policies violated", "points": extra})
        if compliance["confidence"] >= 90:
            score += 5
            factors.append({"factor": f"High decision confidence ({compliance['confidence']}%)", "points": 5})
    else:
        score = 8
        factors.append({"factor": "No violation found", "points": 8})

    if rule_total:
        pts = round(rule_total * (0.12 if compliance["violation"] else 0.25))
        score += pts
        factors.append({"factor": f"{len(signals)} rule signal(s)", "points": pts})

    if any("+" in s.get("source", "") for s in signals):
        score += 6
        factors.append({"factor": "Independent evidence agrees (text pattern and price anomaly)", "points": 6})

    vrisk = vision.get("risk")
    if vrisk in ("High", "Medium"):
        pts = 12 if vrisk == "High" else 5
        score += pts
        factors.append({"factor": f"Vision agent rated image {vrisk.lower()} risk", "points": pts})
    if vision.get("matches_listing") is False:
        score += 8
        factors.append({"factor": "Image does not match the listing", "points": 8})
    if duplicates:
        score += 8
        factors.append({"factor": f"Image reused from {len(duplicates)} earlier listing(s)", "points": 8})

    score = max(0, min(int(round(score)), 100))
    confidence = int(compliance["confidence"])

    # Disagreement: rules saw a critical red flag but the LLM cleared the listing (or vice-versa).
    critical_rule = any(s["severity"] == "Critical" for s in signals)
    disagreement = engine == "gemini" and ((critical_rule and not compliance["violation"]) or
                                           (not signals and compliance["violation"] and confidence < 85))

    if disagreement:
        decision, why = "pending_review", "AI model and rules engine disagree, so a human decides."
    elif confidence < settings.MIN_CONFIDENCE_FOR_AUTOMATION:
        decision, why = "pending_review", f"Confidence {confidence}% is below the {settings.MIN_CONFIDENCE_FOR_AUTOMATION}% automation bar."
    elif score >= settings.AUTO_REJECT_AT_OR_ABOVE:
        decision, why = "auto_rejected", f"Risk {score} is at or above the auto-reject threshold ({settings.AUTO_REJECT_AT_OR_ABOVE})."
    elif score < settings.AUTO_APPROVE_BELOW and not compliance["violation"]:
        decision, why = "auto_approved", f"Risk {score} is below the auto-approve threshold ({settings.AUTO_APPROVE_BELOW})."
    else:
        decision, why = "pending_review", f"Risk {score} falls in the review band ({settings.AUTO_APPROVE_BELOW}-{settings.AUTO_REJECT_AT_OR_ABOVE - 1})."

    return {
        "risk_score": score, "severity": severity_for(score), "confidence": confidence,
        "decision": decision, "routing_reason": why, "disagreement": disagreement, "factors": factors,
    }
