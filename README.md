# TrustLens AI

**Multi-agent compliance and risk screening for e-commerce product listings.**

Marketplaces get thousands of new listings a day. A few of them break the rules or the law: fake "first copy" branded goods, "cures diabetes" supplements, vapes, forged certificates, toys that aren't safety-certified. Reviewing every listing by hand doesn't scale, and handing everything to an LLM is slow, expensive and impossible to audit.

TrustLens runs every listing through six cooperating agents. It **automatically decides the clear cases**, sends the **grey-zone cases to a human reviewer** with the evidence already gathered, and tells the seller **exactly how to fix** the listing. Every decision cites a specific policy and quotes the text that triggered it, so a human can audit any outcome in seconds.

![Dashboard](docs/screenshots/dashboard.png)

---

## Features

| | |
|---|---|
| **Parallel agent pipeline** | LangGraph fans out the Rules, Retrieval and Vision agents in parallel, then joins them for Compliance → Risk & Routing → Report |
| **Hybrid RAG** | BM25 keyword search plus Gemini embeddings, merged with Reciprocal Rank Fusion, over a 20-policy Indian marketplace handbook (FSSAI, BIS, Legal Metrology, Drugs & Magic Remedies Act…) |
| **Grounded LLM output** | JSON-mode output validated with Pydantic. Guardrails drop policy codes the model made up and lower confidence when its evidence isn't an exact quote from the listing |
| **Rules engine** | Deterministic regex red flags plus **price-anomaly detection** (e.g. a "Rolex" for ₹2,499). Also acts as the fallback engine, so the app works **with no API key** |
| **Risk routing** | An explainable additive 0–100 score. Auto-approve below 30, auto-reject at 80 or above, human review in between. Low confidence or LLM-vs-rules disagreement always goes to a human |
| **Human-in-the-loop** | JWT-protected reviewer actions, a full audit trail and an *AI–reviewer agreement rate* metric |
| **Live timeline** | Submitting returns `202 Accepted`. The pipeline runs in the background and the UI polls the per-agent events table |
| **Image forensics** | Uploads are validated, EXIF-stripped and downscaled. A perceptual hash (dHash) catches the **same photo reused across listings** |
| **Bulk screening** | Upload a seller catalogue CSV (up to 100 rows) and track batch progress |
| **Bring your own policy** | Upload a PDF, TXT or MD policy. It's chunked, embedded and searchable on the next request, with no redeploy |
| **Production basics** | Rate limiting, request IDs, structured logs, health check, Postgres-ready, Docker, CI, a one-click Render blueprint and 27 tests |

## Architecture

```mermaid
flowchart LR
    UI[React + MUI SPA] -- REST /api --> API[FastAPI]
    API -- 202 + BackgroundTask --> G
    subgraph G[LangGraph pipeline]
      direction LR
      S((start)) --> R[Rules Agent]
      S --> RT[Policy Retrieval Agent<br/>BM25 + embeddings, RRF]
      S --> V[Vision Agent<br/>Gemini + dHash]
      R --> C[Compliance Agent<br/>LLM + guardrails<br/>or offline rules]
      RT --> C
      V --> C
      C --> K[Risk & Routing Agent]
      K --> P[Report Agent]
    end
    G -- events, report --> DB[(Postgres / SQLite)]
    API --> DB
    C -. JSON mode .-> GM[Gemini 2.5 Flash]
    V -.-> GM
    RT -.-> GM
```

**Data model:** `investigations` 1─* `investigation_events` (live timeline) · `investigations` 1─* `reviews` (audit) · `policy_documents` 1─* `policy_chunks` (RAG, with embeddings cached as JSON) · `batches` 1─* `investigations` · `users`.

## Screenshots

| Investigation | Review queue |
|---|---|
| ![](docs/screenshots/investigation.png) | ![](docs/screenshots/queue.png) |
| **Bulk screening** | **Policy knowledge base** |
| ![](docs/screenshots/batch.png) | ![](docs/screenshots/policies.png) |

## Run it locally

