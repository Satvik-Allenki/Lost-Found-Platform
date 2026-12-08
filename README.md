# The Lost & Found Detective

An AI-powered, multi-agent campus Lost & Found platform built with **React + Vite + Tailwind CSS**, **FastAPI**, **MongoDB Atlas (PyMongo)**, **LangGraph**, **Google Gemini Vision**, **CLIP & Sentence Transformers**, and **Cloudinary**.

---

## Multi-Agent Architecture

A **LangGraph Supervisor Agent** coordinates four specialized agents over a shared `DetectiveState`:

1. **Image Understanding Agent** (`backend/app/agents/image_agent.py`):
   - Uses **Google Gemini Vision** to extract structured JSON attributes (`category`, `color`, `brand`, `features`, `description_summary`, `missing_or_uncertain`).
   - Automatically falls back to text-based extraction when a lost-item report omits an image.
2. **Intelligent Matching Agent** (`backend/app/agents/matching_agent.py`):
   - Computes deterministic weighted similarity (`0–100`) using:
     - **35%** CLIP image embeddings (`clip-ViT-B-32`)
     - **25%** Sentence Transformer text embeddings (`all-MiniLM-L6-v2`)
     - **20%** Attribute matching (category, color, brand, features)
     - **10%** Campus location proximity
     - **10%** Timestamp compatibility
   - Re-normalizes weights automatically when an optional lost-item image is absent.
   - Supports bidirectional matching (`lost -> found` and `found -> lost`) and prevents duplicate `(lost_item_id, found_item_id)` records.
3. **Ownership Verification Agent** (`backend/app/agents/verification_agent.py`):
   - Generates 3 targeted verification questions from confidential `private_features` without revealing answers.
   - Evaluates submitted answers into `PASS`, `UNCERTAIN` (escalated to Admin), or `FAIL`.
4. **Recovery Coordination Agent** (`backend/app/agents/recovery_agent.py`):
   - Suggests a safe staffed campus handover desk, dispatches in-app & optional SMTP notifications, and requires dual-party confirmation (or Admin override) before marking an item as `recovered`.

---

## Project Structure

```text
Lost-Found-Platform/
├── backend/
│   ├── app/
│   │   ├── agents/          # LangGraph Supervisor, state, and 4 specialized agents
│   │   ├── controllers/     # Auth, items, matches, verifications, recoveries, admin
│   │   ├── database/        # MongoDB Atlas connection & index setup
│   │   ├── middleware/      # JWT auth, RBAC guards, slowapi rate limiting
│   │   ├── routes/          # FastAPI REST routers
│   │   ├── schemas/         # Pydantic request/response models
│   │   ├── services/        # Gemini, CLIP/SentenceTransformers, Cloudinary, notifications
│   │   ├── utils/           # Argon2/JWT security, image validation, deterministic scoring
│   │   ├── config.py
│   │   └── main.py
│   ├── tests/               # Pytest suites across Phases 2, 4, 5, 6, and 7
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── hooks/
│   │   ├── layouts/
│   │   ├── pages/           # All 12 pages (Landing, Auth, Dashboard, Reports, Matches, Verify, Recoveries, Alerts, Admin)
│   │   ├── services/
│   │   └── utils/
│   ├── Dockerfile
│   ├── nginx.conf.template
│   ├── package.json
│   └── .env.example
├── docker-compose.yml
├── .gitignore
└── README.md
```

---

## Environment Variables

### Backend (`backend/.env`)

Copy `backend/.env.example` to `backend/.env` and configure:

| Variable | Description |
|---|---|
| `MONGODB_URI` | MongoDB Atlas SRV connection string |
| `MONGODB_DB_NAME` | Database name (default: `lost_found_detective`) |
| `JWT_SECRET_KEY` | Strong random secret (32+ chars recommended) |
| `GEMINI_API_KEY` | Google Gemini API key |
| `GEMINI_MODEL` | Gemini model ID (default: `gemini-3.5-flash-lite`) |
| `CLOUDINARY_CLOUD_NAME` | Cloudinary cloud name |
| `CLOUDINARY_API_KEY` | Cloudinary API key |
| `CLOUDINARY_API_SECRET` | Cloudinary API secret |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` | Optional SMTP credentials for email alerts |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins |

### Frontend (`frontend/.env`)

Copy `frontend/.env.example` to `frontend/.env`:

```env
VITE_API_BASE_URL=http://localhost:8000
```

---

## Local Development

### Backend

```bash
cd backend
python -m venv .venv
# Activate .venv, then:
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

API documentation is available at `http://localhost:8000/docs`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at `http://localhost:5173`.

### Running Backend Tests

```bash
pytest backend/tests -v
```

---

## Google Cloud Run Deployment

### 1. Deploy Backend to Cloud Run

```bash
cd backend
gcloud run deploy lost-found-backend \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --memory 2Gi \
  --cpu 2 \
  --set-env-vars "APP_ENV=production,MONGODB_DB_NAME=lost_found_detective"
```

Set secrets (`MONGODB_URI`, `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `CLOUDINARY_*`, `CORS_ORIGINS`) via Cloud Run environment variables or Secret Manager.

### 2. Deploy Frontend to Cloud Run

```bash
cd frontend
gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/lost-found-frontend \
  --build-arg VITE_API_BASE_URL=https://YOUR_BACKEND_CLOUD_RUN_URL .

gcloud run deploy lost-found-frontend \
  --image gcr.io/YOUR_PROJECT_ID/lost-found-frontend \
  --region us-central1 \
  --allow-unauthenticated
```

Update `CORS_ORIGINS` and `FRONTEND_URL` on the backend Cloud Run service to match the deployed frontend URL.

