# Final-year project report outline

## Title

AI-Orchestrated Cloud Resource Optimization and Failure Prediction System

## Abstract

Summarize the problem, implemented system, dataset source, evaluation design, measured results, and limitations. Add performance figures only after running the documented experiments.

## Chapters

1. Introduction: resource waste, capacity planning, failure signals, objectives and scope.
2. Literature review: forecasting, anomaly detection, failure-risk modeling, autoscaling, load balancing, explainability.
3. Requirements and design: user roles, functional requirements, architecture, ER diagram, API contracts, security.
4. Data and preprocessing: source, license, cadence, cleaning, missing-value treatment, features, labels, chronological splits.
5. Methodology: persistence and trend baselines, model selection, anomaly detector, explainable score or dataset-trained classifier, simulation assumptions.
6. Implementation: React dashboard, FastAPI services, SQLAlchemy/PostgreSQL, WebSocket, assistant, simulation mode, optional Monitoring adapter.
7. Testing and evaluation: unit, API, database and frontend checks; MAE/RMSE; classification and anomaly measures when labels exist; workload replay.
8. Results and discussion: measured outputs, uncertainty, failure cases, overhead and strategy comparisons.
9. Conclusion and future work.
10. References and appendices: citations, setup, API reference, dataset card, test evidence.

## Results tables to populate

| Experiment | Dataset / split | Metric | Measured value |
| --- | --- | --- | --- |
| CPU forecast | Fill after evaluation | MAE / RMSE | Not measured |
| Memory forecast | Fill after evaluation | MAE / RMSE | Not measured |
| Failure classification | Requires labelled incidents | Precision / recall / F1 / PR-AUC | Not measured |
| Anomaly detection | Requires reviewed labels | Precision / recall / alerts per resource-hour | Not measured |
| Allocation replay | Requires workload trace | Overload duration / replicas / latency | Not measured |

Do not describe simulated telemetry as production cloud data or report unmeasured savings.
