# AI Reviewer Feedback Analysis & Action Plan across 22 GKE CLs

## Overview
Across all **22 CLs**, the AI reviewer (`corpagent-eng-romainbeaumont` / Skills Review Agent) left a total of **117 inline comments**.

The feedback falls into 3 clear, consistent patterns:

1. **"Knowledge Quiz" / Conceptual Recall vs. Task-Oriented Evals (~35% of comments)**:
   - *Reviewer Feedback*: Prompts that ask direct questions (e.g. *"What is the exact annotation for...?"*, *"Which GKE skill covers...?"*, *"Explain why X is better than Y"*, *"What are the golden path recommendations...?"*) test memorization rather than functional capability.
   - *Reviewer Recommendation*: Reframe each prompt into an actionable task (e.g. *"Write the Gateway manifest attaching certificate map..."*, *"Configure the Pod volume using projected tokens..."*, *"Given an insecure deployment, apply the hardened securityContext..."*).

2. **Domain Boundary / Out-of-Scope Bleed (~20% of comments)**:
   - *Reviewer Feedback*: Certain evals test features outside the skill's specific domain (e.g., testing cluster-level Shielded Nodes or Binary Authorization in `gke-workload-security` instead of `gke-platform-security`, or asking routing quiz questions about other skills).
   - *Reviewer Recommendation*: Replace out-of-domain prompts with in-scope tasks (e.g., in `gke-workload-security`, test NetworkPolicy egress DNS, SecretProviderClass env var syncing, or PodSecurity restricted profiles).

3. **SKILL.md Structure & Minor Clarifications (~15% of comments)**:
   - *Reviewer Feedback*: Formatting suggestions on markdown headers, clarifying deprecation notes, or ensuring negative constraints are framed as practical guidance rather than pure prohibitions.

---

## CL by CL Review Summary

| # | Skill | Critique CL | Total Comments | Primary Themes |
| :-: | :--- | :---: | :---: | :--- |
| 1 | `gke-platform-security` | [CL 966703560](https://critique.corp.google.com/cl/966703560) | 8 | Reframe 4 quiz cases (`GKE_METADATA` mode, Service Agent protection, Skill boundary quiz, Auditor viewer role) into practical configuration tasks. |
| 2 | `gke-storage` | [CL 966703592](https://critique.corp.google.com/cl/966703592) | 6 | Reframe storageclass selection and gotcha recall questions into manifest authoring tasks (e.g. `gcsfuse` vs `filestore`). |
| 3 | `gke-app-onboarding` | [CL 966703612](https://critique.corp.google.com/cl/966703612) | 5 | Reframe conceptual onboarding questions into deployment templating and probe configuration tasks. |
| 4 | `gke-backup-dr` | [CL 966703569](https://critique.corp.google.com/cl/966703569) | 4 | Reframe BackupPlan and restore gotchas into explicit `BackupPlan` / `RestorePlan` CRD authoring. |
| 5 | `gke-cluster-creation` | [CL 966703596](https://critique.corp.google.com/cl/966703596) | 7 | Reframe VPC-native / Dataplane V2 flag recall into `gcloud container clusters create` command authoring tasks. |
| 6 | `gke-inference` | [CL 966703577](https://critique.corp.google.com/cl/966703577) | 3 | Reframe GPU/TPU accelerator questions into `ComputeClass` and `InferencePool` manifest tasks. |
| 7 | `gke-reliability` | [CL 966703575](https://critique.corp.google.com/cl/966703575) | 3 | Reframe PDB and multi-zone gotcha questions into HA deployment manifest tasks. |
| 8 | `gke-workload-scaling` | [CL 966703565](https://critique.corp.google.com/cl/966703565) | 9 | Reframe HPA/VPA interaction quizzes into explicit `HorizontalPodAutoscaler` and `VerticalPodAutoscaler` manifest tasks. |
| 9 | `gke-workload-security` | [CL 966703561](https://critique.corp.google.com/cl/966703561) | 7 | **Resolved**: Refined to 100% task-oriented workload security manifests (DNS egress, projected tokens, SecretProviderClass sync, hardened securityContext). |
| 10 | `gke-networking` | [CL 966703601](https://critique.corp.google.com/cl/966703601) | 10 | Reframe IP exhaustion and subnet calculation questions into VPC CIDR allocation and NEG routing tasks. |
| 11 | `gke-basics` | [CL 966703576](https://critique.corp.google.com/cl/966703576) | 5 | Reframe basic K8s vs GKE concept quizzes into `kubectl` / `gcloud` operational tasks. |
| 12 | `gke-batch-hpc` | [CL 966703570](https://critique.corp.google.com/cl/966703570) | 6 | Reframe Kueue / JobSet concept quizzes into `JobSet` / `LocalQueue` CRD tasks. |
| 13 | `gke-cluster-autoscaler` | [CL 966703588](https://critique.corp.google.com/cl/966703588) | 4 | Reframe autoscaler profile questions into explicit cluster autoscaler config tasks. |
| 14 | `gke-compute-classes` | [CL 966703562](https://critique.corp.google.com/cl/966703562) | 4 | Reframe Autopilot vs Standard compute class questions into `ComputeClass` CRD tasks. |
| 15 | `gke-cost-analysis` | [CL 966703593](https://critique.corp.google.com/cl/966703593) | 5 | Reframe BigQuery billing export questions into SQL query authoring and cost allocation tasks. |
| 16 | `gke-cost-optimization` | [CL 966703590](https://critique.corp.google.com/cl/966703590) | 3 | Reframe Spot VM / VPA recommendation quizzes into workload optimization manifests. |
| 17 | `gke-golden-path` | [CL 966703587](https://critique.corp.google.com/cl/966703587) | 3 | Reframe architectural summary quizzes into multi-resource golden path blueprint authoring tasks. |
| 18 | `gke-multitenancy` | [CL 966703573](https://critique.corp.google.com/cl/966703573) | 8 | Reframe namespace isolation quizzes into `ResourceQuota`, `LimitRange`, and `RoleBinding` tasks. |
| 19 | `gke-observability` | [CL 966703572](https://critique.corp.google.com/cl/966703572) | 5 | Reframe GMP / Cloud Logging quizzes into `PodMonitoring` and structured logging tasks. |
| 20 | `gke-productionize` | [CL 966703602](https://critique.corp.google.com/cl/966703602) | 3 | Reframe review rubric questions into production readiness assessment runbook tasks. |
| 21 | `gke-service-networking` | [CL 966703582](https://critique.corp.google.com/cl/966703582) | 6 | Reframe annotation recall quizzes (`networking.gke.io/certmap`) into `Gateway` + `HTTPRoute` manifest tasks. |
| 22 | `gke-upgrades` | [CL 966703563](https://critique.corp.google.com/cl/966703563) | 3 | Reframe maintenance exclusion limit quizzes into `gcloud` maintenance exclusion command tasks. |

---

## Action Plan for Addressing Review Comments
1. **Preserve All Original Baseline Evals**: Ensure every skill keeps its original evaluation cases intact (which we have already done across all 22).
2. **Systematically Reframe Quiz-Style Cases into Task Scenarios**:
   - Change *"What is X?"* or *"Which flag enables Y?"* into *"Write the manifest / command to configure X..."*
   - Change *"Which GKE skill covers Z?"* into *"Given requirement Z, provide the implementation or delegate to the appropriate skill..."*
3. **Execute Ablation Benchmarks (`evalin run`)**: Verify candidate pass rate remains >90% on each updated suite.
4. **Update CLs in Critique**: Push updated `EVAL.txtpb` and updated `EVALIN_REPORT` tags to Critique.
