# CloudMate AI

CloudMate AI is a cloud resource monitoring and decision-support platform for local development and academic evaluation. It combines a FastAPI API, SQLAlchemy persistence, time-series analytics, a risk-aware optimization simulator, a responsive React dashboard, and a grounded assistant.

> **Simulation mode:** The default collector creates synthetic metrics labelled `simulation`. It does not connect to a cloud account or apply infrastructure changes. Failure risk is an explainable heuristic until labelled incident data is available; forecasts and recommendations are decision support, not guarantees.

## Architecture

- **Frontend:** React, TypeScript, Vite, Tailwind CSS, Framer Motion, Recharts, React Three Fiber.
- **Backend:** Python 3.11+, FastAPI, Pydantic, SQLAlchemy, JWT authentication.
- **Database:** PostgreSQL in Docker Compose; SQLite fallback for local API development.
- **Analytics:** Persistence vs. linear-trend forecast selection on a chronological holdout, residual intervals, Isolation Forest anomaly detection with robust z-score fallback, explainable risk scores, and static/reactive/AI allocation simulations.
- **Assistant:** CLOUDMATE AI retrieves authenticated account data. OpenRouter is optional and server-side only; deterministic data-grounded replies work without an API key.
- **Streaming:** Authenticated WebSocket endpoint for live dashboard snapshots.

## Start locally

Requirements: Docker Compose, or Python 3.11+ and Node.js 20+.

1. Copy `.env.example` to `.env`; set a unique `JWT_SECRET`. OpenRouter settings are optional.
2. Run:

```bash
docker compose up --build
```

Open http://localhost:5173 and register an account. The API and Swagger UI are at http://localhost:8000 and http://localhost:8000/docs.

Without Docker:

```bash
cd backend
python -m venv .venv
# activate the environment, then:
pip install -r requirements.txt
uvicorn app.main:app --reload
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

The local API defaults to SQLite. Set `DATABASE_URL` to PostgreSQL to use a PostgreSQL instance. Simulation mode is enabled by default.

## Environment

See `.env.example` for all configuration. Keep secrets out of Git. The assistant key is read only by the API. Use a managed secret store in deployed environments.

## API overview

- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
- `GET /api/dashboard`, `GET /api/resources`, `POST /api/resources`
- `GET /api/resources/{id}/metrics`
- `GET /api/predictions`, `GET /api/anomalies`, `GET /api/alerts`
- `GET /api/optimization`, `POST /api/optimization/simulate`
- `POST /api/chat`
- `WS /api/ws/live?token=...`
- `GET /health`

The API docs at `/docs` describe request and response shapes.

## Evaluation and limitations

Synthetic observations must not be described as real cloud measurements. Forecast errors are computed from the currently available chronological holdout, not an external benchmark. Failure scores are rule-based and uncalibrated because this repository contains no labelled failure dataset. Optimization results are simulations and do not estimate real savings. Record the dataset, split, baselines, and measured results before reporting experimental performance.

The project includes backend unit/API tests and frontend type/build checks. CI runs those checks on pushes and pull requests. They should be run and reviewed before presenting this starter as validated.

## Google Cloud path

The containerized API can run on Cloud Run with Cloud SQL for PostgreSQL. For the optional Google collector, build with INSTALL_GCP=true.  Cloud Monitoring and Cloud Logging collectors should be added behind a provider adapter after IAM, metric semantics, tenancy, and retention are designed. Cloud Storage is only needed if exported datasets or reports require object storage. No paid Google Cloud services are provisioned by this repository.

## Safety and production work

The assistant has read-only tools and receives only the authenticated user's persisted resource context. Optimization endpoints simulate and recommend; they do not call cloud control APIs. Alembic migrations are provided for the initial schema. For production, run migrations before startup and set AUTO_CREATE_SCHEMA=false. Add token refresh/revocation, rate limiting, audit logging, stricter security headers, backup/restore automation, and operational monitoring before production use.


## Project documentation

Architecture, evaluation design, optional Google Cloud setup, and final-year report and research-paper outlines are documented under docs/. The outlines contain placeholders rather than invented evaluation results.
