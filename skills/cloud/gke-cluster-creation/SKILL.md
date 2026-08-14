---
name: gke-cluster-creation
description: >-
  Plans and executes GKE cluster creation, provisioning, and production
  readiness audits using pre-defined templates (Autopilot, Standard Regional,
  GPU/AI Inference, AI Hypercompute). Use when creating GKE clusters,
  provisioning GKE environments, selecting cluster modes, or auditing GKE
  clusters. Don't use for application onboarding or deployment configuration
  (use gke-app-onboarding instead).
metadata:
  category: Containers
---

# GKE Cluster Creation

This reference guides creating Google Kubernetes Engine (GKE) clusters by
providing a set of best-practice templates and guiding through mode selection
and customization. The **golden path Autopilot** configuration is the default
for all new clusters.

> **MCP Tools:** `list_clusters`, `create_cluster`, `get_cluster`,
> `list_operations`, `get_operation`

## Workflow

1.  **Discover context**: Use `list_clusters` to see existing clusters. Use
    `gcloud config get-value project` if project unknown.
2.  **Gather inputs**: `project_id`, `location` (region or zone),
    `cluster_name`, environment type. If missing essential details, ask the user
    before taking action.
3.  **Select mode & explain trade-offs**: If the user hasn't specified a
    template or mode, present the available templates (e.g., Autopilot, Standard
    Regional, GPU Inference, AI Hypercompute) and explain key trade-offs (Cost
    vs. Availability, Autopilot vs. Standard node management).
4.  **Configure networking**: auto-create subnet (default) or bring-your-own.
5.  **Review golden path settings**: present the default configuration block
    (`gcloud` command or `create_cluster` JSON payload) and confirm with the
    user before creation.
6.  **Create**: Use MCP `create_cluster` tool or `gcloud` CLI.
7.  **Track**: Use `get_operation` to monitor creation progress.
8.  **Verify**: Use `get_cluster` with `readMask="*"` to confirm golden path
    settings applied.

## Mode Selection

| Criteria           | Autopilot (Golden Path)      | Standard                                       |
| ------------------ | ---------------------------- | ---------------------------------------------- |
| Node management    | Google-managed               | Self-managed                                   |
| Pricing            | Pay per pod resource request | Pay per node (VM)                              |
| Node customization | Via ComputeClasses           | Full control                                   |
| DaemonSets         | Allowed (with restrictions)  | Full control                                   |
| GPU/TPU            | Supported via ComputeClasses | Supported via node pools                       |
| Best for           | Most production workloads    | Kernel tuning, custom OS, privileged workloads |

> **Rule**: Default to Autopilot unless the customer has a specific requirement
> that Autopilot cannot satisfy.

## Best Practices

When guiding the user or generating configurations, adhere to these GKE best
practices:

### Security & Networking

1.  **Private Clusters**: Default to private clusters (`enablePrivateNodes:
    true`) with a private control plane and restricted public endpoints
    (`enable-master-authorized-networks`) to minimize attack surface.
2.  **VPC-Native Networking**: Use VPC-native clusters (`useIpAliases: true` /
    `--enable-ip-alias`) to enable alias IP ranges and pod-level firewall rules.
3.  **Workload Identity**: Prefer Workload Identity (`workloadPool:
    <PROJECT_ID>.svc.id.goog`) for securely granting GKE workloads access to
    Google Cloud services instead of static service account keys.
4.  **Shielded GKE Nodes**: Enable Shielded GKE Nodes
    (`--enable-shielded-nodes`, `--enable-secure-boot`) against rootkits and
    bootkits.
5.  **Least Privilege (RBAC)**: Institute strict Role-Based Access Control
    limits; disallow insecure `system:authenticated` /
    `system:unauthenticated` group bindings
    (`--no-enable-insecure-binding-system-authenticated
    --no-enable-insecure-binding-system-unauthenticated`).

### Cost Optimization

1.  **Autoscaling**: Enable Cluster Autoscaler and Horizontal/Vertical Pod
    Autoscaler (`--enable-autoscaling`, `--enable-vertical-pod-autoscaling`) to
    adjust resources based on demand.
