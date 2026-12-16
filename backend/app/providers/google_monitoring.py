from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class MetricSnapshot:
    cpu_percent: float | None
    memory_percent: float | None
    disk_percent: float | None
    network_mbps: float | None


def _numeric_value(point) -> float | None:
    value = point.value
    if value.HasField("double_value"):
        return float(value.double_value)
    if value.HasField("int64_value"):
        return float(value.int64_value)
    return None


def _latest_values(client, project_id: str, instance_id: str, metric_type: str, start, end):
    from google.cloud import monitoring_v3

    interval = monitoring_v3.TimeInterval(start_time=start, end_time=end)
    query = {
        "name": f"projects/{project_id}",
        "filter": f'metric.type = "{metric_type}" AND resource.labels.instance_id = "{instance_id}"',
        "interval": interval,
        "view": monitoring_v3.ListTimeSeriesRequest.TimeSeriesView.FULL,
    }
    return list(client.list_time_series(request=query))


def read_instance_metrics(project_id: str, instance_id: str) -> MetricSnapshot | None:
    """Read standard GCE CPU/network and Ops Agent memory/disk series using ADC."""
    try:
        from google.cloud import monitoring_v3
    except ImportError as exc:
        raise RuntimeError("Install backend/requirements-gcp.txt to enable Google Cloud Monitoring") from exc

    client = monitoring_v3.MetricServiceClient()
    end = datetime.now(timezone.utc)
    start = end - timedelta(minutes=10)
    project = project_id.strip()
    instance = instance_id.strip()

    def scalar(metric_type: str, scale: float = 1.0):
        try:
            series = _latest_values(client, project, instance, metric_type, start, end)
            values = []
            for item in series:
                if item.points:
                    value = _numeric_value(item.points[0])
                    if value is not None:
                        values.append(value * scale)
            return max(values) if values else None
        except Exception:
            return None

    def network_rate(metric_type: str):
        try:
            series = _latest_values(client, project, instance, metric_type, start, end)
            total_mbps = 0.0
            found = False
            for item in series:
                if not item.points:
                    continue
                point = item.points[0]
                value = _numeric_value(point)
                if value is None:
                    continue
                duration = point.interval.end_time.timestamp() - point.interval.start_time.timestamp()
                if duration > 0:
                    total_mbps += value * 8 / duration / 1_000_000
                    found = True
            return total_mbps if found else None
        except Exception:
            return None

    cpu = scalar("compute.googleapis.com/instance/cpu/utilization", 100)
    memory = scalar("agent.googleapis.com/memory/percent_used")
    disk = scalar("agent.googleapis.com/disk/percent_used")
    received = network_rate("compute.googleapis.com/instance/network/received_bytes_count")
    sent = network_rate("compute.googleapis.com/instance/network/sent_bytes_count")
    network = received + sent if received is not None and sent is not None else received if received is not None else sent
    snapshot = MetricSnapshot(cpu, memory, disk, network)
    return snapshot if any(value is not None for value in snapshot.__dict__.values()) else None
