---
name: gke-inference
description: >-
  Deploys and optimizes AI/ML inference workloads on GKE, using GPUs, TPUs, and
  model servers. Use when deploying GKE inference servers, configuring GKE GPU
  resources for inference, or deploying LLMs on GKE. Don't use for generic
  batch jobs or HPC task queues (use gke-batch-hpc instead).
metadata:
  category: Containers
---

# GKE AI/ML Inference

This reference covers deploying AI/ML inference workloads on GKE using Google's
Inference Quickstart (GIQ) and best practices for LLM serving.

> **MCP Tools:** `apply_k8s_manifest`, `get_k8s_resource`, `get_k8s_logs`,
> `get_k8s_rollout_status`, `describe_k8s_resource`, `list_k8s_events`.
> **CLI-only:** `gcloud container ai profiles *`

Deployable manifest templates live in `assets/` — edit the
`# Replace ...` placeholders before applying.

## When to Use

-   Deploy an AI model (Llama, Gemma, Mistral, etc.) to GKE
-   Generate optimized Kubernetes manifests for inference
-   Select GPU/TPU accelerators for model serving
-   Configure autoscaling for LLM inference

## Prerequisites

-   A golden path GKE Autopilot cluster (GPU workloads are supported via
    ComputeClasses and NAP)
-   `gcloud` CLI authenticated
-   Sufficient GPU/TPU quota in the target region

## Workflow

### 1. Discovery: Find Models and Hardware

```bash
# List all supported models
gcloud container ai profiles models list --quiet

# Find valid accelerator/server combinations for a model
gcloud container ai profiles list --model=<MODEL_NAME> --quiet

# Example: what can run Gemma 2 9B?
gcloud container ai profiles list --model=gemma-2-9b-it --quiet
```

### 2. Generate Manifest

```bash
gcloud container ai profiles manifests create \
  --model=<MODEL_NAME> \
  --model-server=<SERVER> \
  --accelerator-type=<ACCELERATOR> \
  --target-ntpot-milliseconds=<NTPOT> --quiet > inference.yaml
```

**Parameters:**

-   `--model`: Model ID (e.g., `gemma-2-9b-it`, `llama-3-8b`)
-   `--model-server`: Inference server (`vllm`, `tgi`, `triton`, `tensorrt-llm`)
-   `--accelerator-type`: GPU/TPU type (`nvidia-l4`, `nvidia-tesla-a100`,
    `nvidia-h100-80gb`)
-   `--target-ntpot-milliseconds`: Target Normalized Time Per Output Token
    (optional, for latency optimization)

**Example:**

```bash
gcloud container ai profiles manifests create \
  --model=gemma-2-9b-it \
  --model-server=vllm \
  --accelerator-type=nvidia-l4 \
  --target-ntpot-milliseconds=50 --quiet > inference.yaml
```

### 3. Cost Guardrail: Verify Quota and Confirm

Before deploying, check quota and confirm cost with the user:

```bash
# Check accelerator quota in the target region
gcloud compute regions describe <REGION> --flatten="quotas" \
  --format="table(quotas.metric,quotas.usage,quotas.limit)" | grep -i gpu
```

-   State the cost class of the chosen accelerator (see the table below): L4
    is low-cost; A100 is high; H100/H200 and large TPU slices are the most
    expensive tiers.
-   **Get explicit user confirmation before provisioning H100/TPU-class
    capacity** — these can cost tens of dollars per accelerator-hour.
-   Tear down when done so idle accelerators stop billing:

```bash
kubectl delete -f inference.yaml   # Autopilot reclaims the GPU nodes
```

### 4. Review and Deploy

```bash
# Review for placeholders (HF tokens, PVCs)
cat inference.yaml

# Deploy
kubectl apply -f inference.yaml

# Monitor
kubectl get pods -w
kubectl logs -f <POD_NAME>
```

> Some models require Hugging Face tokens. Create a Kubernetes Secret and
> reference it in the manifest.

## GPU ComputeClass for Inference

For Autopilot clusters, create a ComputeClass to target GPU nodes:
`assets/computeclass-l4.yaml` (G2 machine family with one `nvidia-l4` GPU
per node). Workloads select it with a nodeSelector:

```yaml
nodeSelector:
  cloud.google.com/compute-class: l4-inference
```

## Accelerator Selection Guide

