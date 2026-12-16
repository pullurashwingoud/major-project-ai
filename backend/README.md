# API service

Start from the repository root with Docker Compose, or run from this directory:

    pip install -r requirements.txt
    uvicorn app.main:app --reload

The API uses PostgreSQL when DATABASE_URL is configured and SQLite otherwise. The current schema is initialized from SQLAlchemy metadata for the academic/local MVP. Add and review Alembic migrations before production deployments.

The simulation sampler runs only when SIMULATION_MODE=true. Set it false for a future real collector; no cloud provider adapter is included yet. All optimization routes are recommendation/simulation endpoints.