2.  **Right-Sizing & Spot VMs**: Choose appropriate machine types and node
    counts. Consider Spot VMs (`--spot`) for fault-tolerant, non-critical batch
    or inference workloads.

### High Availability & Reliability

1.  **Regional Clusters**: Use Regional Clusters for production environments to
    ensure control plane replication across multiple zones (`--region` instead
    of `--zone`). *Note: Standard regional creates nodes across 3 zones by
    default.*
2.  **Pod Disruption Budgets**: Recommend setting Pod Disruption Budgets for
    application stability during node maintenance.
3.  **Release Channels**: Subscribe to a release channel (`REGULAR` or `STABLE`)
    for automated, safer cluster upgrades.

## Templates

Full `gcloud` commands and MCP `create_cluster` JSON payloads for every
template live in
[`references/cluster-templates.md`](references/cluster-templates.md). Read the
linked template before presenting a configuration to the user.

| # | Template | Best for | Key notes |
|---|----------|----------|-----------|
| 1 | [Golden Path Autopilot (Production)](references/cluster-templates.md#1-golden-path-autopilot-production) | Default for all new clusters | Private nodes, Secret Manager rotation, hardened RBAC; matches `../gke-golden-path/assets/golden-path-autopilot.yaml` |
| 2 | [Autopilot Dev/Test](references/cluster-templates.md#2-autopilot-devtest) | Non-production, cost savings | Rapid channel; **no golden path security hardening** |
| 3 | [Standard Regional (HA / Custom)](references/cluster-templates.md#3-standard-regional-high-availability--custom-requirements) | Kernel tuning, custom node OS | `--num-nodes` is **per zone** (3 zones by default); Shielded nodes, Workload Identity, Dataplane V2 |
| 4 | [GPU Inference & AI (L4 / ComputeClass)](references/cluster-templates.md#4-gpu-inference--ai-workloads-l4--computeclass) | AI/ML inference, small model serving | Autopilot + ComputeClass/GIQ, or Standard `g2-standard-4`; requires L4/G2 quota |
| 5 | [AI Hypercompute (A3 HighGPU)](references/cluster-templates.md#5-ai-hypercompute-a3-highgpu--large-model-serving) | Large-scale LLM training/serving | **Zonal** cluster; 8x H100 per node, very high cost, dedicated quota/reservation |

## Instructions

-   **RESOLVE** `project_id` from conversation context or `gcloud config
    get-value project` first; ask the user only if it cannot be resolved.
-   **ALWAYS** ask for `region` (or location).
-   **ALWAYS** ask for a unique `cluster_name`.
-   **DEFAULT** to golden path Autopilot unless customer specifies otherwise or
    has custom node/kernel/hypercompute requirements.
-   **ALWAYS WARN** when deviating to GKE Standard, highlighting that it
    deviates from the golden path and explaining the added
    operational/management overhead (manually managing node pools, upgrades, and
    autoscaling).
-   **EXPLAIN TRADE-OFFS** when presenting templates or mode choices to the user
    if they haven't specified one (e.g., Autopilot vs Standard, Cost vs
    Availability).
-   **PRESENT THE CONFIGURATION** block (`gcloud` command or JSON payload) and
    ask for confirmation before calling any creation tool.
-   **WARN** about Day-0 decisions (networking, private nodes) that are hard to
    change later.
-   **WARN** explicitly about cost and quota requirements when the user selects
    GPU (`g2-standard-4`, `a3-highgpu-8g`), TPU, or multi-region/regional
    clusters (`--region` defaults to 3 zones).
-   When using MCP `create_cluster`, the `cluster.name` parameter should be the
    **short name** (e.g., `my-cluster`), not the full resource path
    (`projects/<PROJECT_ID>/locations/<REGION>/clusters/<CLUSTER_NAME>`). The
    `parent` parameter defines the scope
    (`projects/<PROJECT_ID>/locations/<REGION>`).
