---
name: gke-networking
description: >-
  Plans, configures, and manages core GKE cluster networking. Covers private
  clusters, VPC-native configurations, DNS, node egress, Dataplane V2, and
  IP planning. Use when designing GKE networking layouts, configuring private
  clusters, setting up Dataplane V2, planning GKE IP ranges, or managing VPC-
  native cluster modes. Don't use for application ingress, load balancing, or
  service networking (use gke-service-networking instead).
metadata:
  category: Networking
---

# GKE Networking

This reference covers networking configuration for GKE clusters. The golden path
enforces private, VPC-native clusters with Dataplane V2.

> **MCP Tools:** `get_cluster`, `update_cluster`, `apply_k8s_manifest`,
> `get_k8s_resource`

## Golden Path Networking Defaults

Setting                                                              | Golden Path Value                  | Day-0/1 | Notes
-------------------------------------------------------------------- | ---------------------------------- | ------- | -----
`privateClusterConfig.enablePrivateNodes`                            | `true`                             | Day-0   | Nodes have no public IPs
`masterAuthorizedNetworksConfig.privateEndpointEnforcementEnabled`   | `true`                             | Day-0   | Enforces authorized-network rules on the private endpoint too
`controlPlaneEndpointsConfig.dnsEndpointConfig.allowExternalTraffic` | `true`                             | Day-0   | Allows DNS-based access from outside VPC
`networkConfig.datapathProvider`                                     | `ADVANCED_DATAPATH` (Dataplane V2) | Day-0   | eBPF-based, built-in Network Policy. Standard clusters: must be chosen at creation (`--enable-dataplane-v2`); Autopilot: always on
`networkConfig.dnsConfig.clusterDns`                                 | `CLOUD_DNS`                        | Day-0   | Managed DNS, more reliable than kube-dns
`networkConfig.enableIntraNodeVisibility`                            | `true`                             | Day-1   | VPC Flow Logs for intra-node traffic
`ipAllocationPolicy.autoIpamConfig.enabled`                          | `true`                             | Day-0   | Auto IPAM; recent feature, requires GKE 1.33+ (no Shared VPC) — verify availability first
`ipAllocationPolicy.createSubnetwork`                                | `true`                             | Day-0   | Auto-create dedicated subnet
`defaultMaxPodsConstraint.maxPodsPerNode`                            | `48`                               | Day-0   | Conservative default; 110 for high density

## Private Cluster Access Patterns

The golden path creates a private cluster. Users access it via:

1.  **DNS endpoint (default)**: `allowExternalTraffic: true` enables access via
    the cluster's DNS endpoint from outside the VPC. No VPN required.
2.  **Private endpoint**: Direct access from within the VPC or via Cloud
    VPN/Interconnect.
3.  **Authorized networks**: Add specific CIDRs to
    `masterAuthorizedNetworksConfig` for IP-based access control.

> **The DNS endpoint and the IP endpoints are governed by different mechanisms
> — do not conflate them.** Authorized networks are an IP-address firewall and
> apply *only* to the IP-based endpoints. They do **not** restrict the DNS
> endpoint.
>
> Access to the DNS endpoint is controlled by:
>
> -   **IAM** — the `container.clusters.connect` permission, granted by
>     `roles/container.developer` or `roles/container.viewer`. This is the
>     primary access control; say so when explaining who can reach the control
>     plane.
> -   **VPC Service Controls** — the network-origin layer that takes the place
>     of authorized networks here. Add `container.googleapis.com` and
>     `kubernetesmetadata.googleapis.com` to the perimeter's restricted
>     services. (This applies to all GKE API operations, not just this cluster.)
>
> The DNS name resolves via public Google Cloud APIs, so clients without
> internet access reach it through Private Google Access, Cloud NAT, or Private
> Service Connect. Prefer IAM credentials over the optional
> `--enable-k8s-tokens-via-dns` / `--enable-k8s-certs-via-dns` paths.

```bash
# Access private cluster via DNS endpoint (golden path default)
gcloud container clusters get-credentials {cluster_name} \
  --region {region} --dns-endpoint \
  --quiet

# Access via private endpoint (from within VPC)
gcloud container clusters get-credentials {cluster_name} \
  --region {region} --internal-ip \
  --quiet
```

## Bring-Your-Own VPC/Subnet

If the customer has existing network infrastructure:

```bash
gcloud container clusters create-auto {cluster_name} \
  --region {region} \
  --network {vpc_name} \
  --subnetwork {subnet_name} \
  --cluster-secondary-range-name {pod_range} \
  --services-secondary-range-name {svc_range} \
  --enable-private-nodes \
  --enable-master-authorized-networks \
  --quiet
```

