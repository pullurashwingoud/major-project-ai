# CloudMate AI architecture

## Data flow

Browser dashboard (React) -> authenticated REST and WebSocket -> FastAPI API -> analytics, optimization, assistant, SQLAlchemy -> PostgreSQL or SQLite.

The simulation collector writes synthetic samples labelled simulation. The optional Google Cloud Monitoring adapter reads existing GCE metrics with Application Default Credentials. CLOUDMATE AI receives reduced account context and optionally calls the server-side OpenRouter gateway. The assistant and optimizer cannot mutate infrastructure.

## Services and boundaries

- Account authentication uses Argon2 password hashes and signed bearer tokens. Resource reads are filtered by authenticated account.
- Forecasting compares persistence and linear trend on a chronological holdout and returns measured error and residual intervals.
- Anomaly detection uses Isolation Forest when enough samples exist and a robust z-score fallback for shorter histories.
- Failure risk is an explainable threshold score, not a calibrated probability. A labelled failure dataset is required before fitting and evaluating a classifier.
- Optimization compares static, reactive, and forecast/risk-aware replicas. Replica-weighted distribution is a simulation; no requests are routed.
- Simulation is the default. Live Google Cloud collection is opt-in and read-only.

## Main tables

| Table | Purpose |
| --- | --- |
| users | Account identity and password hash |
| resources | Account-owned resource metadata |
| metrics | Timestamped CPU, memory, disk, network values and source |
| prediction_runs | Explicit forecast snapshots |
| alerts | Deduplicated risk and anomaly history |
| optimization_runs | Saved allocation simulations |
| chat_messages | Conversation history |

The local MVP initializes schema from SQLAlchemy metadata. Alembic provides an initial migration; disable automatic schema creation and migrate first for deployed environments.
