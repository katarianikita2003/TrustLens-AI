"""Rules Agent: deterministic, explainable red-flag detection.

Runs in milliseconds, never hallucinates, and doubles as the fallback decision engine when
no LLM is configured or the LLM call fails. Every hit carries the exact matched text.
"""
import re

from app.policies.catalog import POLICIES

_COMPILED = [(p, [re.compile(rx, re.IGNORECASE) for rx in p["patterns"]]) for p in POLICIES]

LUXURY_BRANDS = {
    "rolex": 50000, "gucci": 15000, "louis vuitton": 30000, "prada": 20000, "apple": 8000, "iphone": 20000,
    "airpods": 5000, "nike": 1500, "adidas": 1500, "ray-ban": 3000, "rayban": 3000, "michael kors": 8000,
    "chanel": 20000, "omega": 60000, "jbl": 1000, "bose": 4000, "dyson": 15000,
}


def run_rules(title: str, description: str, price: float | None = None) -> list[dict]:
    text = f"{title}\n{description}"
    signals: list[dict] = []
    for policy, patterns in _COMPILED:
        matches = []
        for rx in patterns:
            m = rx.search(text)
            if m:
                matches.append(m.group(0))
        if matches:
            signals.append({
                "code": policy["code"], "title": policy["title"], "severity": policy["severity"],
                "weight": min(policy["weight"] + 5 * (len(matches) - 1), 100),
                "matches": list(dict.fromkeys(matches)),  # pattern order = most specific first
                "source": "pattern",
            })

    # Price anomaly: a luxury brand sold far below its realistic floor price is a classic counterfeit tell.
    if price is not None and price > 0:
        lowered = text.lower()
        for brand, floor in LUXURY_BRANDS.items():
            if re.search(rf"\b{re.escape(brand)}\b", lowered) and price < floor * 0.25:
                note = f"'{brand}' listed at ₹{price:,.0f} (typical floor ≈ ₹{floor:,.0f})"
                existing = next((s for s in signals if s["code"] == "TL-CFT-01"), None)
                if existing:  # merge: one signal per policy, stronger weight, both kinds of evidence
                    existing["matches"].append(note)
                    existing["weight"] = min(existing["weight"] + 15, 100)
                    existing["source"] = "pattern+price_anomaly"
                else:
                    signals.append({"code": "TL-CFT-01", "title": "Counterfeit and replica branded goods",
                                    "severity": "High", "weight": 35, "source": "price_anomaly", "matches": [note]})
                break
    return signals
