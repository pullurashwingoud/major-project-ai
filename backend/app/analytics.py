import hashlib
import math
import random
from datetime import datetime, timedelta, timezone

import numpy as np
from sqlalchemy import delete, desc, select
from sqlalchemy.orm import Session
from sklearn.ensemble import IsolationForest

from .config import settings
from .models import Alert, Metric, Resource, utcnow

METRICS = ("cpu_percent", "memory_percent", "disk_percent", "network_mbps")


def ensure_resources(db: Session, owner_id: int) -> list[Resource]:
    resources = list(db.scalars(select(Resource).where(Resource.owner_id == owner_id).order_by(Resource.id)))
    if resources:
        return resources
    if not settings.simulation_mode:
        return []
    resources = [
        Resource(owner_id=owner_id, name="api-gateway", provider="simulation", region="us-central1", cpu_cores=4, memory_gb=8, disk_gb=80),
        Resource(owner_id=owner_id, name="worker-pool", provider="simulation", region="us-central1", cpu_cores=8, memory_gb=16, disk_gb=160),
        Resource(owner_id=owner_id, name="database-node", provider="simulation", region="us-central1", cpu_cores=4, memory_gb=16, disk_gb=256),
    ]
    db.add_all(resources)
    db.commit()
    for resource in resources:
        db.refresh(resource)
    return resources


