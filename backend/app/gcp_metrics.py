import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Metric, Resource, utcnow
from .providers.google_monitoring import read_instance_metrics

logger = logging.getLogger("cloudmate.gcp")


def collect_google_metrics(db: Session) -> None:
    resources = list(db.scalars(select(Resource).where(Resource.provider == "google_cloud_monitoring")))
    for resource in resources:
        if not resource.project_id or not resource.provider_resource_id:
            logger.warning("Skipping GCP resource %s without project and instance IDs", resource.name)
            continue
        try:
            snapshot = read_instance_metrics(resource.project_id, resource.provider_resource_id)
        except Exception:
            logger.exception("Could not read Monitoring metrics for resource %s", resource.name)
            continue
        if snapshot is None:
            logger.info("No Monitoring time series returned for resource %s", resource.name)
            continue
        db.add(Metric(
            resource_id=resource.id, timestamp=utcnow(),
            cpu_percent=snapshot.cpu_percent, memory_percent=snapshot.memory_percent,
            disk_percent=snapshot.disk_percent, network_mbps=snapshot.network_mbps,
            source="google_cloud_monitoring",
        ))
    db.commit()