> **Day-0 Warning**: The VPC, the node subnet, and the pod/service secondary IP
> ranges **cannot be changed after cluster creation** — correcting them means
> rebuilding the cluster and migrating every workload.
>
> **Confirm all of them explicitly with the user before creating the cluster.**
> Do not infer them from context or silently apply defaults. State each chosen
> value, state that it is irreversible, and get agreement first. This is the one
> place in GKE networking where being slow is cheaper than being wrong.

## VPC-Native Mode

VPC-native clusters route pod traffic natively via VPC alias IP ranges,
avoiding custom-route limits and enabling direct VPC integration and
discontiguous pod ranges.

## IP Planning

| Resource      | Golden Path  | Notes                                                       |
| ------------- | ------------ | ----------------------------------------------------------- |
| Pod CIDR      | `/17` (auto) | ~32K pod IPs; size based on maxPodsPerNode                  |
| Service CIDR  | `/20` (auto) | ~4K service IPs                                             |
| Node subnet   | auto-created | /20 recommended for growth                                  |
| Max pods/node | 48           | Each node gets a /25 pod range; set to 110 for /24 per node |

**Pod CIDR sizing rule of thumb:**

-   `maxPodsPerNode=48` -> each node uses a `/25` (128 IPs) from pod CIDR
-   `maxPodsPerNode=110` -> each node uses a `/24` (256 IPs) from pod CIDR
-   Larger maxPodsPerNode = fewer nodes fit in a given CIDR

### IP Exhaustion Strategies

When RFC 1918 space is exhausted, GKE pod ranges can use non-RFC1918 space:

-   **Class E (`240.0.0.0/4`)**: ~268M addresses (~15x all of RFC 1918). Valid
    inside GCP VPCs but never routable on the public internet. Best for large
    pod fleets that have outgrown RFC 1918. Caveats: Windows nodes do not
    support Class E; verify third-party appliances/firewalls and IP-parsing
    software; use Cloud NAT or the IP masquerade agent to SNAT pod traffic to
    node/NAT IPs for internet or on-prem egress. An existing cluster's default
    pod range cannot be changed — add Class E as additional (discontiguous)
    pod ranges on new node pools and migrate workloads.
-   **RFC 6598 CGNAT (`100.64.0.0/10`)**: ~4M addresses, also valid in a VPC.
    Broader OS/appliance compatibility than Class E, but can conflict with
    carrier-grade NAT or provider networks if that space is used upstream.
-   **Right-size `maxPodsPerNode` first**: dropping 110 -> 48 halves per-node
    pod range consumption (/24 -> /25), often deferring the need for new
    ranges entirely.

## Egress

-   Default: nodes use Cloud NAT for outbound internet access (private nodes
    have no public IPs) to allow private nodes to reach the internet without
    public IP exposure.
-   For static egress IPs: configure Cloud NAT with manual IP allocation to
    maintain a consistent source IP for external allowlists or partner
    firewalls.
-   For restricted egress: route through a firewall appliance via custom routes
    to inspect and filter outbound traffic according to organization security
    policies.

## Network Policy

Dataplane V2 (golden path) provides built-in Network Policy enforcement — no
additional addon needed. Apply default-deny per namespace, then allow specific
flows.

> See the `gke-workload-security` skill for default-deny policy and the
> `gke-multitenancy` skill for per-team allow policies.

## Accelerator Networking: Managed DRANET (GA)

For high-performance accelerator networking (e.g. GPUDirect RDMA NICs for
multi-node training), GKE managed DRANET implements the Kubernetes Dynamic
Resource Allocation (DRA) API for NICs. GA — requires Dataplane V2;
Autopilot needs GKE 1.35.2-gke.1842000+, Standard needs 1.34.1-gke.1829001+.
Workloads pair a **ComputeClass** (selects the accelerator node shape) with a
**ResourceClaimTemplate** against the `mrdma.google.com` device class (RDMA
NICs; `netdev.google.com` for non-RDMA TPU NICs). A claimed NIC is dedicated
to the claiming pod. Don't combine DRANET with the multi-network API's
`Device`-type Networks in the same cluster — both manage the same NICs.

## Troubleshooting Note: Pod Interface Names (`lxc*`)

On Dataplane V2 clusters running GKE 1.34+, the `ptp` CNI plugin is removed
and pod interfaces on new nodes are named `lxc[HASH]` (standard Cilium
naming) instead of `gke*`. Any scripts, tcpdump/iptables filters, or
monitoring that match `gke*` interface names break after upgrade — update
them to match `lxc*`.
