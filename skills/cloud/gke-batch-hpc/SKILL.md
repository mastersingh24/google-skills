---
name: gke-batch-hpc
description: >-
  Runs batch and HPC workloads on GKE, utilizing job queues and parallel
  processing. Use when running GKE batch jobs, configuring GKE HPC, setting
  up GKE job queues with Kueue, orchestrating multi-job workloads with JobSet,
  running MPI jobs, or provisioning GPU/TPU training capacity with Dynamic
  Workload Scheduler (DWS) flex-start. Don't use for standard web application
  deployments (use gke-app-onboarding instead).
metadata:
  category: Containers
---

# GKE Batch & HPC Workloads

This reference covers running batch processing and high-performance computing
(HPC) workloads on GKE.

> **MCP Tools:** `apply_k8s_manifest`, `get_k8s_resource`,
> `describe_k8s_resource`, `get_k8s_logs`, `delete_k8s_resource`,
> `list_k8s_events`

Deployable manifest templates live in `assets/` — edit the
`# Replace ...` placeholders before applying.

## When to Use

-   Running batch data processing pipelines
-   HPC simulations (CFD, molecular dynamics, financial modeling)
-   Large-scale parallel computation (MPI, MapReduce)
-   ML training jobs
-   CI/CD build farms

## Batch Processing on GKE

### Kubernetes Jobs

Template: `assets/job.yaml` — parallel Job (`parallelism`, `completions`,
`backoffLimit`, resource requests, `restartPolicy: Never`).

### JobSet (for Complex Multi-Job Workflows)

The golden path enables JobSet monitoring (`JOBSET` in monitoringConfig).

Template: `assets/jobset.yaml` — JobSet with a `replicatedJobs` group of
worker Jobs.

For diagnosing JobSet restart loops, Spot preemptions, or node/host failures
that interrupt a running training job, see
`gke-ai-troubleshooting-jobset-interruption`.

### Kueue (Job Queuing)

Kueue manages job scheduling and resource allocation for batch workloads:

```bash
# Install Kueue
kubectl apply --server-side -f https://github.com/kubernetes-sigs/kueue/releases/latest/download/manifests.yaml
```

**Templates:**

-   `assets/kueue-queues.yaml` — ResourceFlavor + ClusterQueue (CPU/memory
    quotas) + LocalQueue for the workload namespace.
-   `assets/kueue-job.yaml` — Job submitted to the queue. Jobs must carry the
    queue-name label to be admitted by Kueue:

    ```yaml
    # In the Job metadata.labels:
    kueue.x-k8s.io/queue-name: batch-local
    ```

    Every pod must also declare **resource requests** — Kueue accounts for them
    against the ClusterQueue's quota, and if only limits are given it treats
    those limit values as the requests.

    Do **not** set `suspend: true` yourself. Kueue's webhook manages the Job's
    suspend field and decides when to start it; the Job is created suspended and
    resumed on admission. Submit it like a normal Job.

## HPC on GKE

### Compact Placement (Low-Latency Networking)

For tightly-coupled HPC workloads that need low-latency inter-node
communication:

```bash
# Standard clusters: create node pool with compact placement
gcloud container node-pools create hpc-pool \
  --cluster <CLUSTER_NAME> --region <REGION> \
  --machine-type c3-standard-44 \
  --placement-type COMPACT \
  --num-nodes 8 \
  --enable-autoscaling --min-nodes 0 --max-nodes 16 \
  --quiet
```

> **Cost note**: 8 x `c3-standard-44` = 352 vCPUs of on-demand capacity —
> verify quota and confirm the cost with the user before creating.

### MPI Workloads

Use the MPI Operator for MPI-based HPC applications:

```bash
# Install MPI Operator (pin to a release tag)
kubectl apply -f https://raw.githubusercontent.com/kubeflow/mpi-operator/v0.6.0/deploy/v2beta1/mpi-operator.yaml
```

Template: `assets/mpijob.yaml` — MPIJob with one launcher (runs `mpirun`)
and a worker replica set, `slotsPerWorker` matching worker CPU requests.

## Dynamic Workload Scheduler (GPU/TPU Training Capacity)

For GPU/TPU training jobs, use Dynamic Workload Scheduler (DWS) instead of
hoping on-demand capacity is available:

