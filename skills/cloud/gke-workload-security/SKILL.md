---
name: gke-workload-security
description: >-
  Audits, configures, and hardens workload-level security controls for Google
  Kubernetes Engine (GKE) applications and namespaces. Covers running cluster security
  audits (`audit_cluster.sh`), configuring Workload Identity Federation (impersonation,
  KSA/GSA binding, and pod setup), enforcing Network Policies (default-deny and Dataplane
  V2 logging), isolating high-risk pods inside GKE Sandbox (`gVisor`), enforcing Pod
  Security Standards (`restricted` labeling), and mounting Secret Manager secrets via
  CSI (`SecretProviderClass`). Use when auditing cluster security posture, isolating
  namespaces, applying pod security standards, setting up Workload Identity, or
  configuring network policies and secret volume mounts. Don't use for cluster-wide
  control plane security, RBAC hardening, Binary Authorization, Shielded Nodes,
  or enabling platform-level GKE add-ons (use gke-platform-security instead).
metadata:
  category: Security
---

# GKE Workload Security

This skill provides workflows and best practices for securing GKE workloads. It
covers security auditing, Identity and Access Management (Workload Identity),
Network Security (Network Policies), and Node Security.

## Workflows

### 1. Security Audit

Assess the current security posture of your cluster using the provided audit
script.

**Prerequisites:**

-   `gcloud` CLI authenticated.
-   `jq` command-line JSON processor installed.

**Capabilities:**

-   Checks for Workload Identity.
-   Verifies Network Policy is enabled.
-   Checks if Shielded Nodes are enabled.
-   Checks if Binary Authorization is enabled.
-   Checks for Private Cluster configuration.

**Command:**

```bash
scripts/audit_cluster.sh <cluster-name> <location> <project-id>
```

### 2. Configure Workload Identity

Workload Identity Federation lets Kubernetes Service Accounts (KSAs)
authenticate to Google Cloud APIs. It is the recommended method for workloads
to access Google Cloud APIs, and supports two setups: a direct IAM binding on
the KSA principal (recommended) or legacy impersonation of a Google Service
Account (GSA).

**Option A — Direct IAM binding (recommended):** Grant IAM roles directly to
the KSA principal. No GSA and no KSA annotation are needed.

1.  **Create Namespace and KSA:**

    ```bash
    kubectl create namespace <namespace>
    kubectl create serviceaccount <ksa-name> --namespace <namespace>
    ```

2.  **Grant the KSA principal access to the needed resource/role:**

    ```bash
    gcloud projects add-iam-policy-binding <project-id> \
        --role <role> \
        --member "principal://iam.googleapis.com/projects/<project-number>/locations/global/workloadIdentityPools/<project-id>.svc.id.goog/subject/ns/<namespace>/sa/<ksa-name>"
    ```

**Option B — GSA impersonation (legacy):** Bind the KSA to a Google Service
Account (GSA) that holds the IAM roles.

1.  **Create Namespace and KSA:** (as in Option A)

2.  **Bind KSA to GSA:**

    ```bash
    gcloud iam service-accounts add-iam-policy-binding <gsa-name>@<project-id>.iam.gserviceaccount.com \
        --role roles/iam.workloadIdentityUser \
        --member "serviceAccount:<project-id>.svc.id.goog[<namespace>/<ksa-name>]"
    ```

3.  **Annotate KSA:**

    ```bash
    kubectl annotate serviceaccount <ksa-name> \
        --namespace <namespace> \
        iam.gke.io/gcp-service-account=<gsa-name>@<project-id>.iam.gserviceaccount.com
    ```

**Verify Example Pod:** Use existing asset
`assets/workload-identity-pod.yaml` to test the configuration. Update the
`<ksa-name>` and `<namespace>` in the file first.

```bash
kubectl apply -f assets/workload-identity-pod.yaml -n <namespace>
```

### 3. Implement Network Policies

Control traffic flow between Pods using Network Policies. By default, all
traffic is allowed.

**Enable Network Policy Enforcement (Calico, two steps):**

```bash
# Step 1: Enable the NetworkPolicy addon on the control plane (master)
gcloud container clusters update <cluster-name> \
    --update-addons=NetworkPolicy=ENABLED \
    --region <region>

# Step 2: Enable enforcement on the nodes
gcloud container clusters update <cluster-name> \
    --enable-network-policy \
    --region <region>
```

> [!WARNING] Step 2 **recreates all node pools**, which is disruptive to
> running workloads. Plan for a maintenance window.

**Whenever you describe these two steps, state the Dataplane V2 exception in the
same answer** — otherwise you send a Dataplane V2 user through a node-pool
recreation they do not need. The two steps above apply *only* to Calico-based
(non-Dataplane V2) clusters. On Dataplane V2 clusters (`--enable-dataplane-v2`,
and always on Autopilot) Network Policy enforcement is built into the dataplane:
**neither step is required, and both may fail.** NetworkPolicy objects are
enforced natively. Check first:

```bash
gcloud container clusters describe <cluster-name> --region <region> \
    --format='value(networkConfig.datapathProvider)'
# ADVANCED_DATAPATH        -> Dataplane V2: skip both steps, just apply NetworkPolicy
# LEGACY_DATAPATH / empty  -> Calico: run both steps above
```

**Apply Default Deny Policy:** Isolate namespaces by denying all ingress and
egress traffic by default.

**Replace `<target-namespace>` with the namespace you want to isolate.**

```bash
kubectl apply -f assets/default-deny-netpol.yaml -n <target-namespace>
```

