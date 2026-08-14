---
name: gke-basics
metadata:
  category: Containers
description: >-
  Core GKE hub: cluster discovery, kubectl credentials, Autopilot vs Standard
  mode selection, and routing to specialized GKE skills. Use for getting
  started with GKE, fetching cluster credentials, or deciding between
  Autopilot and Standard modes. Route specialized tasks (cluster creation
  templates, networking, security, upgrades, scaling, cost) to the matching
  skill via the routing table instead of handling them here.
---

# GKE Basics

Managed Kubernetes platform on Google Cloud. Default to Autopilot mode unless
a Standard-only capability is required.

## Autopilot vs. Standard Selection

*   **Default to Autopilot** for almost all workloads.
*   **Do not recommend Standard for these** — Autopilot covers them now:
    *   Workload separation with custom taints: add a toleration plus a
        matching `nodeSelector` and Autopilot provisions tainted nodes
        automatically (no node pool management).
    *   GPU/TPU hardware and machine-family targeting (via ComputeClasses;
        see `gke-compute-classes`).
    *   A growing subset of node/kubelet tuning via ComputeClasses
        (see `gke-compute-classes`).
*   **Standard is still required when:** workloads need privileged DaemonSets
    with arbitrary `hostPath` mounts to the host OS, custom node OS kernel
    parameters (`sysctl`), custom node images or node OS customization
    Autopilot forbids, or other admin-level node access.
*   When recommending Standard over Autopilot, explicitly cite **all** matching
    restrictions, not just the first one that applies.
*   For advanced cluster architecture or complex node pool planning, see
    `gke-cluster-creation`.

## Quick Start

Cluster creation incurs billing. Confirm project, region, and mode with the
user before running creation commands (full templates: `gke-cluster-creation`).

```bash
gcloud services enable container.googleapis.com
gcloud container clusters create-auto CLUSTER_NAME --region=REGION
gcloud container clusters get-credentials CLUSTER_NAME --region=REGION
```

Always pass `--region` (regional) or `--zone` (zonal) explicitly when fetching
credentials.

## Critical Gotchas

1.  **Autopilot resource requests (bursting changed the rules):** On clusters
    that support bursting, the old 0.25 vCPU increment rule does NOT apply —
    minimums are 50m CPU / 52 MiB memory, and limits may exceed requests.
    On clusters without bursting support, CPU requests round up to 250m
    increments (minimum 250m / 512 MiB) and limits are set equal to requests.
    General-purpose CPU:memory ratio must stay within 1:1–1:6.5; Autopilot
    automatically raises the smaller resource.
2.  **Workload Identity:** Never mount GCP service account JSON keys in Pods.
    Prefer direct IAM grants to the workload's federated identity
    (`principal://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/`
    `workloadIdentityPools/PROJECT_ID.svc.id.goog/subject/ns/NAMESPACE/sa/KSA`).
    The legacy path — annotating the KSA with
    `iam.gke.io/gcp-service-account: GSA@PROJECT_ID.iam.gserviceaccount.com` —
    only works together with a `roles/iam.workloadIdentityUser` binding on the
    GSA; the annotation alone does nothing. Full setup:
    `gke-workload-security`.
3.  **Private clusters:** `--enable-private-nodes` gives nodes private IPs;
    `--enable-private-endpoint` disables the public control plane endpoint —
    ensure DNS-based access (`--enable-dns-access`, then
    `get-credentials --dns-endpoint`) or in-VPC access first, or you lock
    yourself out. Network, subnet, and IP-range choices are Day-0 immutable
    (see `gke-networking`).

    ```bash
    gcloud container clusters create-auto CLUSTER_NAME --region=REGION \
      --enable-private-nodes \
      --enable-private-endpoint \
      --enable-master-authorized-networks \
      --master-authorized-networks=CIDR_BLOCK
    ```

## GKE Skill Routing Table

Load the single, most specific GKE sub-skill below matching your workload
requirements. **Do not load multiple GKE skills unless explicitly required**
(exception: `gke-productionize` orchestrates several domain skills by design).

