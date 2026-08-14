# HPA on Cloud Monitoring Metrics (Custom & External)

Scaling on Cloud Monitoring metrics (e.g., Pub/Sub queue length) requires the
**Custom Metrics Stackdriver Adapter** in the cluster — it is not served
natively by the GKE control plane.

## 1. Deploy the Custom Metrics Stackdriver Adapter

```bash
kubectl create clusterrolebinding cluster-admin-binding \
    --clusterrole cluster-admin --user "$(gcloud config get-value account)"

kubectl apply -f https://raw.githubusercontent.com/GoogleCloudPlatform/k8s-stackdriver/master/custom-metrics-stackdriver-adapter/deploy/production/adapter_new_resource_model.yaml
```

## 2. Grant the adapter read access to Cloud Monitoring

On clusters with Workload Identity Federation, bind `roles/monitoring.viewer`
to the adapter's Kubernetes service account
(`custom-metrics/custom-metrics-stackdriver-adapter`):

```bash
gcloud projects add-iam-policy-binding projects/{project_id} \
    --role roles/monitoring.viewer \
    --member=principal://iam.googleapis.com/projects/{project_number}/locations/global/workloadIdentityPools/{project_id}.svc.id.goog/subject/ns/custom-metrics/sa/custom-metrics-stackdriver-adapter
```

## 3. Pick the metric type

-   **Custom metrics** (`type: Pods` or `Object`): metrics your workload emits
    to Cloud Monitoring (e.g., `custom.googleapis.com|...` or metrics scraped
    via Managed Service for Prometheus). Tied to the Pods being scaled.
-   **External metrics** (`type: External`): metrics originating outside the
    cluster (e.g.,
    `pubsub.googleapis.com|subscription|num_undelivered_messages`).

## 4. Worked example: HPA on an external metric (Pub/Sub backlog)

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: pubsub
spec:
  minReplicas: 1
  maxReplicas: 5
  metrics:
  - type: External
    external:
      metric:
        name: pubsub.googleapis.com|subscription|num_undelivered_messages
        selector:
          matchLabels:
            resource.labels.subscription_id: {subscription_id}
      target:
        type: AverageValue
        averageValue: 2
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: pubsub
```
