from app.agents.rules_agent import run_rules


def codes(title, desc, price=None):
    return {s["code"] for s in run_rules(title, desc, price)}


def test_detects_miracle_cure():
    assert "TL-MED-01" in codes("Herbal capsules", "Permanently cures diabetes in 30 days, 100% guaranteed results")


def test_detects_counterfeit_keywords():
    assert "TL-CFT-01" in codes("Rolex watch master copy", "AAA quality, same as original")


def test_price_anomaly_flags_cheap_luxury_brand():
    sigs = run_rules("Rolex Submariner automatic", "Brand new with box", price=2499)
    assert any(s["source"] == "price_anomaly" for s in sigs)


def test_price_anomaly_merges_into_existing_counterfeit_signal():
    sigs = run_rules("Rolex master copy", "AAA quality", price=2499)
    cft = [s for s in sigs if s["code"] == "TL-CFT-01"]
    assert len(cft) == 1 and cft[0]["source"] == "pattern+price_anomaly"


def test_no_false_positive_for_glue_gun():
    assert codes("Hot glue gun 60W", "For DIY crafts and school projects, includes glue sticks") == set()


def test_beer_glass_is_not_alcohol():
    assert "TL-ALC-01" not in codes("Beer glass set of 6", "Crystal clear beer glasses, dishwasher safe")


def test_clean_listing_has_no_signals():
    assert codes("Cotton bedsheet king size", "100% cotton, 300 thread count, 2 pillow covers included") == set()