| Scenario             | Trigger Keywords                                        | Target Skill                                       |
| -------------------- | ------------------------------------------------------- | -------------------------------------------------- |
| Golden Path Defaults | production defaults, golden path                        | `gke-golden-path`                                  |
| Cluster Creation     | create cluster, provision GKE                           | `gke-cluster-creation`                             |
| Core Networking      | private cluster, VPC, IP planning, Dataplane V2         | `gke-networking`                                   |
| Ingress & LB         | Gateway API, Ingress, Cloud Armor, PSC                  | `gke-service-networking`                           |
| Platform Security    | RBAC hardening, Binary Authorization, Shielded          | `gke-platform-security`                            |
| Workload Security    | Workload Identity, NetworkPolicy, PSS, secrets          | `gke-workload-security`                            |
| Workload Autoscaling | HPA, VPA, rightsizing                                   | `gke-workload-scaling`                             |
| Node Autoscaling     | Cluster Autoscaler, NAP, scale-up failures              | `gke-cluster-autoscaler`                           |
| Compute Classes      | ComputeClass, Spot fallback, GPU/TPU nodes              | `gke-compute-classes`                              |
| Cost Analysis        | BigQuery billing exports, budgets, cost queries         | `gke-cost-analysis`                                |
| Cost Optimization    | Spot VMs, rightsizing, CUDs, quotas                     | `gke-cost-optimization`                            |
| AI/ML Inference      | LLM, GPU/TPU inference, serving, vLLM                   | `gke-inference`                                    |
| Cluster Upgrades     | upgrade, maintenance window, release channel            | `gke-upgrades`                                     |
| Observability        | monitoring, logging, Prometheus, dashboards             | `gke-observability`                                |
| Multi-tenancy        | namespace isolation, resource quota, LimitRange         | `gke-multitenancy`                                 |
| Batch & HPC          | batch, HPC, Kueue, JobSet, parallel jobs                | `gke-batch-hpc`                                    |
| App Onboarding       | containerize, Dockerfile, deploy app, onboard           | `gke-app-onboarding`                               |
| Manifest Generation  | generate YAML, manifest, security context, probes       | `gke-manifest-generation`                          |
| Backup & DR          | backup plan, restore, disaster recovery, CMEK           | `gke-backup-dr`                                    |
| Storage & PVC        | SSD, PV, PVC, StorageClass, GCS FUSE, Hyperdisk         | `gke-storage`                                      |
| Reliability          | PDB, health probe, liveness, readiness                  | `gke-reliability`                                  |
| Productionization    | production readiness, productionize, audit              | `gke-productionize`                                |
| Workload Failures    | CrashLoopBackOff, OOMKilled, ImagePullBackOff, Pending  | `gke-workload-troubleshooting`                     |
| GPU/TPU Disruption   | host maintenance, node interruption, preemption         | `gke-ai-troubleshooting-handle-disruption-gpu-tpu` |
| JobSet Interruption  | JobSet restart loop, training interruption              | `gke-ai-troubleshooting-jobset-interruption`       |
| TPU v6e Crashes      | vbar_control_agent, TPU OOM, device init failure        | `gke-ai-troubleshooting-tpu-vbar-oom`              |
| TPU Metrics          | TensorCore duty cycle, TPU memory, MTTR/MTBI            | `gke-tpu-metrics-monitoring`                       |
| TPU Dynamic Slices   | TPU Slice CR, slice provisioning, stuck finalizer       | `gke-tpu-dynamic-slices-monitoring`                |

## References

Standard reference files for this skill (load on demand, not by default):

*   [references/cli-reference.md](references/cli-reference.md) — command
    surface and tool preference order (MCP server → gcloud → kubectl).
*   [references/mcp-usage.md](references/mcp-usage.md) — GKE MCP server tools
    and resource path grammar.
*   [references/core-concepts.md](references/core-concepts.md) — clusters,
    node pools, modes, and pricing concepts.
*   [references/iac-usage.md](references/iac-usage.md) — Terraform usage,
    including the Autopilot + `node_config` provider pitfall.
*   [references/client-library-usage.md](references/client-library-usage.md)
    — client library usage for cluster management.

## Conceptual & Informational Queries (CRITICAL)

For purely conceptual, educational, or informational questions (e.g. "What is
GKE?", "Explain GKE architecture", or "Compare Standard vs Autopilot" in a
generic sense):

*   **Rule**: **Answer immediately using your pre-trained knowledge.**
*   **Constraint**: **Do not execute code searches, directory listings, or other
    tool calls** unless the user explicitly requests you to inspect the local
    workspace or run a command. Keep it fast, cheap, and direct.
