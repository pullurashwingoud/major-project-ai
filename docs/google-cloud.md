# Optional Google Cloud Monitoring collector

This adapter reads metrics from existing Compute Engine instances. It does not provision resources, modify instances, or change their load balancer.

## Prerequisites

1. Enable the Cloud Monitoring API in the target Google Cloud project.
2. Authenticate locally with Application Default Credentials, or attach a least-privilege service account to the API runtime.
3. Grant Monitoring Viewer access for the project. Install/configure the Ops Agent on instances to publish memory and disk percentages.
4. Install optional dependencies: `pip install -r backend/requirements-gcp.txt`.
5. Set `SIMULATION_MODE=false`. Register each existing instance using `POST /api/resources` with `provider=google_cloud_monitoring`, its project ID, and Compute Engine instance ID.

The adapter reads CPU utilization, network received/sent byte deltas, and Ops Agent memory/disk series. Missing optional series remain null and are shown as unavailable; the collector does not substitute synthetic values in live mode. Cloud Monitoring's available sampling cadence and retention can make values delayed. Check source timestamps and metric coverage before operational use.

## Local development

For local read-only access, configure ADC with `gcloud auth application-default login` and ensure your account has Monitoring Viewer on the project. Keep credentials outside the repository. Do not commit service account key files.

## Deployment direction

For Cloud Run, use a dedicated service account with Monitoring Viewer on only the intended project, configure secrets through Secret Manager, and connect Cloud SQL via the Cloud SQL integration. Deploying Cloud Run or Cloud SQL is intentionally outside this repository's local setup. Review API quotas, metric types, project/instance identity, tenancy, and retention before connecting production resources.