def collect_metrics(db: Session, owner_id: int) -> None:
    resources = ensure_resources(db, owner_id)
    now = datetime.now(timezone.utc)
    rng = random.Random(int(now.timestamp() // 5) + owner_id)
    for index, resource in enumerate(resources):
        if resource.provider != "simulation":
            continue
        phase = now.timestamp() / 55 + index * 1.7
        cpu = 43 + 20 * math.sin(phase) + rng.uniform(-5, 5)
        memory = 54 + 10 * math.sin(phase * 0.42 + index) + rng.uniform(-3, 3)
        disk = min(92, 35 + index * 12 + now.timestamp() / 14000)
        network = max(2, 80 + 55 * math.sin(phase * 1.35) + rng.uniform(-18, 18))
        db.add(Metric(
            resource_id=resource.id, timestamp=now,
            cpu_percent=round(min(99, max(1, cpu)), 2),
            memory_percent=round(min(99, max(1, memory)), 2),
            disk_percent=round(min(99, disk), 2),
            network_mbps=round(network, 2),
            source="simulation",
        ))
    db.commit()


def resource_rows(db: Session, owner_id: int) -> list[Resource]:
    return list(db.scalars(select(Resource).where(Resource.owner_id == owner_id).order_by(Resource.id)))


def latest_metric(db: Session, resource_id: int) -> Metric | None:
    return db.scalar(select(Metric).where(Metric.resource_id == resource_id).order_by(desc(Metric.timestamp)).limit(1))


def series_for(db: Session, resource_id: int, limit: int = 120) -> list[Metric]:
    rows = list(db.scalars(select(Metric).where(Metric.resource_id == resource_id).order_by(desc(Metric.timestamp)).limit(limit)))
    return list(reversed(rows))


def metric_dict(metric: Metric) -> dict:
    return {
        "timestamp": metric.timestamp.isoformat(),
        "cpu_percent": metric.cpu_percent,
        "memory_percent": metric.memory_percent,
        "disk_percent": metric.disk_percent,
        "network_mbps": metric.network_mbps,
        "source": metric.source,
    }


def build_dashboard(db: Session, owner_id: int) -> dict:
    resources = ensure_resources(db, owner_id)
    if settings.simulation_mode and resources and not any(latest_metric(db, r.id) for r in resources):
        collect_metrics(db, owner_id)
    resources = resource_rows(db, owner_id)
    latest = [(r, latest_metric(db, r.id)) for r in resources]
    sampled = [(r, m) for r, m in latest if m is not None]
    first_sampled = next((r for r, m in latest if m is not None), None)
    series = series_for(db, first_sampled.id, 48) if first_sampled else []
    averages = {}
    coverage = {}
    for key in METRICS:
        values = [getattr(m, key) for _, m in sampled if getattr(m, key) is not None]
        averages[key] = round(sum(values) / len(values), 2) if values else None
        coverage[key] = len(values)
    return {
        "mode": "simulation" if settings.simulation_mode else "google_cloud_monitoring",
        "generated_at": utcnow().isoformat(),
        "total_resources": len(resources),
        "active_instances": sum(r.replicas for r in resources),
        "metrics": averages,
        "metric_coverage": coverage,
        "timeline": [metric_dict(m) for m in series],
        "resources": [
            {
                "id": r.id, "name": r.name, "provider": r.provider, "region": r.region,
                "project_id": r.project_id, "provider_resource_id": r.provider_resource_id,
                "cpu_cores": r.cpu_cores, "memory_gb": r.memory_gb, "disk_gb": r.disk_gb,
                "replicas": r.replicas, "metrics": metric_dict(m) if m else None,
            }
            for r, m in latest
        ],
    }


def forecast_series(values: list[float], horizon: int = 6) -> dict:
    data = np.asarray(values, dtype=float)
    data = data[np.isfinite(data)]
    if len(data) == 0:
        return {"method": "unavailable", "mae": None, "values": [], "lower": [], "upper": []}
    n = len(data)
    holdout = max(1, min(max(1, n // 5), n - 2)) if n >= 4 else 0
    if holdout:
        train = data[:-holdout]
        actual = data[-holdout:]
        baseline = np.repeat(train[-1], holdout)
        x_train = np.arange(len(train), dtype=float)
        slope, intercept = np.polyfit(x_train, train, 1)
        trend = slope * np.arange(len(train), len(train) + holdout) + intercept
        baseline_mae = float(np.mean(np.abs(actual - baseline)))
        trend_mae = float(np.mean(np.abs(actual - trend)))
        use_trend = trend_mae < baseline_mae
        mae = trend_mae if use_trend else baseline_mae
    else:
        use_trend = False
        mae = None
    if use_trend and n >= 3:
        slope, intercept = np.polyfit(np.arange(n, dtype=float), data, 1)
        predicted = slope * np.arange(n, n + horizon) + intercept
        method = "linear_trend"
    else:
        predicted = np.repeat(data[-1], horizon)
        method = "persistence"
    scale = float(np.std(np.diff(data))) if n > 1 else 0.0
    uncertainty = max(scale, mae or 0.0, 1.0)
    predicted = np.maximum(0, predicted)
    return {
        "method": method, "mae": round(mae, 3) if mae is not None else None,
        "values": [round(float(v), 2) for v in predicted],
        "lower": [round(float(max(0, v - 1.96 * uncertainty)), 2) for v in predicted],
        "upper": [round(float(v + 1.96 * uncertainty), 2) for v in predicted],
    }


def forecasts(db: Session, owner_id: int) -> list[dict]:
    output = []
    for resource in ensure_resources(db, owner_id):
        rows = series_for(db, resource.id)
        metrics = {}
        for key in METRICS:
            result = forecast_series([getattr(m, key) for m in rows])
            result["history"] = [
                {"timestamp": m.timestamp.isoformat(), "value": getattr(m, key)}
                for m in rows if getattr(m, key) is not None
            ]
            metrics[key] = result
        output.append({"resource_id": resource.id, "resource_name": resource.name, "metrics": metrics})
    return output


def risk_assessments(db: Session, owner_id: int) -> list[dict]:
    results = []
    for resource in ensure_resources(db, owner_id):
        sample = latest_metric(db, resource.id)
        if not sample:
            continue
        contributors = {}
        if sample.cpu_percent is not None:
            contributors["cpu"] = max(0, (sample.cpu_percent - 65) / 35 * 42)
        if sample.memory_percent is not None:
            contributors["memory"] = max(0, (sample.memory_percent - 72) / 28 * 35)
        if sample.disk_percent is not None:
            contributors["disk"] = max(0, (sample.disk_percent - 78) / 22 * 23)
        score = int(min(100, round(sum(contributors.values()))))
        results.append({
            "resource_id": resource.id, "resource_name": resource.name,
            "risk_score": score, "risk_band": "high" if score >= 65 else "watch" if score >= 30 else "low",
            "method": "explainable_threshold_heuristic", "calibrated_probability": None,
            "contributors": [{"metric": key, "contribution": round(value, 1)} for key, value in sorted(contributors.items(), key=lambda x: x[1], reverse=True) if value > 0],
        })
    return results


def anomalies(db: Session, owner_id: int) -> list[dict]:
    events = []
    for resource in ensure_resources(db, owner_id):
        rows = series_for(db, resource.id, 120)
        if len(rows) < 8:
            continue
        matrix = np.array([[getattr(m, k) if getattr(m, k) is not None else np.nan for k in METRICS] for m in rows], dtype=float)
        for column in range(matrix.shape[1]):
            valid = matrix[:, column][np.isfinite(matrix[:, column])]
            fill = float(np.median(valid)) if len(valid) else 0.0
            matrix[~np.isfinite(matrix[:, column]), column] = fill
        if len(rows) >= 20:
            flags = IsolationForest(contamination=0.08, random_state=17).fit_predict(matrix)
            flagged = np.where(flags == -1)[0]
        else:
            center = np.median(matrix, axis=0)
            spread = np.median(np.abs(matrix - center), axis=0) * 1.4826 + 1e-6
            flagged = np.where((np.abs((matrix - center) / spread) > 3.5).any(axis=1))[0]
        for idx in flagged[-8:]:
            row = rows[int(idx)]
            events.append({
                "resource_id": resource.id, "resource_name": resource.name,
                "timestamp": row.timestamp.isoformat(), "method": "isolation_forest" if len(rows) >= 20 else "robust_z_score",
                "metrics": {key: getattr(row, key) for key in METRICS},
                "severity": "warning",
            })
    return sorted(events, key=lambda x: x["timestamp"], reverse=True)[:30]


def optimization(db: Session, owner_id: int) -> dict:
    risks = {r["resource_id"]: r for r in risk_assessments(db, owner_id)}
    items = []
    for resource in ensure_resources(db, owner_id):
        sample = latest_metric(db, resource.id)
        if not sample:
            continue
        history = series_for(db, resource.id, 60)
        current_cpu = sample.cpu_percent if sample.cpu_percent is not None else 0.0
        future = forecast_series([m.cpu_percent for m in history if m.cpu_percent is not None])["values"]
        demand = max(future or [current_cpu])
        risk = risks.get(resource.id, {}).get("risk_score", 0)
        ai_replicas = max(1, min(resource.replicas * 3, math.ceil(resource.replicas * max(demand, current_cpu) / 65)))
        if risk >= 65:
            ai_replicas = min(resource.replicas * 3, ai_replicas + 1)
        reactive = max(1, min(resource.replicas * 3, resource.replicas + (1 if current_cpu >= 80 else 0)))
        items.append({
            "resource_id": resource.id, "resource_name": resource.name,
            "current_replicas": resource.replicas, "forecast_cpu_peak": round(demand, 1),
            "risk_score": risk,
            "static": {"replicas": resource.replicas, "reason": "Keep current allocation."},
            "reactive": {"replicas": reactive, "reason": "Scale one step when observed CPU reaches 80%."},
            "ai": {"replicas": ai_replicas, "reason": "Use forecast demand with a 65% target and add headroom for elevated heuristic risk."},
            "load_balancing": {
                "policy": "replica_weighted_distribution_simulation",
                "target_share_pct": round(ai_replicas / max(1, sum(max(1, r.replicas) for r in ensure_resources(db, owner_id))) * 100, 1),
                "projected_cpu_per_replica_pct": round(min(100, demand * resource.replicas / ai_replicas), 1),
                "note": "Distribution is simulated; no requests are routed.",
            },
            "action": "simulation_only",
        })
    return {
        "mode": "simulation_only",
        "disclaimer": "These are simulated recommendations. No cloud resources are changed.",
        "strategies": ["static", "reactive", "forecast_risk_aware"],
        "load_balancing": {"policy": "replica_weighted_distribution_simulation", "requests_routed": False},
        "items": items,
    }


def sync_alerts(db: Session, owner_id: int) -> list[dict]:
    risks = risk_assessments(db, owner_id)
    events = anomalies(db, owner_id)
    candidates = []
    for risk in risks:
        if risk["risk_score"] >= 30:
            severity = "critical" if risk["risk_score"] >= 65 else "warning"
            candidates.append((severity, f"Elevated resource risk: {risk['resource_name']}", f"Heuristic risk score {risk['risk_score']}/100. This is not a calibrated failure probability.", risk["resource_name"], f"risk:{risk['resource_id']}:{utcnow().strftime('%Y%m%d%H')}"))
    for event in events:
        candidates.append(("warning", f"Anomaly detected: {event['resource_name']}", f"{event['method']} flagged an unusual metric pattern at {event['timestamp']}.", event["resource_name"], f"anomaly:{event['resource_id']}:{event['timestamp'][:16]}"))
    for severity, title, description, resource_name, raw in candidates:
        fingerprint = hashlib.sha256(raw.encode()).hexdigest()
        if db.scalar(select(Alert.id).where(Alert.fingerprint == fingerprint)) is None:
            db.add(Alert(owner_id=owner_id, fingerprint=fingerprint, severity=severity, title=title, description=description, resource_name=resource_name))
    db.commit()
    rows = list(db.scalars(select(Alert).where(Alert.owner_id == owner_id).order_by(desc(Alert.created_at)).limit(50)))
    return [{
        "id": a.id, "severity": a.severity, "title": a.title, "description": a.description,
        "resource_name": a.resource_name, "created_at": a.created_at.isoformat(), "resolved": a.resolved,
    } for a in rows]


def fallback_answer(question: str, dashboard: dict, risks: list[dict], allocation: dict) -> str:
    q = question.lower()
    metrics = dashboard.get("metrics", {})
    if any(word in q for word in ("cpu", "memory", "disk", "network", "traffic")):
        label = "cpu_percent" if "cpu" in q else "memory_percent" if "memory" in q else "disk_percent" if "disk" in q else "network_mbps"
        value = metrics.get(label)
        if value is None:
            return f"I don't have a stored {label.replace('_', ' ')} value for this account yet."
        unit = " Mbps" if label == "network_mbps" else "%"
        return f"The account-wide average {label.replace('_', ' ')} is {value:.1f}{unit} in {dashboard.get('mode', 'unknown')} mode. This value comes from the latest stored resource samples."
    if "cloud computing" in q or "what is cloud" in q:
        return "Cloud computing means renting computing resources such as servers, storage, and databases over a network. You can scale them as demand changes and pay according to the service model. In this project, simulation mode demonstrates monitoring and recommendations without connecting to a cloud account."
    if "kubernetes" in q or "container orchestration" in q:
        return "Kubernetes coordinates containers across a cluster. It can restart unhealthy containers, distribute service traffic, and scale workloads based on policy. CloudMate's current replica recommendations are simulations and do not submit changes to a Kubernetes cluster."
    if "what is a load balancer" in q or "explain load balancing" in q:
        return "A load balancer distributes incoming requests across healthy service instances. A production policy should consider capacity and health checks. CloudMate currently simulates replica-weighted distribution; it does not route live requests."
    if any(word in q for word in ("failure", "risk", "health")):
        if not risks:
            return "There are no stored resource risk assessments yet."
        highest = max(risks, key=lambda x: x["risk_score"])
        return f"{highest['resource_name']} currently has the highest heuristic risk score at {highest['risk_score']}/100 ({highest['risk_band']}). The score is based on utilization thresholds; it is not a calibrated failure probability."
    if any(word in q for word in ("scale", "optimi", "allocation", "load balanc")):
        item = max(allocation.get("items", []), key=lambda x: x["forecast_cpu_peak"], default=None)
        if not item:
            return "There is not enough stored data to form a resource allocation recommendation yet."
        return f"For {item['resource_name']}, the forecast and risk-aware simulation recommends {item['ai']['replicas']} replicas versus {item['current_replicas']} now. This is a recommendation only; no infrastructure action was executed."
    if "forecast" in q or "predict" in q:
        return "The predictions page compares persistence and linear-trend forecasts on a chronological holdout. Check each resource's forecast and measured validation error. The interval is residual-based and depends on the amount and quality of available history."
    if "anomal" in q:
        return "Anomalies are identified from stored metric history with Isolation Forest when enough observations exist, or a robust z-score fallback for shorter histories. Check Alerts for the resource and timestamp."
    return f"I can explain this account's stored metrics, risk assessments, anomalies, forecasts, and simulated allocation recommendations. Current mode is {dashboard.get('mode', 'unknown')}. Configure OPENROUTER_API_KEY on the backend for broader conversational help."


def prune_old_metrics(db: Session) -> int:
    cutoff = utcnow() - timedelta(days=settings.metric_retention_days)
    result = db.execute(delete(Metric).where(Metric.timestamp < cutoff))
    db.commit()
    return int(result.rowcount or 0)
