"""LLM-backed agents (Vision + Compliance) with deterministic fallbacks and output guard rails."""
import json
import re

from app.agents.schemas import ComplianceDecision, PolicyViolation, VisionResult
from app.llm import gemini
from app.policies.catalog import POLICY_BY_CODE

SEVERITY_ORDER = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}

VISION_PROMPT = """You are the vision analyst on a marketplace Trust & Safety team.
The seller titled this listing: "{title}".
Look at the product image and report, as JSON:
- description: one sentence on what the image actually shows
- detected_objects: main objects
- visible_text: any text, brand logos, phone numbers or watermarks you can read ("" if none)
- risk: "Low" | "Medium" | "High"  (High = weapons, drugs, identity documents, explicit content,
  wildlife products, visible counterfeit logos; Medium = brand logos, batteries, chemicals, contact details)
- concerns: short list of specific concerns ([] if none)
- matches_listing: does the image plausibly show the product in the title?
- reason: one or two sentences justifying the risk level
Only describe what is visible. Do not guess."""

COMPLIANCE_PROMPT = """You are a senior Trust & Safety investigator for an Indian e-commerce marketplace.
Decide whether this listing violates marketplace policy. Use ONLY the policies provided.

LISTING
Title: {title}
Category: {category}
Price: {price}
Description:
\"\"\"{description}\"\"\"

AUTOMATED RULE SIGNALS (regex / heuristics; may contain false positives, verify against context):
{signals}

VISION ANALYSIS OF THE PRODUCT IMAGE:
{vision}

CANDIDATE POLICIES (retrieved by search):
{policies}

Instructions:
1. A rule signal is not automatically a violation, e.g. "gun" in "glue gun" or "first copy" in a book title.
2. Cite only policy codes from the candidate list. For each violated policy give an exact short quote
   from the listing (or "image" if the evidence is visual) as evidence.
3. confidence = how sure you are of the overall decision (0-100).
4. summary = 2-3 sentences a reviewer can read in 10 seconds.
5. seller_guidance = concrete steps the seller can take to make the listing compliant
   ("" if the item is fundamentally prohibited and cannot be fixed, say so instead).

Respond as JSON with keys: violation, confidence, violated_policies[{{code, reason, evidence}}], summary, seller_guidance."""


def analyse_image(title: str, image_bytes: bytes | None) -> tuple[dict, str]:
    """Returns (vision dict, status) where status is completed | skipped."""
    if not image_bytes:
        return {"skipped": True, "reason": "No image was uploaded."}, "skipped"
    result = gemini.generate_json(VISION_PROMPT.format(title=title), VisionResult, image_bytes=image_bytes)
    if result is None:
        return {"skipped": True, "reason": "Vision model not configured or unavailable; image kept for the reviewer."}, "skipped"
    return result.model_dump(), "completed"


def _fmt_policies(policies: list[dict]) -> str:
    return "\n".join(f"[{p['code']}] {p['title']} (severity {p['severity']}): {p['text']}" for p in policies)


def _fmt_signals(signals: list[dict]) -> str:
    if not signals:
        return "none"
    return "\n".join(f"- {s['code']} {s['title']}: matched {', '.join(s['matches'])}" for s in signals)


def decide_with_llm(listing: dict, signals: list[dict], vision: dict, policies: list[dict]) -> ComplianceDecision | None:
    prompt = COMPLIANCE_PROMPT.format(
        title=listing["title"], category=listing.get("category") or "unspecified",
        price=f"₹{listing['price']:,.0f}" if listing.get("price") else "unspecified",
        description=listing["description"][:4000], signals=_fmt_signals(signals),
        vision=json.dumps(vision, ensure_ascii=False), policies=_fmt_policies(policies),
    )
    return gemini.generate_json(prompt, ComplianceDecision)


def apply_guardrails(decision: ComplianceDecision, listing: dict, allowed_codes: set[str]) -> tuple[ComplianceDecision, list[str]]:
    """Drop hallucinated policy codes and flag evidence that is not actually in the listing."""
    notes: list[str] = []
    text = f"{listing['title']} {listing['description']}".lower()
    kept: list[PolicyViolation] = []
    for v in decision.violated_policies:
        if v.code not in allowed_codes:
            notes.append(f"Removed citation of {v.code}: not among the retrieved or rule-matched policies.")
            continue
        ev = v.evidence.strip().strip('"').lower()
        if ev and ev != "image" and ev not in text and re.sub(r"\s+", " ", ev) not in re.sub(r"\s+", " ", text):
            notes.append(f"Evidence for {v.code} is paraphrased, not an exact quote; confidence reduced.")
            decision.confidence = max(decision.confidence - 10, 0)
        kept.append(v)
    decision.violated_policies = kept
    if decision.violation and not kept:
        notes.append("Model reported a violation without a valid policy citation; treated as uncertain.")
        decision.confidence = min(decision.confidence, 50)
    return decision, notes


def decide_offline(listing: dict, signals: list[dict], vision: dict) -> ComplianceDecision:
    """Deterministic decision used when no LLM is configured or the LLM call failed."""
    if not signals and vision.get("risk") != "High":
        return ComplianceDecision(
            violation=False, confidence=72,
            summary="No policy red flags were found by the rules engine, and the closest policies do not "
                    "apply to this listing. Recommended for approval.",
            seller_guidance="",
        )
    signals = sorted(signals, key=lambda s: (-SEVERITY_ORDER[s["severity"]], -s["weight"]))
    violations = [PolicyViolation(code=s["code"], reason=f"Listing matches the '{s['title']}' policy.",
                                  evidence=s["matches"][0]) for s in signals]
    top = signals[0] if signals else None
    total = sum(s["weight"] for s in signals)
    confidence = min(60 + total // 3, 92)
    guidance = "; ".join(dict.fromkeys(FIX_HINTS.get(POLICY_BY_CODE.get(s["code"], {}).get("category", ""), "")
                                       for s in signals if s["code"] in POLICY_BY_CODE)).strip("; ")
    summary = (f"The listing triggered {len(signals)} policy rule(s); the most serious is "
               f"{top['code']} ({top['title']}) on '{top['matches'][0]}'." if top else
               "The product image was rated high risk by the vision agent.")
    return ComplianceDecision(violation=True, confidence=confidence, violated_policies=violations,
                              summary=summary, seller_guidance=guidance)


FIX_HINTS = {
    "Prohibited Item": "This item category cannot be sold on the marketplace; remove the listing",
    "Restricted Item": "Apply for category approval and upload the required licence before relisting",
    "Misleading Claims": "Remove disease, cure, guaranteed-result and fake-discount claims; describe only verifiable features",
    "Intellectual Property": "Remove brand names you are not authorised to use, or upload a brand authorisation letter",
    "Safety & Certification": "Add the BIS/ISI registration number and safety details to the listing",
    "Regulatory Labelling": "Add mandatory declarations (FSSAI licence, MRP, net quantity, manufacturer, country of origin)",
    "Listing Quality": "Replace the image with a clean photo of the actual product without contact details or watermarks",
}
