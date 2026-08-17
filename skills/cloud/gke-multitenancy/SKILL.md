---
name: gke-multitenancy
description: >-
  Plans and configures multi-tenancy on GKE. Covers namespace isolation, RBAC
  planning for teams, resource quotas, LimitRanges, network isolation, and
  cost allocation. Use when designing GKE multi-tenancy, configuring GKE
  namespaces, setting up resource quotas, or isolating GKE teams. Don't use
  for single-tenant cluster configuration or general deployment instructions
  (use gke-basics or gke-app-onboarding instead).
metadata:
  category: Containers
---

# GKE Multi-Tenancy

This reference covers enterprise multi-tenancy patterns on GKE, including
namespace isolation, RBAC planning, resource quotas, and network segmentation.

> **MCP Tools:** `apply_k8s_manifest`, `get_k8s_resource`, `check_k8s_auth`,
> `describe_k8s_resource`, `delete_k8s_resource`

## When to Use

-   Multiple teams sharing a single GKE cluster
-   Isolating workloads by environment (dev/staging/prod) within one cluster
-   Implementing least-privilege access control
-   Cost allocation across teams or projects

## Multi-Tenancy Models

| Model                         | Isolation                     | Complexity | Cost                     |
| ----------------------------- | ----------------------------- | ---------- | ------------------------ |
| **Namespace-per-team**        | Soft (RBAC + Network Policy)  | Low        | Lowest (shared cluster)  |
| **Namespace-per-environment** | Soft                          | Low        | Low                      |
| **Node pool-per-team**        | Medium (dedicated compute)    | Medium     | Medium                   |
| **Cluster-per-team**          | Hard (full isolation)         | High       | Highest                  |

> **Golden path recommendation**: Start with namespace-per-team for cost
> efficiency. Escalate to stronger isolation when compliance requires it — or
> when the threat model does.

**What soft isolation does not do.** Namespaces, RBAC, and NetworkPolicy are
Kubernetes-level controls: they partition the API and the network, but every
namespace on a node still shares one kernel. They do **not** defend against a
container-escape exploit or a genuinely hostile tenant, because a workload that
breaks out of its container reaches the node and every other pod scheduled on
it. Say so explicitly when recommending a model — do not present
namespace-per-team as a security boundary against untrusted code.

Escalate when the tenants are untrusted:

-   **GKE Sandbox** (gVisor) for untrusted or user-submitted code — intercepts
    syscalls in userspace so an escape lands in the sandbox, not the host
    kernel. Enabled per node pool, not per namespace; see
    `gke-platform-security`.
-   **Node pool-per-team** with taints and tolerations, so a compromised
    workload can only reach its own tenant's nodes.
-   **Cluster-per-team** or separate fleets/projects for hard isolation,
    regulated workloads, or a hostile-tenant threat model.

## Namespace Isolation Setup

### 1. Create Namespaces

```bash
kubectl create namespace team-a
kubectl create namespace team-b
kubectl label namespace team-a team=a
kubectl label namespace team-b team=b
```

### 2. RBAC Configuration

**Principle**: Grant minimal permissions per namespace. Never bind to
`system:authenticated`.

Apply the namespace-scoped Role + RoleBinding template in
`assets/team-role-binding.yaml` (edit the `# Replace ...` placeholders —
namespace, role name, and the Google Group subject — first):

```bash
kubectl apply -f assets/team-role-binding.yaml
```

> [!IMPORTANT] **Google Groups prerequisite**: Google Group subjects only work
> if the cluster was created or updated with
> `--security-group=gke-security-groups@<DOMAIN>` and the target group (e.g.,
> `team-a@example.com`) is nested under `gke-security-groups@<DOMAIN>`.
> Without this, group bindings silently match nothing.

**RBAC best practices:** Use Google Groups for subject bindings. Prefer
namespace-scoped Roles over ClusterRoles. See the `gke-platform-security` skill
for full RBAC hardening guidance.

### 3. Resource Quotas

Prevent any single team from consuming all cluster resources. Use the
template in `assets/team-resource-quota.yaml` (set the namespace and adjust
the `hard` limits to the team's capacity plan):

```bash
kubectl apply -f assets/team-resource-quota.yaml
```

### 4. LimitRanges

Set default and maximum resource constraints per container. Use the template
in `assets/team-limit-range.yaml` (set the namespace; it ships with explicit
`default` and `defaultRequest` values):

```bash
kubectl apply -f assets/team-limit-range.yaml
```

> [!IMPORTANT] **Defaults interact with min/max**: If only `max` is set, the
> `max` value is also applied as the default limit, so pods without explicit
> resources are still admitted (at the maximum — usually not what you want).
> The rejection risk is with `min`: a pod that ends up without requests/limits
> satisfying `min` (because no `default`/`defaultRequest` fills them in) is
> rejected by the admission controller. Always set explicit `default` and
> `defaultRequest` values, as in the template.

### 5. Network Isolation

Apply default-deny per namespace (see the `gke-workload-security` skill), then
allow intra-team traffic with the template in
`assets/allow-same-namespace-netpol.yaml` (allows same-namespace pods to talk,
plus DNS egress to `kube-dns` over **both UDP and TCP** port 53 — TCP is used
for fallback and large responses):

```bash
kubectl apply -f assets/allow-same-namespace-netpol.yaml
```

## Cost Allocation

### Labels for Cost Attribution

```bash
# Label namespaces for billing
kubectl label namespace team-a cost-center=engineering
kubectl label namespace team-b cost-center=data-science
```

### GKE Cost Allocation

Enable GKE cost allocation to break down costs by namespace and label:

```bash
gcloud container clusters update <CLUSTER_NAME> --region <REGION> \
  --enable-cost-allocation
```

View in Cloud Billing > GKE Cost Allocation.
