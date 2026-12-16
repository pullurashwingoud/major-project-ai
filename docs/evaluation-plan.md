# Evaluation plan

This repository contains no real cloud telemetry or labelled outage dataset. The included simulation is for functional demonstrations only; it is not evidence of model quality or cost savings.

## Resource forecasting

- Compare persistence and linear-trend forecasts using a chronological holdout from each account's stored data.
- Record MAE and sample count for CPU, memory, disk, and network independently.
- Preserve a final time period for evaluation and avoid random shuffling.
- Report confidence interval coverage only after comparing the residual-based intervals with held-out observations.

## Failure-risk prediction

The current score is an explainable utilization-threshold heuristic and returns no calibrated probability. To evaluate a learned classifier, collect labelled incident windows and healthy windows, document label construction, use time-based train/validation/test splits, and report precision, recall, F1, PR-AUC, calibration, and false-alert rate. Do not train on synthetic incident labels.

## Anomaly detection

Review Isolation Forest and robust z-score events against operator-labelled anomalies. Measure precision/recall on a labelled sample and record alert volume per resource-hour. The unlabeled simulation cannot supply ground truth.

## Optimization and balancing

Compare static, reactive, and forecast/risk-aware policies in a repeatable workload replay. Track peak utilization, overload duration, replica count, request latency, error rate, policy overhead, and scaling oscillation. The current API returns a replica allocation simulation; it does not route traffic or measure production savings.

## Reproducibility

Record dataset source and license, collection period, sampling cadence, feature definitions, missing-data rules, model parameters, software versions, evaluation split, and measured outputs. Populate results only after executing the experiment. Keep cloud resource costs and operational approval separate from local model evaluation.