| Accelerator              | Best For                                    | Memory      | Relative Cost |
| ------------------------ | ------------------------------------------- | ----------- | ------------- |
| NVIDIA T4                | Budget inference, lightweight legacy models | 16 GB       | Lowest        |
| NVIDIA L4 (G2)           | Small-medium model inference, video         | 24 GB       | Low           |
| NVIDIA RTX PRO 6000 (G4) | Multimodal AI, high-fidelity 3D             | 96 GB       | Medium        |
| Cloud TPU v5e            | Cost-effective transformer inference        | Varies      | Medium        |
| Cloud TPU v6e (Trillium) | High-efficiency serving                     | 32 GB/chip  | Medium-High   |
| Cloud TPU v7x (Ironwood) | Ultra-scale inference & agentic workflows   | 192 GB/chip | High          |
| NVIDIA A100              | Large model inference, enterprise ML        | 40/80 GB    | High          |
| NVIDIA H100 / H200       | High-end, high-throughput LLM serving       | 80/141 GB   | Highest       |

> Training-focused hardware (TPU v5p, H100/B200/GB200 training clusters) is
> covered in the `gke-batch-hpc` skill.

## Autoscaling LLM Inference

### GPU-based autoscaling

Scale on DCGM GPU utilization exported to Managed Prometheus.
**Prerequisites**: DCGM metrics enabled (golden path default) and the Custom
Metrics Stackdriver Adapter installed in the cluster — the HPA cannot see
Prometheus metrics without this pipeline.

Template: `assets/hpa-gpu-dcgm.yaml` — HPA scaling a model server Deployment
on the external metric:

```yaml
name: prometheus.googleapis.com|DCGM_FI_DEV_GPU_UTIL|gauge
```

For latency-sensitive LLM serving, model server metrics are often better
signals than GPU utilization — e.g. scale on vLLM's
`vllm:num_requests_waiting` (queue depth) exported via Managed Prometheus,
using the same external-metric form
(`prometheus.googleapis.com|vllm:num_requests_waiting|gauge`).

### Best practices for inference autoscaling

1.  **Use DCGM metrics**: Golden path enables DCGM monitoring for GPU
    utilization metrics
2.  **Set appropriate minReplicas**: At least 1 for always-on serving; 0 for
    batch/on-demand
3.  **Tune scale-down delay**: LLM model loading is slow; use longer
    stabilization windows
4.  **Consider queue depth**: Scale on pending requests rather than pure GPU
    utilization for latency-sensitive workloads

## GKE Inference Gateway

For multi-replica or multi-model LLM serving, prefer GKE Inference Gateway
over a plain Service + HPA. It extends the Gateway API with inference-aware
routing:

-   **InferencePool**: a Gateway API extension resource that groups model
    server pods as a routable backend (replaces the plain Service backendRef).
-   **Model-aware load balancing**: routes each request based on live model
    server metrics — request queue depth and KV-cache utilization — instead of
    round-robin, which cuts tail latency when request costs vary (long vs.
    short prompts).
-   **Model-based routing and priority**: route by model name, serve multiple
    LoRA adapters from shared base-model pods, and prioritize
    latency-critical traffic over batch traffic.

Template: `assets/inferencepool.yaml` — InferencePool selecting the model
server pods on their serving port.

Reference the InferencePool from an HTTPRoute `backendRefs` on a GKE Gateway.
Plain Service + HPA remains fine for a single small model with uniform
request sizes. GKE Inference Quickstart manifests can include InferencePool
and routing objects — review the generated YAML before deploying.

## Optimization Tips

-   **Quantization**: Use quantized models (GPTQ, AWQ) to reduce GPU memory and
    increase throughput
-   **Batching**: Configure model server batch size for throughput vs latency
    trade-off
-   **Tensor parallelism**: Split large models across multiple GPUs within a
    node
-   **KV cache optimization**: Tune `--gpu-memory-utilization` in vLLM for KV
    cache allocation

## Troubleshooting

| Issue                                 | Cause                             | Fix                                                        |
| ------------------------------------- | --------------------------------- | ---------------------------------------------------------- |
| Invalid model/accelerator combination | Unsupported tuple                 | Re-run `gcloud container ai profiles list --model=<MODEL>` |
| GPU quota exceeded                    | Regional quota limit              | Request quota increase or try a different region           |
| OOM on GPU                            | Model too large for accelerator   | Use larger GPU, enable quantization, or tensor parallelism |
| Slow cold start                       | Large model loading from registry | Use local SSD for model caching; pre-pull images           |
