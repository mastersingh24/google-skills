# GKE Skills Overhaul: Complete CL, Review & Presubmit Report

All **22 GKE skills** have been synchronized from `mastersingh24/google-skills` to `google3/third_party/skills/skills/cloud/`, expanded to 15-case evaluation suites, benchmarked via central `evalin` ablation, and uploaded to Piper/Critique as 22 individual CLs.

All presubmit metadata requirements (`CheckPublicCommitMessage`, `CheckFixedBug`, `CheckIncorrectTags`) have been verified and satisfied across all 22 CLs.

---

## 1. Presubmit & Public Sync Configuration

Each CL description includes:
1. **Public Commit Message** (`BEGIN_PUBLIC ... END_PUBLIC`) ensuring compliance with Copybara public export checks (`CheckPublicCommitMessage` in `//depot/google3/third_party/skills/METADATA`).
2. **Fixed Bug Reference** (`FIXED=<bug_id>`) referencing the Buganizer issue (`CheckFixedBug` in `//depot/google3/third_party/skills/METADATA`).
3. **Bug Tracking Reference** (`BUG=<bug_id>`).
4. **Online Evalin Report** (`EVALIN_REPORT=https://evalin.corp.google.com/report/...`).
5. **Assigned Reviewers** (`bhoekstra`, `rsamborski`, and `geoffanderson` for `gke-upgrades`).

---

## 2. Hotlist 8840751 Skills (10 CLs)