> [!WARNING] Default-deny **egress also blocks DNS**, which breaks most
> workloads. Pair the default-deny policy with an allow rule for port 53 over
> **both UDP and TCP** to `kube-dns` (see the DNS allow policy in the
> `gke-multitenancy` skill).

### 4. GKE Sandbox (gVisor) Pod Isolation

Run untrusted workloads in a sandbox for extra kernel isolation. *(Note:
Enabling Shielded Nodes (`--enable-shielded-nodes`) and creating GKE Sandbox
node pools (`gcloud container node-pools create ... --sandbox type=gvisor`)
are platform-level actions covered in the `gke-platform-security` skill.)*

**Run a Sandboxed Pod:** Add the following to your Pod spec (full deployable
example in `assets/gvisor-pod.yaml`):

```yaml
spec:
  runtimeClassName: gvisor
```

```bash
kubectl apply -f assets/gvisor-pod.yaml -n <namespace>
```

### 5. Pod Security Standards

Enforce security policies on namespaces using labels.

**Enforce Restricted Profile:**

```bash
kubectl label --overwrite ns <namespace> \
    pod-security.kubernetes.io/enforce=restricted \
    pod-security.kubernetes.io/enforce-version=latest
```

> [!NOTE] Using `latest` ensures you use the policies corresponding to the
> cluster's current version. You can pin it to a specific version (e.g.,
> `v1.30`) to lock down the namespace to policies of a specific release.

### 6. Secret Manager Integration (CSI Driver)

Mount secrets from Google Cloud Secret Manager directly as volumes in your pods.

**Prerequisites**: Secret Manager CSI driver must be enabled on the cluster.

**Templates** (edit the `# Replace ...` placeholders first):

-   `assets/secret-provider-class.yaml` — `SecretProviderClass` mapping a
    Secret Manager secret version to a mounted file.
-   `assets/secret-csi-pod.yaml` — Pod mounting the secret via the
    `secrets-store.csi.k8s.io` CSI volume driver.

```bash
kubectl apply -f assets/secret-provider-class.yaml -n <namespace>
kubectl apply -f assets/secret-csi-pod.yaml -n <namespace>
```

### 7. Enable Network Policy Logging

If using GKE Dataplane V2, you can log allowed and denied connections.

**Steps:**

1.  Configure the `NetworkLogging` custom resource (must be named `default`)
    using the template in `assets/network-logging.yaml`:

    ```bash
    kubectl apply -f assets/network-logging.yaml
    ```

This will log connection details to Cloud Logging cluster-wide. With
`delegate: false`, all matching connections are logged. Setting
`delegate: true` instead logs a connection **only** if the matching
NetworkPolicy is annotated with
`policy.network.gke.io/enable-logging: "true"` (allow) — use it to opt in
per policy rather than log cluster-wide.

## AI Workload Security

Pointers for securing inference endpoints and agents on GKE (see
[AI security best practices](https://docs.cloud.google.com/kubernetes-engine/security/ai-security-best-practices)):

-   **Model Armor + GKE Inference Gateway**: When exposing model inference
    endpoints, route traffic through GKE Inference Gateway with Model Armor
    integration for inline prompt/response inspection — detects prompt
    injection, sensitive data exposure, and harmful content. Use Model Armor
    logs and gateway metrics for threat detection (system prompt extraction,
    token/cost abuse) and incident response.
-   **GKE Agent Sandbox (GA)**: Run agents that execute generated code or call
    unverified third-party tools inside Agent Sandbox — gVisor-isolated
    `Sandbox`/`SandboxTemplate`/`SandboxClaim` primitives (a Kubernetes SIG
    Apps subproject) with support for default-deny NetworkPolicy. Prefer this
    over hand-rolled `runtimeClassName: gvisor` pods for agent code execution.
-   **AI bill of materials**: Use the open-source `k8s-aibom` tool
    (GoogleCloudPlatform on GitHub) to inventory models, datasets, and
    frameworks running in the cluster for supply chain visibility.
-   **Confidential GKE Nodes for accelerators**: Hardware memory encryption now
    extends to GPUs and TPUs (alongside AMD SEV-SNP / Intel TDX CPUs) — use
    for regulated or sensitive inference and to protect model weights in use.
    Does not protect against app-level exploits or node-level access.

## Best Practices

1.  **Least Privilege:** Always use Workload Identity with minimal IAM roles.
    Avoid using Node default service accounts.
2.  **Network Isolation:** Use Network Policies to restrict Pod-to-Pod
    communication. Enable Network Policy Logging for visibility.
3.  **Image Security:** Use Binary Authorization to ensure only trusted images
    are deployed.
4.  **Secret Management**: Use Secret Manager CSI driver instead of default
    Kubernetes secrets for sensitive data.
5.  **Pod Security**: Enforce `baseline` or `restricted` Pod Security Standards
    on all non-system namespaces.
6.  **Policy Enforcement**: Consider using **Policy Controller** (Gatekeeper) to
    enforce custom security and compliance policies across the cluster.

## Resources

-   [Workload Identity Federation for GKE](https://cloud.google.com/kubernetes-engine/docs/how-to/workload-identity)
-   [GKE Network Policies](https://cloud.google.com/kubernetes-engine/docs/how-to/network-policy)
-   [Pod Security Standards in GKE](https://cloud.google.com/kubernetes-engine/docs/how-to/pod-security-standards)
-   [Google Secret Manager CSI Driver](https://cloud.google.com/kubernetes-engine/docs/how-to/secret-manager)
-   [GKE Dataplane V2 Network Logging](https://cloud.google.com/kubernetes-engine/docs/how-to/network-policy-logging)
