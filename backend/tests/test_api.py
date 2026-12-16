import io
import time

from PIL import Image


def _wait(client, inv_id, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        d = client.get(f"/api/investigations/{inv_id}").json()
        if d["status"] in ("completed", "failed"):
            return d
        time.sleep(0.1)
    raise AssertionError("pipeline did not finish")


def _png(color=(200, 30, 30)):
    buf = io.BytesIO()
    img = Image.new("RGB", (120, 120), color)
    for x in range(60):
        for y in range(120):
            img.putpixel((x, y), (10, 10, 10))
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_submit_runs_full_pipeline(client):
    r = client.post("/api/investigations", data={
        "title": "Disposable vape 5000 puffs", "description": "Nic salt e-liquid, mango ice flavour", "price": "899"})
    assert r.status_code == 202
    d = _wait(client, r.json()["id"])
    assert d["status"] == "completed"
    assert d["decision"] == "auto_rejected"
    assert d["report"]["violated_policies"][0]["code"] == "TL-TOB-01"
    agents = {e["agent"] for e in d["events"] if e["status"] in ("completed", "skipped")}
    assert agents == {"Rules Agent", "Policy Retrieval Agent", "Vision Agent", "Compliance Agent",
                      "Risk & Routing Agent", "Report Agent"}


def test_validation_errors(client):
    assert client.post("/api/investigations", data={"title": "x", "description": "short"}).status_code == 422
    bad = client.post("/api/investigations", data={"title": "Thing here", "description": "A valid description"},
                      files={"image": ("a.png", b"not-an-image", "image/png")})
    assert bad.status_code == 400


def test_image_upload_and_duplicate_detection(client):
    data = {"title": "Ceramic coffee mug", "description": "350 ml ceramic mug, microwave safe"}
    first = _wait(client, client.post("/api/investigations", data=data, files={"image": ("m.png", _png(), "image/png")}).json()["id"])
    second = _wait(client, client.post("/api/investigations", data=data, files={"image": ("m2.png", _png(), "image/png")}).json()["id"])
    assert client.get(f"/api/investigations/{first['id']}/image").headers["content-type"] == "image/jpeg"
    dup = second["report"]["vision"]["duplicate_of"]
    assert dup[0]["id"] == first["id"]


def test_review_requires_auth_and_records_audit(client, auth):
    inv = _wait(client, client.post("/api/investigations", data={
        "title": "Herbal capsules", "description": "Permanent cure for diabetes, 100% guaranteed results"}).json()["id"])
    assert client.post(f"/api/investigations/{inv['id']}/review", json={"decision": "rejected"}).status_code == 401
    r = client.post(f"/api/investigations/{inv['id']}/review", json={"decision": "rejected", "note": "Medical claim"},
                    headers=auth)
    assert r.status_code == 200
    body = r.json()
    assert body["decision"] == "rejected"
    assert body["reviews"][0]["agrees_with_ai"] is True
    assert client.get("/api/stats").json()["ai_agreement_rate"] == 100.0


def test_bad_login(client):
    assert client.post("/api/auth/login", json={"email": "reviewer@test.dev", "password": "nope"}).status_code == 401


def test_batch_csv(client):
    csv = ("title,description,price\n"
           "Steel water bottle,1 litre insulated bottle keeps cold 24h,499\n"
           "Rolex Daytona,Brand new Rolex Daytona automatic with box,3000\n")
    r = client.post("/api/batches", files={"file": ("catalog.csv", csv, "text/csv")})
    assert r.status_code == 202
    bid = r.json()["id"]
    for _ in range(100):
        b = client.get(f"/api/batches/{bid}").json()
        if b["completed"] == 2:
            break
        time.sleep(0.1)
    assert b["completed"] == 2 and b["status"] == "completed"


def test_policy_upload_is_searchable(client, auth):
    text = "Drone policy\n\nCamera drones above 250 grams require a Digital Sky UIN and remote pilot certificate."
    r = client.post("/api/policies/upload", files={"file": ("drones.txt", text, "text/plain")}, headers=auth)
    assert r.status_code == 201
    hits = client.get("/api/policies/search", params={"q": "camera drone 500 grams"}).json()
    assert hits[0]["code"].startswith("UP-")


def test_list_filters_and_pagination(client):
    page = client.get("/api/investigations", params={"decision": "auto_rejected", "page_size": 2}).json()
    assert page["page_size"] == 2
    assert all(i["decision"] == "auto_rejected" for i in page["items"])
