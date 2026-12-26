# Stop Prompting, Start Bundling: Verifiable AI Pipelines with AWS Quick

Companion repository for the hands-on Medium & AWS Builder Center guide:
**"Stop Prompting, Start Bundling: How AWS Quick Skills, Deterministic Flows, and Plugins Turn One-Off Chats Into Verifiable AI Pipelines"**

![Architecture Diagram](diagrams/architecture.png)

## Scenario: ML Inference & GPU Cost Attribution Verification Pipeline (`quick_pipeline_lab`)

Ad-hoc AI chats are great at sounding confident while silently summing broken telemetry. This lab builds an end-to-end **verifiable AI pipeline** wired to **Amazon S3 + Amazon Athena + AWS Quick** (Agent Skills, Multi-Agent Orchestration, Deterministic Flows, Custom Plugins, and Quick Apps) with an explicit **"Break It vs. Fix It"** gate enforced by policy `FINOPS-VAL-07`.

### The 4 Deliberate FinOps Traps in the Dataset

| Trap | Dataset | What Goes Wrong in a Naive Chat | Exact Dollar Impact |
|---|---|---|---:|
| **Trap 1: Duplicate Retries** | `inference_usage_logs.csv` (24 rows) | Naive `SUM(reported_cost_usd)` double-counts retried `request_batch_id`s | `+$108.34` |
| **Trap 2: Mixed Pricing Units** | `inference_usage_logs.csv` (40 rows) | Legacy `PER_1K_TOKENS` rows billed at 1,000x (`$156,720.00` vs `$156.72`) | `+$156,563.28` |
| **Trap 3: Corrupted `service_team`** | `inference_usage_logs.csv` (8 rows) | Empty / `UNKNOWN_TEAM` / `N/A` rows must be quarantined, not dropped or misattributed | `$19.98` quarantined |
| **Trap 4: Positive `PROMO_CREDIT`** | `gpu_cluster_billing.csv` (16 rows) | Naive `SUM(amount_usd)` adds `$8,050.00` in credits instead of subtracting them | `+$16,100.00` |

### Verified Ground Truth (`dataset/ground_truth.json`)

- **Naive Combined ML Spend:** `$218,254.24` (`$157,712.04` inference + `$60,542.20` GPU)
- **True Attributed ML Spend (4 valid teams):** `$45,462.64` (`$1,020.44` inference + `$44,442.20` net GPU)
- **Quarantined Inference Spend (8 corrupted rows):** `$19.98`
- **True Grand Total ML Spend:** `$45,482.62`
- **Total Naive Overstatement:** **`$172,771.62` (+379.86%)**

## Repository Layout

```text
.
├── agents/
│   ├── sql_auditor_agent.md            # Specialist 1: Athena/CSV reconciliation
│   └── release_gatekeeper_agent.md     # Specialist 2: FINOPS-VAL-07 verdict engine
├── dataset/
│   ├── inference_usage_logs.csv        # 312 rows (Traps 1, 2, 3)
│   ├── gpu_cluster_billing.csv         # 120 rows (Trap 4)
│   ├── ground_truth.json               # Exact verified reconciliation ledger
│   ├── pipeline_sla_policy.md          # FINOPS-VAL-07 policy specification
│   └── unverified_draft_report.md      # "Break It" naive chat draft
├── diagrams/
│   └── architecture.png                # High-resolution 2400x1400 pipeline diagram
├── flows/
│   └── deterministic_validation_flow.md # Break It (HALT) vs Fix It (PASS) flow spec
├── plugins/
│   └── verifiable_pipeline_kit.md      # Custom Plugin bundle specification
├── scripts/
│   ├── generate_dataset.py             # Deterministic seeded dataset generator
│   ├── test_dataset.py                 # 8-group exact-to-the-cent verification suite
│   ├── deploy_aws.sh                   # S3 + Athena deployment (us-east-1, no dates in names)
│   └── cleanup.sh                      # Full S3 + Athena teardown
├── skills/
│   └── pipeline-verifier/
│       └── SKILL.md                    # Open-spec AWS Quick Agent Skill
└── sql/
    ├── athena_setup.sql                # Athena database & external table DDL
    └── verification_queries.sql        # Exact FINOPS-VAL-07 Trino/Athena SQL queries
```

## Quick Start

```bash
# 1. Regenerate and verify datasets locally
python3 scripts/generate_dataset.py
python3 scripts/test_dataset.py

# 2. Deploy S3 bucket & Amazon Athena tables (us-east-1, no dates in bucket name)
export BUCKET_NAME="aws-quick-bundle-pipeline-lab-<unique-alpha>"
./scripts/deploy_aws.sh

# 3. Tear down AWS resources when done
./scripts/cleanup.sh
```
