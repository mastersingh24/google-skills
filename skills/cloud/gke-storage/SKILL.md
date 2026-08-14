---
name: gke-storage
description: >-
  Manages GKE storage, including PVCs, PersistentVolumes, Filestore, and GCS
  FUSE. Use when configuring GKE storage, creating PVCs, or setting up GCS FUSE
  on GKE. Don't use for database administration or replication strategies
  outside volume provisioning context.
metadata:
  category: Storage
---

# GKE Storage

This reference covers storage configuration for GKE clusters including
persistent disks, file storage, and cloud storage integration.

> **MCP Tools:** `apply_k8s_manifest`, `get_k8s_resource`,
> `describe_k8s_resource`, `patch_k8s_resource`, `get_cluster`

Deployable manifest templates live in `assets/` — edit the
`# Replace ...` placeholders before applying.

## Golden Path Storage Defaults

The golden path Autopilot config enables these CSI drivers:

| Driver                             | Golden Path       | Access Mode                  | Use Case                                          |
| ---------------------------------- | ----------------- | ---------------------------- | ------------------------------------------------- |
| Compute Engine Persistent Disk CSI | Enabled (default) | ReadWriteOnce                | Block storage for databases, single-pod workloads |
| Google Cloud Filestore CSI         | Enabled           | ReadWriteMany                | Shared NFS for multi-pod access                   |
| Cloud Storage FUSE CSI             | Enabled           | ReadWriteMany / ReadOnlyMany | Mount GCS buckets as volumes                      |
| Parallelstore CSI                  | Enabled           | ReadWriteMany                | High-performance parallel file system             |
| Boot disk type                     | `pd-balanced`     | N/A                          | Node boot disks                                   |

> **Parallelstore**: use for AI/ML scratch space and high-throughput training
> data that needs a parallel file system. Google Cloud Managed Lustre is the
> successor direction for new high-performance file workloads — check current
> availability before defaulting to Parallelstore.

## StorageClasses

### Default StorageClasses

GKE provides built-in StorageClasses:

StorageClass        | Disk Type             | Use Case
------------------- | --------------------- | ------------------------------
`standard-rwo`      | `pd-balanced`         | General purpose (default)
`premium-rwo`       | `pd-ssd`              | High IOPS, databases
`standard` (legacy) | `pd-standard`         | Cost-optimized, low IOPS
`standard-rwx`      | Filestore (Basic HDD) | Shared NFS
`premium-rwx`       | Filestore (Basic SSD) | Shared NFS, higher performance

### Custom StorageClass

Template: `assets/storageclass-regional-ssd.yaml` — `pd-ssd` with
`replication-type: regional-pd` (replicates across 2 zones),
`WaitForFirstConsumer` binding, and `allowVolumeExpansion: true`.

### Hyperdisk (4th-generation machine series)

Fourth-generation machine series (C4, C4A, C4D, N4, and newer) do **not**
support `pd-*` Persistent Disks — they require Hyperdisk. On these nodes,
GKE's default StorageClasses provision `hyperdisk-balanced` volumes instead of
Persistent Disk. For explicit control, create a StorageClass with
`type: hyperdisk-balanced` (or `hyperdisk-throughput` / `hyperdisk-extreme`
for throughput- or IOPS-bound workloads). For read-heavy access to model
weights from many pods, use **Hyperdisk ML** (`type: hyperdisk-ml`), which
supports high-throughput ReadOnlyMany attachment across many nodes.

## PersistentVolumeClaims

-   **Block storage (ReadWriteOnce)**: `assets/pvc-block-rwo.yaml` — PVC
    against `premium-rwo` (or `standard-rwo`).
-   **Shared file storage (ReadWriteMany via Filestore)**:
    `assets/pvc-filestore-rwx.yaml` — PVC against `standard-rwx`; Filestore
    minimum is 1 TiB for Basic tier.

> **Cost**: Because of the 1 TiB minimum, even a small RWX PVC provisions (and
> bills for) a full 1 TiB Filestore instance. Confirm the user is aware of the
> cost before creating Filestore-backed PVCs.

## GCS Bucket Mount (Cloud Storage FUSE)

Mount a GCS bucket as a volume without a PVC:
`assets/pod-gcsfuse.yaml` — Pod using the `gcsfuse.csi.storage.gke.io` CSI
ephemeral volume. The pod annotation is required to inject the FUSE sidecar:

```yaml
# In the Pod metadata.annotations:
gke-gcsfuse/volumes: "true"
```

> Requires Workload Identity for the pod's service account to have
> `storage.objectViewer` on the bucket.

### GCS FUSE Profiles (GA, GKE 1.35.1-gke.1616000+)

On clusters running GKE 1.35.1-gke.1616000 or later with the Cloud Storage
FUSE CSI driver enabled, GKE pre-installs three profile StorageClasses that
replace ~10 manual mount/cache tuning flags:

StorageClass              | Optimized For
------------------------- | --------------------------------------------------
`gcsfusecsi-training`     | High-throughput reads to keep GPUs/TPUs fed
`gcsfusecsi-serving`      | Model loading/inference; auto-enables Rapid Cache (Anywhere Cache)
`gcsfusecsi-checkpointing`| Fast, reliable writes of large checkpoint files

When a pod using a profile deploys, GKE scans the bucket (size/object count)
and the node shape (RAM, Local SSD, accelerator type), then auto-tunes cache
sizes and media — no manual `metadata-cache`/`file-cache` mount options or
cache volumes needed. Reference the profile as `storageClassName` on a
PV/PVC and consume it with the `gke-gcsfuse/volumes: "true"` annotation.

Verify the profiles are installed:

```bash
kubectl get sc -l gke-gcsfuse/profile=true
```

## Volume Expansion

If `allowVolumeExpansion: true` is set on the StorageClass, resize by updating
the PVC:

```bash
# kubectl
kubectl patch pvc <PVC_NAME> -p '{"spec":{"resources":{"requests":{"storage":"200Gi"}}}}'
```

```
# MCP (preferred)
patch_k8s_resource(parent="...", resourceType="persistentvolumeclaim", name="<PVC_NAME>",
  patch='{"spec":{"resources":{"requests":{"storage":"200Gi"}}}}')
```

Kubernetes automatically resizes the filesystem.

## Best Practices

1.  **Always enable volume expansion**: Set `allowVolumeExpansion: true` on all
    StorageClasses
2.  **Use regional PDs for production**: `replication-type: regional-pd`
    replicates across 2 zones for HA
3.  **Use `WaitForFirstConsumer`**: Ensures the PV is provisioned in the same
    zone as the pod
4.  **Choose the right disk type**: `pd-ssd` for databases, `pd-balanced`
    (golden path default, provisioned by `standard-rwo`) for general use,
    `pd-standard` (legacy `standard` class) only for cost-tolerant cold
    storage; Hyperdisk on 4th-gen machine series
5.  **Use Filestore for shared access**: When multiple pods need to read/write
    the same files
6.  **Use GCS FUSE for data pipelines**: Mount buckets directly for ML training
    data, logs, etc.; prefer the GCS FUSE profile StorageClasses for AI/ML
    workloads on supported versions
7.  **Back up PVCs**: Use Backup for GKE (see the `gke-backup-dr` skill) to
    protect persistent data
