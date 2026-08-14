---
name: gke-service-networking
metadata:
  category: Networking
description: >-
  Configures GKE edge networking, traffic routing, load balancing, and private
  service endpoints. Use when configuring Gateway API manifests, standard
  Ingress, Cloud Armor WAF security policies, Container-Native Load Balancing
  (NEGs), Private Service Connect (PSC), or Google-managed SSL certificates on
  GKE. Don't use for core cluster IP planning, Dataplane V2 network policies, or
  node NAT egress (use gke-networking instead).
metadata:
  category: Networking
---

# GKE Service Networking Skill

This skill provides workflows for exposing applications running on GKE securely
to the internet or internal networks.

Deployable manifest templates live in `assets/` — edit the
`# Replace ...` placeholders before applying.

## Workflows

### 1. Configure Gateway API (Recommended)

The Gateway API is the modern way to manage routing in Kubernetes.

**Prerequisites**: Gateway API must be enabled on the cluster (enabled by
default on new clusters running GKE 1.26+; on older supported versions enable
it with `--gateway-api=standard`).

**Templates:**

-   `assets/gateway.yaml` — external Gateway using the
    `gke-l7-global-external-managed` GatewayClass with an HTTP listener.
-   `assets/httproute.yaml` — HTTPRoute attaching to the Gateway via
    `parentRefs` and routing a path prefix to a Service `backendRef`.

```bash
kubectl apply -f assets/gateway.yaml
kubectl apply -f assets/httproute.yaml
```

### 2. Configure Standard GKE Ingress

Use standard Ingress for simpler use cases or legacy setups.

**Template:** `assets/ingress.yaml` — GCE Ingress
(`kubernetes.io/ingress.class: "gce"` annotation) routing to a Service.

### 3. Secure with Cloud Armor

Cloud Armor provides WAF and DDoS protection.

1.  Create a Security Policy in Cloud Armor:

    ```bash
    gcloud compute security-policies create {security_policy_name} \
      --description "WAF policy for {app_name}"

    # Example rule: block an abusive IP range
    gcloud compute security-policies rules create 1000 \
      --security-policy {security_policy_name} \
      --action deny-403 \
      --src-ip-ranges "203.0.113.0/24" \
      --description "Block abusive range"
    ```

2.  Reference it in a `BackendConfig`: `assets/backendconfig.yaml` (sets
    `spec.securityPolicy.name`).

3.  Associate the `BackendConfig` with your `Service` via annotations:

    ```yaml
    # In your Kubernetes Service manifest metadata.annotations:
    cloud.google.com/backend-config: '{"default": "{backend_config_name}"}'
    # Or for specific port mappings:
    cloud.google.com/backend-config: '{"ports": {"80": "{backend_config_name}"}}'
    ```

### 4. Configure Google-Managed SSL Certificates

Automatically provision and renew SSL certificates.

**Legacy Ingress approach:** apply `assets/managed-certificate.yaml`
(a `ManagedCertificate` listing your domains), then reference it in the
Ingress annotations:

```yaml
networking.gke.io/managed-certificates: {certificate_name}
```

**Gateway API approach:** for standard Certificate Manager integration,
create a `CertificateMap` and reference it in the Gateway metadata
annotations:

```yaml
networking.gke.io/certmap: {certificate_map_name}
```

Alternatively, reference a Kubernetes Secret in the HTTPS listener's
`tls.certificateRefs`. Both variants are in `assets/gateway-https.yaml`.

### 5. Enable Container-Native Load Balancing (Recommended)

Container-native load balancing allows load balancers to target Kubernetes Pods
directly, rather than targeting nodes. This improves latency and distribution.

**Prerequisites**: Cluster must be VPC-native.

**How it works**:

-   For GKE Ingress and Gateway API, container-native load balancing is enabled
    by default via Network Endpoint Groups (NEGs).
-   To verify or explicitly enable it for a Service, use the annotation:

    ```yaml
    # In your Kubernetes Service manifest metadata.annotations:
    cloud.google.com/neg: '{"ingress": true}'
    ```

### 6. Configure Private Service Connect (PSC)

Private Service Connect allows you to expose services in one VPC to consumers in
another VPC securely, without VPC peering.

**Prerequisite**: The backing Service must be an internal passthrough Network
Load Balancer — i.e. `type: LoadBalancer` with the
`networking.gke.io/load-balancer-type: "Internal"` annotation. The
`ServiceAttachment` requires this; a ClusterIP or external LoadBalancer
Service will not work.

**Steps:**

1.  Create an internal LoadBalancer Service for your workload.
2.  Create a `ServiceAttachment` referencing that Service:
    `assets/service-attachment.yaml` (sets `connectionPreference`, the PSC
    NAT subnet, and the Service `resourceRef`).
3.  Share the `ServiceAttachment` URI with consumers to create a PSC endpoint
    in their VPC.

## Gotchas

1.  **Certificate Manager API must be enabled** for the
    `networking.gke.io/certmap` annotation to work
    (`gcloud services enable certificatemanager.googleapis.com`); without it
    the Gateway fails to provision the certificate map.
2.  **Regional Gateway classes need a proxy-only subnet**: classes like
    `gke-l7-regional-external-managed` and `gke-l7-rilb` require a subnet with
    `--purpose=REGIONAL_MANAGED_PROXY` in the region; the Gateway stays
    unprogrammed without it.
3.  **ManagedCertificate provisioning depends on DNS**: the certificate stays
    in `Provisioning` until the domain's A/AAAA records point at the load
    balancer IP, and can take 15-60 minutes after DNS is correct.
