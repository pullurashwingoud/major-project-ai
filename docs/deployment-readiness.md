# Deployment readiness

## Local stack

Use Docker Compose with PostgreSQL for development. Simulation mode is the default; no cloud resources are created. Set a unique JWT secret and do not commit environment files.

## Google Cloud target

- Cloud Run: stateless FastAPI container. Build with INSTALL_GCP=true to include the optional Monitoring client.
- Cloud SQL for PostgreSQL: structured application and metric storage. Run Alembic migrations before API startup and set AUTO_CREATE_SCHEMA=false.
- Cloud Monitoring: read-only GCE metrics through a dedicated service account with Monitoring Viewer access.
- Cloud Logging: use standard container logs; add structured correlation and audit events before production.
- Cloud Storage: optional for exported datasets or reports; it is not needed for core metric storage.

## Before deployment

1. Set SIMULATION_MODE=false only after configuring real resources and validating metric coverage.
2. Configure DATABASE_URL, JWT_SECRET, CORS_ORIGINS, and optional OpenRouter secrets through Secret Manager.
3. Attach a least-privilege service account; do not use downloaded service-account key files.
4. Apply reviewed migrations, configure Cloud SQL connectivity, private egress, health checks, backups, retention, and monitoring.
5. Evaluate Cloud Run concurrency and resource limits with representative load before setting autoscaling.
6. Confirm budget and quota with the project owner. This repository does not provision Google Cloud services.

Cloud Run and Cloud SQL incur usage-based charges when deployed. Validate current pricing and quotas in the target project before provisioning.