```bash
# 1. Backend
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env            # add GEMINI_API_KEY for LLM mode (optional)
uvicorn app.main:app --reload   # http://localhost:8000/docs

# 2. Frontend (new terminal)
cd frontend
npm install
npm run dev                     # http://localhost:5173 (proxies /api to :8000)
```

Reviewer login is whatever you set in `ADMIN_EMAIL` / `ADMIN_PASSWORD` (defaults in `.env.example`).
On first start the app seeds 8 realistic sample listings so the dashboard isn't empty.

**Tests:** `cd backend && pytest -q` (offline and deterministic; the LLM path is covered with a stubbed model).

**Everything in Docker, with Postgres:** `docker compose up --build`, then open http://localhost:8000.

## Deploy (free, about 10 minutes)

**Option A: Render (one container serves the API and the UI)**
1. Push this repo to GitHub.
2. In Render, go to **New → Blueprint** and select the repo. `render.yaml` creates the web service and a Postgres database.
3. When prompted, set `ADMIN_PASSWORD`, and optionally `GEMINI_API_KEY` (free key at https://aistudio.google.com/apikey).
4. Open `https://<your-service>.onrender.com`.

> Render's free Postgres expires after 30 days. For a permanent free database, create one on **Neon** and paste its connection string as `DATABASE_URL`.

**Option B: Vercel (UI) + Render (API).** Deploy `frontend/` to Vercel with `VITE_API_URL=https://<api>.onrender.com`, and set `CORS_ORIGINS=https://<your-app>.vercel.app` on the API.

## API

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/investigations` | – (rate-limited) | Submit a listing (multipart: title, description, category, price, image) → 202 |
| GET | `/api/investigations` | – | Filter (`decision`, `severity`, `q`, `batch_id`), sort, paginate |
| GET | `/api/investigations/{id}` | – | Report, live events, review history |
| GET | `/api/investigations/{id}/image` | – | Normalised image |
| POST | `/api/investigations/{id}/review` | reviewer | Approve / reject with a note (audited) |
| POST | `/api/investigations/{id}/rerun` | reviewer | Re-run the pipeline |
| POST | `/api/batches` · GET `/api/batches/{id}` | – | Bulk CSV screening and progress |
| GET | `/api/policies` · `/api/policies/search?q=` | – | Browse and test retrieval |
| POST | `/api/policies/upload` | reviewer | Add a PDF/TXT/MD policy |
| GET | `/api/stats` | – | KPIs, trend, decision mix, top policies |
| POST | `/api/auth/login` | – | JWT |

Interactive docs: `/docs`.

## Key design decisions

- **Rules + LLM, not LLM alone.** Regex is cheap, exact and auditable but blind to context ("glue gun" vs "gun"). The LLM understands context but can make things up. Running both and routing disagreements to a human gets the precision of one and the recall of the other.
- **Routing over raw accuracy.** The business goal is "humans only look at what needs a human", so thresholds and the confidence floor are configuration (`AUTO_*`, `MIN_CONFIDENCE_FOR_AUTOMATION`), not code.
- **Async by default.** An LLM pipeline can take 5–15 s. Returning 202 and polling keeps requests short, survives proxies with 30 s timeouts, and gives the UI a live timeline for free. Next step at scale: a Redis/Celery queue.
- **Images stored in the DB (≤1024 px JPEG).** Free hosts have ephemeral disks. This keeps deploys stateless with no S3 account needed; swap in object storage at scale.
- **Graceful degradation.** No key, a timeout, a quota error or invalid JSON all fall back to the deterministic engine. The UI shows which engine decided.

## Tech stack

FastAPI · LangGraph · Google Gemini (`google-genai`) · SQLAlchemy 2 · Postgres/SQLite · PyMuPDF · Pillow · PyJWT · pytest · React 19 · Vite · MUI · Recharts · jsPDF · Docker · GitHub Actions · Render

## Disclaimer

The built-in policies are illustrative and loosely modelled on Indian e-commerce rules. They are not legal advice.

## License

MIT
