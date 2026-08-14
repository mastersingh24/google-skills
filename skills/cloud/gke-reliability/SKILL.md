---
name: gke-reliability
description: >-
  Improves GKE workload reliability, using PDBs, health probes, and topology
  spread constraints. Use when configuring GKE workload reliability, setting up
  PDBs, or configuring GKE health probes (liveness, readiness, startup). Don't
  use for disaster recovery setup or full cluster backups (use gke-backup-dr
  instead).
metadata:
  category: Containers
---

# GKE Reliability

This reference covers high availability and reliability configuration for GKE
clusters and workloads.

> **MCP Tools:** `get_cluster`, `get_k8s_resource`, `describe_k8s_resource`,
> `apply_k8s_manifest`, `list_k8s_events`

## Golden Path Reliability Defaults

| Setting          | Golden Path Value     | Notes                            |
| ---------------- | --------------------- | -------------------------------- |
| Cluster type     | Regional              | Control plane replicated across zones; regional node pools default to 3 zones unless `--node-locations` overrides |
| Upgrade strategy | SURGE (`maxSurge: 1`) | Rolling upgrades with extra capacity |
| Auto-repair      | `true`                | Unhealthy nodes replaced automatically |
| Auto-upgrade     | `true`                | Nodes follow control plane version |
| Release channel  | REGULAR               | Balanced freshness and stability |
| Stateful HA      | Enabled               | `StatefulHA` addon; see below    |

**Stateful HA**: The Stateful HA Operator (the `StatefulHA` cluster addon,
`statefulHaConfig` in the cluster's `addonsConfig`) speeds up failover for
single-replica stateful workloads. You opt workloads in with a
`HighAvailabilityApplication` resource — use the template in
`assets/ha-application.yaml`. The resource's `metadata.name` **must match the
protected application's name**.

## Workflows

### 1. Verify Cluster High Availability

```
# MCP (preferred)
get_cluster(name="projects/<PROJECT>/locations/<REGION>/clusters/<CLUSTER>",
  readMask="location,locations,nodePools.locations")

# gcloud fallback
gcloud container clusters describe <CLUSTER> --region <REGION> \
  --format="json(location, locations)" \
  --quiet
```

-   If `location` is a region (e.g., `us-central1`), the control plane is
    regional
-   If `locations` has multiple entries, nodes span multiple zones

### 2. Pod Disruption Budgets (PDBs)

PDBs ensure minimum pod availability during voluntary disruptions (node
upgrades, autoscaler scale-down).

**Check existing PDBs:**

```
# MCP (preferred)
get_k8s_resource(parent="...", resourceType="poddisruptionbudget")

# kubectl fallback
kubectl get pdb --all-namespaces
```

**Create PDB:** Use the template in `assets/pdb.yaml` (set the namespace, the
`app` label selector, and either `minAvailable` or `maxUnavailable` — never
both):

```bash
kubectl apply -f assets/pdb.yaml
```

> Every production Deployment with 2+ replicas should have a PDB.

### 3. Health Probes

Every production container should have liveness and readiness probes. Startup
probes are recommended for slow-starting apps.

**Check existing probes:**

```
# MCP (preferred)
describe_k8s_resource(parent="...", resourceType="deployment", name="<APP>", namespace="<NS>")

# kubectl fallback
kubectl get deployment <APP> -n <NS> -o yaml | grep -E "livenessProbe|readinessProbe|startupProbe"
```

**Recommended probe configuration:** See the reference Deployment in
`assets/reliable-deployment.yaml`, which sets all three probe types with
explicit `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, and
`failureThreshold` values.

-   **Readiness**: Determines when a pod can accept traffic
-   **Liveness**: Determines when to restart a container
-   **Startup**: Disables liveness/readiness until the app is ready (prevents
    premature restarts). Size it as `failureThreshold * periodSeconds` = max
    allowed startup time (the template allows 30 * 5s = 150s)

### 4. Graceful Shutdown

Ensure applications handle `SIGTERM` and drain in-flight requests. See the
`terminationGracePeriodSeconds` and `preStop` sleep hook (which allows the
load balancer to deregister the pod) in `assets/reliable-deployment.yaml`.

### 5. Topology Spread Constraints

Distribute pods across zones and nodes to survive failures. See the
`topologySpreadConstraints` block in `assets/reliable-deployment.yaml`:

-   **Zone spread** (`topology.kubernetes.io/zone`, `DoNotSchedule`): Hard
    requirement -- pods must be balanced across zones
-   **Node spread** (`kubernetes.io/hostname`, `ScheduleAnyway`): Best-effort
    -- prefer distribution but don't block scheduling

### 6. Replicas

| Workload Type        | Minimum Replicas     | Reason                                |
| -------------------- | -------------------- | ------------------------------------- |
| Stateless web/API    | 2                    | Survive single pod/node failure       |
| Critical services    | 3                    | Survive zone failure with zone spread |
| Stateful (databases) | 3 (with replication) | Application-level quorum              |
| Batch/jobs           | 1                    | Ephemeral by nature                   |

## GKE-Specific Reliability Gotchas

1.  **PDBs can stall node upgrades**: A PDB with `maxUnavailable: 0` (or
    `minAvailable` equal to the replica count) never permits an eviction. GKE
    respects PDBs during node drains for up to about **1 hour**, then proceeds
    with the upgrade anyway — so an overly strict PDB doesn't block the
    upgrade, it just makes it slow and then gets overridden. Leave room for at
    least one disruption.
2.  **`safe-to-evict` blocks autoscaler consolidation**: The pod annotation
    `cluster-autoscaler.kubernetes.io/safe-to-evict: "false"` prevents the
    cluster autoscaler from removing the pod's node, blocking scale-down and
    bin-packing. Use it sparingly and only for genuinely non-evictable pods.
3.  **Probe `timeoutSeconds` defaults to 1 second**: Under load a healthy app
    can easily exceed 1s, causing spurious restarts (liveness) or traffic
    removal (readiness). Always set `timeoutSeconds` explicitly (see the probe
    configuration above and best practice 3 below).

## Best Practices & Production Guidelines

1.  **Regional clusters for production**: Always use regional clusters to
    survive zone failures.
2.  **PDBs for everything**: Every production workload with 2+ replicas needs a
    PodDisruptionBudget (PDB) to protect against voluntary disruptions.
3.  **Probes with Explicit Timeouts**: Every production container must have both
    liveness and readiness probes defined. **Always explicitly define
    `initialDelaySeconds`, `periodSeconds`, and `timeoutSeconds`** for all
    probes. Never rely on the Kubernetes default timeout of 1 second if your
    application requires more, but always set a strict limit to prevent hanging
    connections.
4.  **Zone spreading**: Use topology spread constraints to distribute pods
    across failure domains (zones and nodes).
5.  **Graceful shutdown**: Handle `SIGTERM` and set appropriate
    `terminationGracePeriodSeconds` with a `preStop` sleep hook to allow load
    balancer deregistration.
6.  **Maintenance windows**: Schedule upgrades during low-traffic periods (see
    the `gke-upgrades` skill).