-   **Flex-start / queued provisioning**: request accelerator capacity for a
    bounded duration (up to 7 days). GKE queues the request and provisions
    **all requested nodes atomically** ("all-or-nothing") once capacity is
    available, so multi-node training never starts partially. Workloads must
    tolerate waiting for capacity; pair with Kueue, which integrates with the
    `ProvisioningRequest` API to hold jobs until nodes exist.

```bash
# Standard clusters: DWS flex-start node pool
gcloud container node-pools create dws-gpu-pool \
  --cluster <CLUSTER_NAME> --region <REGION> \
  --machine-type g2-standard-24 --accelerator type=nvidia-l4,count=2 \
  --flex-start --enable-queued-provisioning \
  --enable-autoscaling --num-nodes 0 --min-nodes 0 --max-nodes 8 \
  --reservation-affinity none \
  --quiet
```

-   **Calendar mode**: reserve GPU/TPU capacity in advance via Compute Engine
    future reservations in calendar mode — a fixed 1-90 day window starting at
    a chosen date; GKE node pools consume the reservation by name.
-   **Slurm Operator add-on** (**Preview**, GKE 1.35.2-gke.1842000+): managed
    Slurm-on-GKE operator add-on for teams that want Slurm scheduling
    semantics on GKE clusters.

**When to use what**: **reservations** for guaranteed, long-lived capacity
(**DWS calendar mode** for scheduled, time-bounded reservations up to 90
days); **DWS flex-start** for queued, time-bounded training runs on scarce
GPUs/TPUs at lower cost than on-demand; **Spot** for the cheapest capacity
when the job checkpoints and tolerates preemption at any moment.

## Cost Optimization for Batch/HPC

### Spot VMs for Batch

Batch workloads are ideal Spot VM candidates (interruptible, can checkpoint).
Use a ComputeClass with Spot-first priority and `activeMigration` to return to
Spot when available. See the `gke-compute-classes` skill for the
Spot-with-fallback pattern.

### Scale-to-Zero

Autopilot (golden path) scales nodes to zero automatically when no pods are
scheduled; on Standard, set `--min-nodes 0` on batch node pools.

## Best Practices & Production Guidelines

-   **Resource Quotas**: Always specify resource requests and limits (CPU,
    memory, and optionally GPU/TPU) for all batch/HPC manifests. This is
    critical for Kueue admission, autoscaling, and preventing resource
    starvation in the cluster.
-   **TPU/Spot Cluster Maintenance**: For long-running AI training runs on Spot
    VMs/TPUs, use a **GKE maintenance exclusion** to block automatic upgrades
    during the active training window. Set a bounded window — never open-ended:

    ```bash
    gcloud container clusters update <CLUSTER_NAME> --region <REGION> \
      --add-maintenance-exclusion-name training-run-q3 \
      --add-maintenance-exclusion-start 2026-09-01T00:00:00Z \
      --add-maintenance-exclusion-end 2026-09-15T00:00:00Z \
      --add-maintenance-exclusion-scope no_upgrades \
      --quiet
    ```

    Scope determines what is blocked and how long the exclusion may last:

    | Scope | Blocks | Maximum duration |
    | --- | --- | --- |
    | `no_upgrades` | all minor + patch upgrades, control plane and nodes | **90 days** (keep under 30 where possible) |
    | `no_minor_upgrades` | minor upgrades; patches still apply | until the minor version's end of support |
    | `no_minor_or_node_upgrades` | minor upgrades + all node upgrades | until end of support |

    A multi-week training run fits `no_upgrades` comfortably. Constraints to
    respect: at most 3 `no_upgrades` exclusions, they must leave at least
    **48 hours of maintenance availability in any 92-day rolling window**, and
    a cluster holds at most 20 exclusions total. Exclusions generally cannot
    extend past the end-of-support date for the cluster's minor version.
    Omitting `--add-maintenance-exclusion-scope` defaults to blocking all
    upgrades.
-   **MPI Workloads**: Use the standalone **Kubeflow MPI Operator** (which
    owns the `MPIJob` v2beta1 custom resource) to orchestrate distributed MPI
    applications — not the Kubeflow Training Operator.
-   **Kueue & JobSet**: Use **Kueue** for multi-tenant job queueing and fair
    sharing; use **JobSet** for multi-component tightly coupled workloads.
-   **Resilience**: Always set a `backoffLimit` on Jobs, and implement
    application-level checkpointing (e.g., using Orbax or PyTorch checkpointing)
    to survive Spot VM preemption.