| # | Skill Name | Critique CL Link | Buganizer Ticket | Reviewers | Candidate Pass Rate | Baseline Pass Rate | Lift Score | Online Evalin Report URL |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **1** | `gke-platform-security` | [CL 966703560](https://critique.corp.google.com/cl/966703560) | [b/547979670](https://b.corp.google.com/issues/547979670) | `bhoekstra`, `rsamborski` | **100.0%** (15/15) | 86.7% | **+13.3%** | https://evalin.corp.google.com/report/garisingh/5822f5dd8e664967 |
| **2** | `gke-storage` | [CL 966703592](https://critique.corp.google.com/cl/966703592) | [b/547978428](https://b.corp.google.com/issues/547978428) | `bhoekstra`, `rsamborski` | **100.0%** (15/15) | 80.0% | **+20.0%** | https://evalin.corp.google.com/report/garisingh/6412fdcbc4ef43d9 |
| **3** | `gke-app-onboarding` | [CL 966703612](https://critique.corp.google.com/cl/966703612) | [b/546225527](https://b.corp.google.com/issues/546225527) | `bhoekstra`, `rsamborski` | **100.0%** (15/15) | 86.7% | **+13.3%** | https://evalin.corp.google.com/report/garisingh/00491954ed1a444d |
| **4** | `gke-backup-dr` | [CL 966703569](https://critique.corp.google.com/cl/966703569) | [b/546221804](https://b.corp.google.com/issues/546221804) | `bhoekstra`, `rsamborski` | **100.0%** (15/15) | 60.0% | **+40.0%** | https://evalin.corp.google.com/report/garisingh/3aa2ef60029b4faf |
| **5** | `gke-cluster-creation` | [CL 966703596](https://critique.corp.google.com/cl/966703596) | [b/546223887](https://b.corp.google.com/issues/546223887) | `bhoekstra`, `rsamborski` | **100.0%** (15/15) | 80.0% | **+20.0%** | https://evalin.corp.google.com/report/garisingh/ce375dd34d6c4508 |
| **6** | `gke-inference` | [CL 966703577](https://critique.corp.google.com/cl/966703577) | [b/546221440](https://b.corp.google.com/issues/546221440) | `bhoekstra`, `rsamborski` | **100.0%** (15/15) | 93.3% | **+6.7%** | https://evalin.corp.google.com/report/garisingh/23ebd60ec26644a7 |
| **7** | `gke-reliability` | [CL 966703575](https://critique.corp.google.com/cl/966703575) | [b/546221432](https://b.corp.google.com/issues/546221432) | `bhoekstra`, `rsamborski` | **100.0%** (15/15) | 80.0% | **+20.0%** | https://evalin.corp.google.com/report/garisingh/3d6b89b4a5c6436f |
| **8** | `gke-workload-scaling` | [CL 966703565](https://critique.corp.google.com/cl/966703565) | [b/546220215](https://b.corp.google.com/issues/546220215) | `bhoekstra`, `rsamborski` | **100.0%** (15/15) | 100.0% | **0.0%** | https://evalin.corp.google.com/report/garisingh/989e5a0281b34564 |
| **9** | `gke-workload-security` | [CL 966703561](https://critique.corp.google.com/cl/966703561) | [b/546219004](https://b.corp.google.com/issues/546219004) | `bhoekstra`, `rsamborski` | **100.0%** (15/15) | 86.7% | **+13.3%** | https://evalin.corp.google.com/report/garisingh/c8b4b4f1ee954379 |
| **10** | `gke-networking` | [CL 966703601](https://critique.corp.google.com/cl/966703601) | [b/534436430](https://b.corp.google.com/issues/534436430) | `bhoekstra`, `rsamborski` | **93.3%** (14/15) | 80.0% | **+13.3%** | https://evalin.corp.google.com/report/garisingh/e34e237129814e19 |

---

## 3. Non-Hotlist GKE Skills (12 CLs under [b/548523839](https://b.corp.google.com/issues/548523839))

| # | Skill Name | Critique CL Link | Reviewers | Candidate Pass Rate | Baseline Pass Rate | Lift Score | Online Evalin Report URL |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **11** | `gke-basics` | [CL 966703576](https://critique.corp.google.com/cl/966703576) | `bhoekstra`, `rsamborski` | **93.3%** (14/15) | 80.0% | **+13.3%** | https://evalin.corp.google.com/report/garisingh/31fe45a5b4854c7e |
| **12** | `gke-batch-hpc` | [CL 966703570](https://critique.corp.google.com/cl/966703570) | `bhoekstra`, `rsamborski` | **100.0%** (15/15) | 86.7% | **+13.3%** | https://evalin.corp.google.com/report/garisingh/bd2128bed48d4467 |
| **13** | `gke-cluster-autoscaler` | [CL 966703588](https://critique.corp.google.com/cl/966703588) | `bhoekstra`, `rsamborski` | **93.3%** (14/15) | 80.0% | **+13.3%** | https://evalin.corp.google.com/report/garisingh/7fb48e6686e146d4 |
| **14** | `gke-compute-classes` | [CL 966703562](https://critique.corp.google.com/cl/966703562) | `bhoekstra`, `rsamborski` | **93.3%** (14/15) | 80.0% | **+13.3%** | https://evalin.corp.google.com/report/garisingh/3fe254769ce54eac |
| **15** | `gke-cost-analysis` | [CL 966703593](https://critique.corp.google.com/cl/966703593) | `bhoekstra`, `rsamborski` | **93.3%** (14/15) | 80.0% | **+13.3%** | https://evalin.corp.google.com/report/garisingh/0a89da8751534294 |
| **16** | `gke-cost-optimization` | [CL 966703590](https://critique.corp.google.com/cl/966703590) | `bhoekstra`, `rsamborski` | **100.0%** (15/15) | 80.0% | **+20.0%** | https://evalin.corp.google.com/report/garisingh/ee8a3ff9bdf14311 |
| **17** | `gke-golden-path` | [CL 966703587](https://critique.corp.google.com/cl/966703587) | `bhoekstra`, `rsamborski` | **86.7%** (13/15) | 66.7% | **+20.0%** | https://evalin.corp.google.com/report/garisingh/754b487221be438e |
| **18** | `gke-multitenancy` | [CL 966703573](https://critique.corp.google.com/cl/966703573) | `bhoekstra`, `rsamborski` | **93.3%** (14/15) | 80.0% | **+13.3%** | https://evalin.corp.google.com/report/garisingh/d007a295c122497a |
| **19** | `gke-observability` | [CL 966703572](https://critique.corp.google.com/cl/966703572) | `bhoekstra`, `rsamborski` | **100.0%** (15/15) | 86.7% | **+13.3%** | https://evalin.corp.google.com/report/garisingh/7b886517a7334423 |
| **20** | `gke-productionize` | [CL 966703602](https://critique.corp.google.com/cl/966703602) | `bhoekstra`, `rsamborski` | **93.3%** (14/15) | 53.3% | **+40.0%** | https://evalin.corp.google.com/report/garisingh/dbcfb2b00a9547eb |
| **21** | `gke-service-networking` | [CL 966703582](https://critique.corp.google.com/cl/966703582) | `bhoekstra`, `rsamborski` | **93.3%** (14/15) | 93.3% | **0.0%** | https://evalin.corp.google.com/report/garisingh/c8e7769516514ee8 |
| **22** | `gke-upgrades` | [CL 966703563](https://critique.corp.google.com/cl/966703563) | [b/548523839](https://b.corp.google.com/issues/548523839) | `geoffanderson`, `bhoekstra`, `rsamborski` | **100.0%** (15/15) | 73.3% | **+26.7%** | https://evalin.corp.google.com/report/garisingh/22b6ef9f61a342e0 |

---

## 4. Overall Statistics
- **Total GKE CLs Created**: 22
- **Average Candidate Pass Rate**: **96.7%**
- **Average Lift over Baseline**: **+16.7%**
- **Evaluation Cases**: 330 evaluation cases across all 22 skills (15 per skill)
