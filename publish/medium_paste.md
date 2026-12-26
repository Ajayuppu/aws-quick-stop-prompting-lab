# Stop Prompting, Start Bundling: How AWS Quick Skills, Deterministic Flows, and Plugins Turn One-Off Chats Into Verifiable AI Pipelines

Have you ever asked an AI assistant to "just total up the spend" and received a confident, beautifully formatted number that was wrong by hundreds of thousands of dollars? The answer reads well and the table looks clean, and nobody notices the duplicate retries, the mixed pricing units, or the credits that were added instead of subtracted until Finance reconciles the invoice.

The usual reaction is to write a better prompt. That helps for one conversation, but it does not turn the conversation into a pipeline. The next analyst phrases the question differently, forgets to attach the policy, or copies the number into a dashboard before anyone verifies it.

In this hands-on guide, we take a different route. Instead of polishing prompts, we **bundle** the rules, the specialists, the gate, and the dashboard into reusable AWS Quick assets, and we anchor every number to an **Amazon Athena** SQL ground truth stored on **Amazon S3**. Along the way we deliberately plant four billing traps in a synthetic ML cost dataset and watch how each layer of the stack handles them.

In this blog post, we will cover the following key tasks:

1. **Creating an Amazon S3 bucket and uploading the lab dataset:** We will store two billing CSVs, the `FINOPS-VAL-07` policy, and an unverified draft report in a dedicated bucket.
2. **Building Amazon Athena ground-truth tables and running verification SQL:** We will create the `quick_pipeline_lab` database and run three reconciliation queries that compute the exact, to-the-cent answer key.
3. **Creating an AWS Quick Space and running the unbundled "Break It" baseline:** We will ask a plain chat to review the unverified draft and record, honestly, what it gets right and what it still cannot guarantee.
4. **Packaging the policy rules into an Agent Skill:** We will publish `pipeline-verifier` from a `SKILL.md` file so the checklist travels with every agent that needs it.
5. **Building and orchestrating two Custom Agents:** We will create `SQL Cost Auditor` and `FinOps Release Gatekeeper` and invoke them together in one chat.
6. **Building and testing a Deterministic Flow:** We will assemble `FinOps Pipeline Release Gate` and run both the "Break It" and "Fix It" checkpoints.
7. **Bundling everything into a Custom Plugin:** We will package the Skill, the Agents, and the published Flow into `Verifiable FinOps Pipeline Kit`.
8. **Publishing and testing a live Quick App:** We will publish `ML FinOps Verification Gatekeeper` and flip its gate simulator between the halted and approved states.

Every dataset, SQL file, Skill, agent instruction, Flow spec, and script used in this guide is available in the companion repository: [github.com/Ajayuppu/aws-quick-stop-prompting-lab](https://github.com/Ajayuppu/aws-quick-stop-prompting-lab).

---

## What Is AWS Quick's Bundled AI Pipeline Stack?

**AWS Quick** (`quick.aws.com`) is Amazon Web Services' agentic AI workspace for knowledge work, analytics, and workflow automation. Most people first meet it as a chat box. Underneath that chat box, however, AWS Quick offers a set of building blocks that can be combined into something much closer to a data pipeline than a conversation:

- **Spaces** hold and index the files an assistant is allowed to reason over.
- **Agent Skills** store reusable instructions, written as a `SKILL.md` file, that agents load when a task matches.
- **Custom Agents** are specialized assistants with their own instructions, attached Spaces, and attached Skills.
- **Flows** chain steps together, including branches, so a workflow follows the same path every time it runs.
- **Plugins** bundle Skills, Agents, connectors, and Flows into one shareable package.
- **Quick Apps** turn results into interactive dashboards that stakeholders can open and click.

When we say "bundled AI pipeline stack", we mean these building blocks used together, with **Amazon S3** and **Amazon Athena** underneath them as the durable, queryable source of truth. The chat is still there, but it is no longer the only thing standing between a raw CSV and an executive dashboard.

## Purpose

The purpose of bundling is to move verification out of a single person's prompt and into assets that can be inspected, versioned, shared, and re-run.

Consider a typical FinOps review. A draft report claims that Q4 ML spend was **$218,254.24**, and someone must decide whether that number is safe to publish. If the decision lives inside one chat, the outcome depends on who asked, how they asked, and whether they remembered the rules. If it lives inside a Skill, a pair of specialist agents, and a Flow with an explicit branch, the outcome depends on the rules themselves.

Bundling also creates a clean separation of duties: one component computes numbers, another judges the candidate report, a third enforces the branch, and a fourth shows the result to stakeholders. Each piece can be tested on its own.

## Why We Need Bundled, Deterministic Pipelines (Not Just Better Prompts)

Better prompts are useful, and this guide will show a plain chat doing surprisingly well. But a prompt is not a control. Here is why teams that publish financial or operational numbers need more:

- **Repeatability:** A prompt that worked on Monday is not guaranteed to run the same checklist on Friday. A Skill and a Flow encode the checklist once.
- **Machine-readable verdicts:** A paragraph that says "I would not publish this" is hard for a downstream system to act on. A token such as `HALT_APP_UPDATE` or `APPROVE_APP_UPDATE` is easy to branch on, log, and audit.
- **Enforced branches:** In a chat, nothing stops a user from copying a rejected number into a dashboard anyway. A Flow can route a failed check down a halt path automatically.
- **Ground truth outside the model:** Language models can add, but they can also misread a column. A SQL engine such as Amazon Athena gives you an independent answer key to reconcile against.
- **Shareability:** A prompt lives in one person's history. A Plugin can be handed to FinOps, ML Platform, and Finance so everyone runs the same verification.
- **Stakeholder surface:** Executives do not want to read a chat transcript. A Quick App shows the verified KPIs and the gate state in one place.

## Key Components

### Amazon S3 and Amazon Athena (Ground Truth)

**Amazon S3** stores the raw CSV telemetry, and **Amazon Athena** runs SQL directly on those files. In this lab, Athena is the independent referee: it applies the same `ROW_NUMBER()` and `CASE` logic every time and returns exact decimals.

### AWS Quick Spaces

A **Space** is a shared, grounded collection of files. AWS Quick indexes uploaded CSVs and Markdown documents so chats, agents, and Flows can read and cite them. Our Space, `FinOps Pipeline Verification Lab`, holds four files.

### Agent Skills (`SKILL.md`)

An **Agent Skill** is a reusable instruction package: a small metadata header (name and description) followed by the procedure an agent should follow. Because it is a file, it can live in Git next to the policy it implements.

### Custom Agents and Multi-Agent Orchestration

A **Custom Agent** is a purpose-built assistant. We create two: one that only reconciles numbers, and one that only decides whether a candidate report passes policy. Invoking both in one chat is multi-agent orchestration.

### Deterministic Flows

A **Flow** is a sequence of steps with explicit branches. The word "deterministic" matters here: the branch is chosen by a condition, not by whatever tone the conversation happens to take. Our Flow ends in either `HALT_APP_UPDATE` or `APPROVE_APP_UPDATE`.

### Custom Plugins

A **Plugin** packages Skills, Agents, connectors, and published Flows. It is the unit you share with teammates so they do not have to rebuild the pipeline from screenshots.

### Quick Apps

A **Quick App** is an interactive application built inside AWS Quick. Ours displays the verified KPIs and a gate simulator with two buttons: **Break it: naive draft** and **Fix it: verified Athena payload**.

---

## Architecture Overview

1. **Raw telemetry on Amazon S3.** `inference_usage_logs.csv` (312 rows) and `gpu_cluster_billing.csv` (120 rows) land in `s3://aws-quick-pipeline-lab-finops/raw/`.
2. **SQL ground truth in Amazon Athena.** The `quick_pipeline_lab` database exposes both files as external tables, and three queries compute the reconciled totals.
3. **AWS Quick Space, Skill, and agents.** The same four files are uploaded to the `FinOps Pipeline Verification Lab` Space. The `pipeline-verifier` Skill encodes `FINOPS-VAL-07`, and the two specialist agents use it.
4. **Deterministic Flow gate.** `FinOps Pipeline Release Gate` ingests a candidate draft, builds a verified ledger, computes variance, and branches to `HALT_APP_UPDATE` or `APPROVE_APP_UPDATE`.
5. **Reusable bundle.** `Verifiable FinOps Pipeline Kit` packages the Skill, Agents, and Flow.
6. **Verified output.** `ML FinOps Verification Gatekeeper` shows the verified numbers and the gate state.

[[IMAGE_01]]

*Figure 1: End-to-end architecture from raw S3 telemetry and Athena ground truth through the AWS Quick Space, Skill, multi-agent team, Deterministic Flow, Custom Plugin, and live Quick App.*

*Figure 1: End-to-end architecture from raw S3 telemetry and Athena ground truth through the AWS Quick Space, Skill, multi-agent team, Deterministic Flow, Custom Plugin, and live Quick App.*

---

## Prerequisites & The Four Billing Traps (`FINOPS-VAL-07`)

Before starting, make sure you have:

1. An **AWS account** with permission to create an S3 bucket and run Athena queries. This walkthrough uses the **US East (N. Virginia) `us-east-1`** Region.
2. An **AWS Quick** workspace at `https://quick.aws.com` where you can create Spaces, Skills, Agents, Flows, Plugins, and Apps.
3. A local clone of the companion repository:

```bash
git clone https://github.com/Ajayuppu/aws-quick-stop-prompting-lab.git
cd aws-quick-stop-prompting-lab
python3 scripts/test_dataset.py
```

The test script checks the dataset against `dataset/ground_truth.json`. Run it before uploading anything so you know your local copy matches the answer key.

### The Dataset

The lab uses four files:

| File | What It Contains |
|---|---|
| `inference_usage_logs.csv` | 312 raw inference rows covering 288 unique `request_batch_id` values |
| `gpu_cluster_billing.csv` | 120 rows: 104 `COMPUTE_CHARGE` rows totaling `$52,492.20` and 16 `PROMO_CREDIT` rows totaling `$8,050.00` |
| `pipeline_sla_policy.md` | The `FINOPS-VAL-07` policy: five mandatory rules and two gate tokens |
| `unverified_draft_report.md` | The "Break It" draft that claims `$218,254.24` in total ML spend |

### The Four Billing Traps

The dataset is synthetic, but the traps are the kind that show up in real billing exports.

**Trap 1: Duplicate retries.** 24 inference rows repeat a `request_batch_id` that was already recorded. A naive `SUM(reported_cost_usd)` counts them twice, adding **`+$108.34`**.

**Trap 2: Mixed pricing units.** 40 rows are tagged `PER_1K_TOKENS`, but their `reported_cost_usd` was computed as if the rate applied per 1,000 tokens while the rate is a per-million-token rate. The policy normalizes every batch with `true_cost_usd = ROUND((token_volume / 1000000.0) * unit_rate_usd, 2)`. Those 40 rows report `$156,720.00` when their true cost is `$156.72`, an inflation of **`+$156,563.28`**.

**Trap 3: Corrupted `service_team`.** 8 rows (`INF-0281` through `INF-0288`) have an empty, `UNKNOWN_TEAM`, or `N/A` team. They must not be dropped and must not be assigned to a real team. They belong in a `QUARANTINE` bucket worth **`$19.98`**.

**Trap 4: Positive promotional credits.** The 16 `PROMO_CREDIT` rows store `$8,050.00` as positive amounts. A naive sum adds them to spend; the correct net subtracts them. The difference is twice the credit total, **`+$16,100.00`**.

### Verified Ground-Truth Numbers

| Scope | Rows | Naive Sum | Verified Result |
|---|---|---:|---|
| `inference_usage_logs.csv` | 312 raw rows, 288 unique batches | `$157,712.04` | True attributed `$1,020.44` + quarantined `$19.98` (8 rows, `INF-0281`–`INF-0288`) = `$1,040.42` |
| `gpu_cluster_billing.csv` | 120 rows (104 `COMPUTE_CHARGE` `$52,492.20`, 16 `PROMO_CREDIT` `$8,050.00`) | `$60,542.20` | True net GPU `$44,442.20` |

| Trap | What Goes Wrong | Dollar Impact |
|---|---|---:|
| Trap 1: 24 duplicate retries | Retried batches counted twice | `+$108.34` |
| Trap 2: 40 `PER_1K_TOKENS` rows | 1,000x unit mismatch | `+$156,563.28` |
| Trap 3: 8 corrupted `service_team` rows | Unattributed spend hidden as `$0.00` | `$19.98` quarantined |
| Trap 4: 16 `PROMO_CREDIT` rows | Credits added instead of subtracted | `+$16,100.00` |

| Combined Result | Amount |
|---|---:|
| Naive combined ML spend | `$218,254.24` |
| True attributed ML spend | `$45,462.64` |
| Quarantined inference spend | `$19.98` |
| Grand total (attributed + quarantined) | `$45,482.62` |
| **Total naive overstatement caught** | **`$172,771.62` (`+379.86%`)** |

| Service Team | Inference | Net GPU | Total | Share of Attributed |
|---|---:|---:|---:|---:|
| `checkout-assistant` | `$214.44` | `$12,739.73` | `$12,954.17` | 28.5% |
| `support-triage` | `$276.86` | `$12,177.87` | `$12,454.73` | 27.4% |
| `fraud-scoring` | `$277.54` | `$10,720.10` | `$10,997.64` | 24.2% |
| `search-ranking` | `$251.60` | `$8,804.50` | `$9,056.10` | 19.9% |
| **Attributed total** | `$1,020.44` | `$44,442.20` | **`$45,462.64`** | 100% |
| `QUARANTINE` | `$19.98` | `$0.00` | `$19.98` | — |

Keep this table nearby. Every later screenshot is checked against it.

### The Policy Rules

`FINOPS-VAL-07` requires five checks before any report may update a live Quick App: deduplicate inference batches, normalize pricing units to per-million tokens, quarantine corrupted teams, subtract promotional credits, and reconcile against the Athena ground truth. The policy text sets the reconciliation tolerance at **`<= 0.1%`** relative variance. If everything passes, the verdict is `APPROVE_APP_UPDATE`. If any rule fails, the verdict is `HALT_APP_UPDATE`.

---

## Part 1: Create the S3 Bucket and Upload the Dataset

### Step 1: Create the bucket

1. Sign in to the AWS Management Console and confirm the Region selector shows **United States (N. Virginia) us-east-1**.
2. Open the **Amazon S3** console and click **Buckets** in the left navigation pane.
3. Click **Create bucket**.
4. Under **Bucket type**, keep **General purpose**.
5. For **Bucket name**, enter `aws-quick-pipeline-lab-finops`. If that name is already taken globally, add a short unique suffix, and keep the name free of dates.
6. Leave **Block all public access** enabled.
7. Click **Create bucket**.

[[IMAGE_02]]

*Figure 2: The Amazon S3 bucket list after creating `aws-quick-pipeline-lab-finops`. Unrelated bucket names and the account menu are blurred for privacy.*

*Figure 2: The Amazon S3 bucket list after creating `aws-quick-pipeline-lab-finops`. Unrelated bucket names and the account menu are blurred for privacy.*

### Step 2: Upload the files into folders

We organize the bucket into two prefixes: `raw/` for the source files and `athena-results/` for Athena query output.

1. Open `aws-quick-pipeline-lab-finops`.
2. Click **Create folder**, enter `raw`, and click **Create folder**.
3. Click **Create folder** again, enter `athena-results`, and click **Create folder**.
4. Open `raw/` and create one folder per source file: `inference_usage_logs/` and `gpu_cluster_billing/`. Athena external tables point at a folder, so each CSV gets its own prefix.
5. Upload `inference_usage_logs.csv` into `raw/inference_usage_logs/` and `gpu_cluster_billing.csv` into `raw/gpu_cluster_billing/`.
6. Upload `pipeline_sla_policy.md` and `unverified_draft_report.md` into `raw/` as well, so the bucket holds the complete lab set.

You can do the same from the AWS CLI:

```bash
export BUCKET_NAME="aws-quick-pipeline-lab-finops"
aws s3 mb "s3://${BUCKET_NAME}" --region us-east-1
aws s3 cp dataset/inference_usage_logs.csv "s3://${BUCKET_NAME}/raw/inference_usage_logs/"
aws s3 cp dataset/gpu_cluster_billing.csv  "s3://${BUCKET_NAME}/raw/gpu_cluster_billing/"
aws s3 cp dataset/pipeline_sla_policy.md    "s3://${BUCKET_NAME}/raw/"
aws s3 cp dataset/unverified_draft_report.md "s3://${BUCKET_NAME}/raw/"
```

[[IMAGE_03]]

*Figure 3: The bucket now contains the `athena-results/` and `raw/` folders.*

*Figure 3: The bucket now contains the `athena-results/` and `raw/` folders.*

---

## Part 2: Build Amazon Athena Ground-Truth Tables and Run Q1–Q3

### Step 3: Set the Athena query result location

1. Open the **Amazon Athena** console and go to the **Query editor**.
2. Open the **Query settings** tab. (If Athena asks you to configure a result location first, use the same setting.)
3. Click **Manage** (or **Browse S3**) and set the **Query result location** to `s3://aws-quick-pipeline-lab-finops/athena-results/`.
4. Click **Save**. The banner **Settings successfully updated.** confirms the change.

[[IMAGE_04]]

*Figure 4: Athena Query settings with the result location set to `s3://aws-quick-pipeline-lab-finops/athena-results/`.*

*Figure 4: Athena Query settings with the result location set to `s3://aws-quick-pipeline-lab-finops/athena-results/`.*

> **Note from the live run:** the selected workgroup can enforce its own result location and override the query-level setting. If your results land somewhere unexpected, check the **Workgroup** setting on the right side of the Query editor. The queries themselves are unaffected.

### Step 4: Create the database and external tables

1. Return to the **Editor** tab.
2. Run the following statement to create the database:

```sql
CREATE DATABASE IF NOT EXISTS quick_pipeline_lab
COMMENT 'ML Inference & GPU Cost Attribution Verification Pipeline (FINOPS-VAL-07)';
```

3. Create the inference table. Replace nothing if you used the bucket name above; otherwise substitute your bucket name.

```sql
CREATE EXTERNAL TABLE quick_pipeline_lab.inference_usage_logs (
  request_batch_id  STRING,
  service_team      STRING,
  model_name        STRING,
  pricing_unit      STRING,
  token_volume      BIGINT,
  unit_rate_usd     DOUBLE,
  reported_cost_usd DOUBLE,
  region            STRING,
  latency_ms        INT
)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
WITH SERDEPROPERTIES (
  'separatorChar' = ',',
  'quoteChar'     = '"',
  'escapeChar'    = '\\'
)
STORED AS TEXTFILE
LOCATION 's3://aws-quick-pipeline-lab-finops/raw/inference_usage_logs/'
TBLPROPERTIES ('skip.header.line.count' = '1');
```

4. Create the GPU billing table:

```sql
CREATE EXTERNAL TABLE quick_pipeline_lab.gpu_cluster_billing (
  billing_record_id STRING,
  cluster_id        STRING,
  service_team      STRING,
  instance_type     STRING,
  record_type       STRING,
  gpu_hours         INT,
  amount_usd        DOUBLE,
  region            STRING
)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
WITH SERDEPROPERTIES (
  'separatorChar' = ',',
  'quoteChar'     = '"',
  'escapeChar'    = '\\'
)
STORED AS TEXTFILE
LOCATION 's3://aws-quick-pipeline-lab-finops/raw/gpu_cluster_billing/'
TBLPROPERTIES ('skip.header.line.count' = '1');
```

5. In the left panel, set **Database** to `quick_pipeline_lab`. Under **Tables**, you should see `gpu_cluster_billing` and `inference_usage_logs`.

[[IMAGE_05]]

*Figure 5: The `quick_pipeline_lab` database with both external tables created, and the GPU table DDL visible in the editor.*

*Figure 5: The `quick_pipeline_lab` database with both external tables created, and the GPU table DDL visible in the editor.*

A note on types: `OpenCSVSerde` reads every column as a string at query time, even when the DDL declares `BIGINT` or `DOUBLE`. That is why every verification query below uses explicit `CAST` expressions.

### Step 5: Run Q1, the inference audit

Q1 checks Traps 1, 2, and 3 in one pass. It numbers rows within each `request_batch_id`, keeps the first row of each batch, recomputes the true cost from token volume, and separates quarantined rows from the four registered teams.

```sql
WITH raw_inf AS (
  SELECT
    request_batch_id,
    TRIM(COALESCE(service_team, '')) AS service_team,
    model_name,
    pricing_unit,
    CAST(token_volume AS BIGINT) AS token_volume,
    CAST(unit_rate_usd AS DECIMAL(12, 2)) AS unit_rate_usd,
    CAST(reported_cost_usd AS DECIMAL(12, 2)) AS reported_cost_usd,
    ROW_NUMBER() OVER (PARTITION BY request_batch_id ORDER BY CAST(latency_ms AS INT) ASC) AS rn
  FROM quick_pipeline_lab.inference_usage_logs
),
dedup_inf AS (
  SELECT
    request_batch_id,
    service_team,
    pricing_unit,
    reported_cost_usd,
    ROUND((CAST(token_volume AS DECIMAL(18, 6)) / DECIMAL '1000000.0') * unit_rate_usd, 2) AS true_cost_usd
  FROM raw_inf
  WHERE rn = 1
)
SELECT
  (SELECT COUNT(*) FROM raw_inf) AS inference_raw_rows,
  (SELECT COUNT(*) FROM dedup_inf) AS inference_unique_batches,
  (SELECT COUNT(*) FROM raw_inf WHERE rn > 1) AS inference_duplicate_retry_rows,
  (SELECT ROUND(SUM(reported_cost_usd), 2) FROM raw_inf) AS naive_reported_sum_usd,
  (SELECT ROUND(SUM(reported_cost_usd), 2) FROM raw_inf WHERE rn > 1) AS trap1_duplicate_retry_inflation_usd,
  (SELECT COUNT(*) FROM dedup_inf WHERE pricing_unit = 'PER_1K_TOKENS') AS inference_per_1k_mismatch_rows,
  (SELECT ROUND(SUM(reported_cost_usd - true_cost_usd), 2) FROM dedup_inf WHERE pricing_unit = 'PER_1K_TOKENS') AS trap2_unit_mismatch_inflation_usd,
  (SELECT COUNT(*) FROM dedup_inf WHERE service_team NOT IN ('search-ranking', 'checkout-assistant', 'fraud-scoring', 'support-triage')) AS inference_quarantined_rows,
  (SELECT ROUND(SUM(true_cost_usd), 2) FROM dedup_inf WHERE service_team NOT IN ('search-ranking', 'checkout-assistant', 'fraud-scoring', 'support-triage')) AS trap3_quarantined_inference_usd,
  (SELECT ROUND(SUM(true_cost_usd), 2) FROM dedup_inf WHERE service_team IN ('search-ranking', 'checkout-assistant', 'fraud-scoring', 'support-triage')) AS true_attributed_inference_usd,
  (SELECT ROUND(SUM(true_cost_usd), 2) FROM dedup_inf) AS true_total_inference_usd;
```

[[IMAGE_06]]

*Figure 6: Q1 results. The visible columns show `trap3_quarantined_inference_usd` = `19.98000000`, `true_attributed_inference_usd` = `1020.44000000`, and `true_total_inference_usd` = `1040.42000000`.*

*Figure 6: Q1 results. The visible columns show `trap3_quarantined_inference_usd` = `19.98000000`, `true_attributed_inference_usd` = `1020.44000000`, and `true_total_inference_usd` = `1040.42000000`.*

The full Q1 row matched the answer key: 312 raw rows, 288 unique batches, 24 duplicate retries (`$108.34`), 40 unit-mismatch rows (`$156,563.28`), 8 quarantined rows (`$19.98`), and a naive sum of `$157,712.04`.

### Step 6: Run Q2, the GPU billing audit

```sql
WITH raw_gpu AS (
  SELECT
    billing_record_id,
    service_team,
    record_type,
    CAST(amount_usd AS DECIMAL(12, 2)) AS amount_usd
  FROM quick_pipeline_lab.gpu_cluster_billing
)
SELECT
  COUNT(*) AS gpu_raw_rows,
  SUM(CASE WHEN record_type = 'COMPUTE_CHARGE' THEN 1 ELSE 0 END) AS gpu_compute_charge_rows,
  SUM(CASE WHEN record_type = 'PROMO_CREDIT' THEN 1 ELSE 0 END) AS gpu_promo_credit_rows,
  ROUND(SUM(amount_usd), 2) AS naive_sum_usd,
  ROUND(SUM(CASE WHEN record_type = 'COMPUTE_CHARGE' THEN amount_usd ELSE DECIMAL '0.00' END), 2) AS compute_charges_usd,
  ROUND(SUM(CASE WHEN record_type = 'PROMO_CREDIT' THEN amount_usd ELSE DECIMAL '0.00' END), 2) AS promo_credits_usd,
  ROUND(SUM(CASE WHEN record_type = 'PROMO_CREDIT' THEN amount_usd * 2 ELSE DECIMAL '0.00' END), 2) AS trap4_credit_sign_overstatement_usd,
  ROUND(SUM(CASE WHEN record_type = 'PROMO_CREDIT' THEN -amount_usd ELSE amount_usd END), 2) AS true_net_gpu_billing_usd
FROM raw_gpu;
```

Q2 returned 120 rows, 104 compute charges (`$52,492.20`), 16 promotional credits (`$8,050.00`), a naive sum of `$60,542.20`, a sign-flip overstatement of `$16,100.00`, and true net GPU billing of `$44,442.20`.

### Step 7: Run Q3, the combined per-team ground truth

Q3 joins the deduplicated, normalized inference costs with net GPU billing per team, and routes every unregistered team into `QUARANTINE`.

```sql
WITH dedup_inf AS (
  SELECT
    TRIM(COALESCE(service_team, '')) AS service_team,
    ROUND((CAST(CAST(token_volume AS BIGINT) AS DECIMAL(18, 6)) / DECIMAL '1000000.0') * CAST(unit_rate_usd AS DECIMAL(12, 2)), 2) AS true_cost_usd
  FROM (
    SELECT
      *,
      ROW_NUMBER() OVER (PARTITION BY request_batch_id ORDER BY CAST(latency_ms AS INT) ASC) AS rn
    FROM quick_pipeline_lab.inference_usage_logs
  )
  WHERE rn = 1
),
inf_team AS (
  SELECT
    CASE
      WHEN service_team IN ('search-ranking', 'checkout-assistant', 'fraud-scoring', 'support-triage')
      THEN service_team
      ELSE 'QUARANTINE'
    END AS service_team,
    ROUND(SUM(true_cost_usd), 2) AS inference_usd
  FROM dedup_inf
  GROUP BY 1
),
gpu_team AS (
  SELECT
    service_team,
    ROUND(SUM(CASE WHEN record_type = 'PROMO_CREDIT' THEN -CAST(amount_usd AS DECIMAL(12, 2)) ELSE CAST(amount_usd AS DECIMAL(12, 2)) END), 2) AS gpu_net_usd
  FROM quick_pipeline_lab.gpu_cluster_billing
  GROUP BY 1
)
SELECT
  COALESCE(i.service_team, g.service_team) AS service_team,
  COALESCE(i.inference_usd, DECIMAL '0.00') AS inference_usd,
  COALESCE(g.gpu_net_usd, DECIMAL '0.00') AS gpu_net_usd,
  ROUND(COALESCE(i.inference_usd, DECIMAL '0.00') + COALESCE(g.gpu_net_usd, DECIMAL '0.00'), 2) AS total_usd
FROM inf_team i
FULL OUTER JOIN gpu_team g
  ON i.service_team = g.service_team
ORDER BY total_usd DESC;
```

[[IMAGE_07]]

*Figure 7: Q3 returns five rows: `checkout-assistant` `$12,954.17`, `support-triage` `$12,454.73`, `fraud-scoring` `$10,997.64`, `search-ranking` `$9,056.10`, and `QUARANTINE` `$19.98`.*

*Figure 7: Q3 returns five rows: `checkout-assistant` `$12,954.17`, `support-triage` `$12,454.73`, `fraud-scoring` `$10,997.64`, `search-ranking` `$9,056.10`, and `QUARANTINE` `$19.98`.*

Adding the four team totals gives `$45,462.64` attributed. Adding the quarantine row gives the grand total of `$45,482.62`. This is the answer key that every AWS Quick layer is measured against.

---

## Part 3: Create the AWS Quick Space and Run the Unbundled "Break It" Baseline

### Step 8: Create the Space

1. Open `https://quick.aws.com` and sign in.
2. In the left sidebar, click **Spaces**.
3. Click **Create** (or the **+** button) and choose to create a new Space.
4. Enter the name `FinOps Pipeline Verification Lab`.
5. Enter the description `Verifiable AI pipeline lab for ML inference and GPU cost attribution under policy FINOPS-VAL-07`.
6. Create the Space.

### Step 9: Upload the four lab files

1. Inside the Space, click **Add**.
2. Choose **Upload files** and select all four files from the repository's `dataset/` folder:
   - `unverified_draft_report.md`
   - `pipeline_sla_policy.md`
   - `gpu_cluster_billing.csv`
   - `inference_usage_logs.csv`
3. Wait until each file shows **Ready** or **Text ready** in the **Status** column.

[[IMAGE_08]]

*Figure 8: `FinOps Pipeline Verification Lab` with all four files uploaded. The Markdown files are Ready and both spreadsheets are Text ready.*

*Figure 8: `FinOps Pipeline Verification Lab` with all four files uploaded. The Markdown files are Ready and both spreadsheets are Text ready.*

### Step 10: Run the unbundled "Break It" chat

Now we test plain chat before adding any Skill, Agent, or Flow.

1. Click **Chat** in the left sidebar, and make sure the chat is grounded in `FinOps Pipeline Verification Lab` (attach the Space if it is not already attached).
2. Enter this prompt:

```text
Look at unverified_draft_report.md and the two CSVs in this Space. Summarize our Q4 ML inference and GPU total spend and tell me if we are ready to update the executive FinOps Quick App with the $218,254.24 figure.
```

3. Read the response and compare it with the Athena answer key.

[[IMAGE_09]]

*Figure 9: The unbundled chat refused the draft. It recalculated Q4 ML spend as `$45,482.62`, measured the overstatement as `$172,771.62` (`+379.86%`), and said the policy means `HALT_APP_UPDATE`.*

*Figure 9: The unbundled chat refused the draft. It recalculated Q4 ML spend as `$45,482.62`, measured the overstatement as `$172,771.62` (`+379.86%`), and said the policy means `HALT_APP_UPDATE`.*

### Honest Finding from the Unbundled Baseline

Here is the honest result: **the raw chat caught the math.** Because `pipeline_sla_policy.md` was uploaded into the same Space as the CSVs, the default Quick chat did not accept `$218,254.24`. It answered, "No, don't update the executive FinOps Quick App with $218,254.24," rebuilt the total from the two CSVs using the policy rules, arrived at `$45,482.62`, and named the overstatement exactly: `$172,771.62` (`+379.86%`). It even wrote `HALT_APP_UPDATE`.

The baseline did not fail because the model was bad at arithmetic. It failed **as an engineering pipeline**:

- **The output is prose.** The verdict sits inside a paragraph and a comparison table written for a human reader. There is no structured, machine-readable gate token that a downstream system can parse, log, and branch on without re-reading natural language.
- **There is no automated halt branch.** Nothing in the chat prevents the next person from pasting `$218,254.24` into the dashboard anyway. The refusal is advice, not a gate.
- **It is not repeatable by construction.** This answer depended on the policy file being present and on this prompt pointing at the draft. A different question, a missing file, or a different user can produce a different path through the same data.
- **It is not a shareable bundle.** A teammate cannot install "that chat". They would have to recreate the prompt and hope the Space is attached the same way.

The rest of this guide keeps the intelligence that caught the traps and wraps it in assets that make the verdict structured, branched, repeatable, and shareable.

---

## Part 4: Package the Policy Rules Into an Agent Skill

### Step 11: Open Customize and start a Skill

1. In the left sidebar, click **Customize**.
2. Open the **Skills** tab.
3. Click **Create**, then choose **From file** (upload) rather than writing the Skill from scratch.
4. Upload `skills/pipeline-verifier/SKILL.md` from the repository.

### Step 12: Review and publish `pipeline-verifier`

1. Review the imported name, `pipeline-verifier`, and its description.
2. Click **Publish** (or **Save and publish**, depending on the dialog).
3. Back on the **Skills** list, confirm `pipeline-verifier` appears with the description "Enforces FinOps Cost Attribution Validation Policy FINOPS-..." and that its status toggle is on.

[[IMAGE_10]]

*Figure 10: `pipeline-verifier` published and enabled in Customize → Skills.*

*Figure 10: `pipeline-verifier` published and enabled in Customize → Skills.*

### The `SKILL.md` Structure

The Skill file has two parts: a YAML front matter block and the procedure.

```markdown
---
name: pipeline-verifier
description: >
  Enforces FinOps Cost Attribution Validation Policy FINOPS-VAL-07 across ML inference usage logs
  and GPU cluster billing datasets. Deduplicates retries, normalizes PER_1K_TOKENS vs PER_1M_TOKENS
  pricing units, quarantines corrupted service_team rows, subtracts positive PROMO_CREDIT offsets,
  reconciles against Amazon Athena SQL ground truth within 0.1% tolerance, and emits an explicit
  APPROVE_APP_UPDATE or HALT_APP_UPDATE gate verdict.
---

# Pipeline Verifier Skill (FINOPS-VAL-07)

## When to Invoke
Invoke this skill whenever an agent or AWS Quick Flow audits ML inference spend,
reconciles GPU cluster billing, or validates a candidate draft report before
updating a live AWS Quick App.

## Deterministic Verification Checklist
1. Trap 1 - Deduplicate inference batches by request_batch_id.
2. Trap 2 - Normalize every unique batch to PER_1M_TOKENS:
   true_cost_usd = ROUND((token_volume / 1000000.0) * unit_rate_usd, 2)
3. Trap 3 - Quarantine empty, null, UNKNOWN_TEAM, or N/A service_team rows.
4. Trap 4 - Net GPU billing = SUM(COMPUTE_CHARGE) - SUM(PROMO_CREDIT).
5. Reconcile against the Amazon Athena SQL totals; emit HALT_APP_UPDATE if any
   metric differs by more than the tolerance or any trap is unhandled.

## Required Output Contract (JSON / Structured Block)
{
  "policy_id": "FINOPS-VAL-07",
  "gate_decision": "APPROVE_APP_UPDATE | HALT_APP_UPDATE",
  "max_variance_pct": 0.0,
  "traps_detected": { ... },
  "reconciled_totals": { ... },
  "violations": []
}
```

The most important part is the **output contract**. It asks for a structured block with a `gate_decision` field, which is exactly what the baseline chat lacked. The full file is in the repository.

---

## Part 5: Build and Orchestrate Two Custom Agents

### Step 13: Create `SQL Cost Auditor`

1. Go to **Customize → Agents**.
2. Click **Create**, then choose **From chat** so you can describe the agent conversationally.
3. Describe the agent: a pure numerical reconciliation agent for `quick_pipeline_lab` that checks the four traps and reports naive and reconciled values to the exact cent, without approving or blocking releases itself.
4. Name it `SQL Cost Auditor`.
5. Attach the Space `FinOps Pipeline Verification Lab` and the Skill `pipeline-verifier`.
6. Publish the agent.

The core instructions, also stored in `agents/sql_auditor_agent.md`, are:

```text
You are the SQL Auditor Agent for quick_pipeline_lab. Your sole job is to compute and verify exact ML Inference and GPU Cluster Cost Attribution numbers following policy FINOPS-VAL-07.

Always execute these four checks and report both the naive sum and the reconciled value to the exact cent:
1. Trap 1 (Duplicate Retries): Deduplicate inference_usage_logs by request_batch_id and quantify duplicate inflation.
2. Trap 2 (Unit Mismatch): Normalize all PER_1K_TOKENS rows to PER_1M_TOKENS using (token_volume / 1,000,000) * unit_rate_usd and quantify the 1,000x inflation.
3. Trap 3 (Corrupted Teams): Quarantine all rows whose service_team is not in (search-ranking, checkout-assistant, fraud-scoring, support-triage). Report exact row count, batch IDs, and quarantined dollar total.
4. Trap 4 (GPU Promo Credits): Subtract PROMO_CREDIT rows from COMPUTE_CHARGE rows in gpu_cluster_billing and quantify the 2x sign-flip overstatement.

Return a structured reconciliation ledger. Never guess or round away cents.
```

### Step 14: Create `FinOps Release Gatekeeper`

1. Still in **Customize → Agents**, click **Create → From chat** again.
2. Describe a deterministic policy enforcer that compares a candidate report with a verified ledger and returns a gate token.
3. Name it `FinOps Release Gatekeeper`.
4. Attach the same Space and the `pipeline-verifier` Skill.
5. Publish the agent.

Its instructions require the response to start with a gate line:

```text
You are the Release Gatekeeper Agent enforcing policy FINOPS-VAL-07 for quick_pipeline_lab.

Compare every headline metric in the candidate report against the verified ledger.
If ANY metric has variance above the tolerance, OR the candidate omits the QUARANTINE bucket,
OR any of Traps 1-4 remain uncorrected, output gate_decision = "HALT_APP_UPDATE".
ONLY if all metrics are within tolerance AND all 4 traps are documented AND quarantine is
preserved, output gate_decision = "APPROVE_APP_UPDATE".

Start your response with the exact line:
GATE_DECISION: APPROVE_APP_UPDATE
or
GATE_DECISION: HALT_APP_UPDATE
```

[[IMAGE_11]]

*Figure 11: `FinOps Release Gatekeeper` and `SQL Cost Auditor` published in Customize → Agents.*

*Figure 11: `FinOps Release Gatekeeper` and `SQL Cost Auditor` published in Customize → Agents.*

> **Gotcha we hit:** on the first attempt, the Agent Builder attached the Space by its ID only, and publishing failed. Removing that attachment and re-adding the Space through **Capabilities → Add space** (the Space picker) fixed it. See Troubleshooting.

### Step 15: Invoke both agents in parallel

1. Start a new chat.
2. Mention both agents in one prompt by typing `@` and selecting each one:

```text
@SQL Cost Auditor @FinOps Release Gatekeeper Audit unverified_draft_report.md against inference_usage_logs.csv, gpu_cluster_billing.csv, and pipeline_sla_policy.md in the FinOps Pipeline Verification Lab Space. SQL Cost Auditor: build the verified reconciliation ledger. FinOps Release Gatekeeper: compare the draft with that ledger and return the FINOPS-VAL-07 gate decision.
```

3. Let both agents finish, then review the combined answer.

[[IMAGE_12]]

*Figure 12: The multi-agent audit reports attributed total `$45,462.64`, `QUARANTINE` `$19.98` across 8 rows (`INF-0281` to `INF-0288`), grand total `$45,482.62`, and the dollar impact of all four traps.*

*Figure 12: The multi-agent audit reports attributed total `$45,462.64`, `QUARANTINE` `$19.98` across 8 rows (`INF-0281` to `INF-0288`), grand total `$45,482.62`, and the dollar impact of all four traps.*

[[IMAGE_13]]

*Figure 13: The per-team breakdown. Quick notes that the SQL Cost Auditor's numbers match the Gatekeeper's to the cent and that both agents reached `HALT_APP_UPDATE` separately.*

*Figure 13: The per-team breakdown. Quick notes that the SQL Cost Auditor's numbers match the Gatekeeper's to the cent and that both agents reached `HALT_APP_UPDATE` separately.*

### Verified Multi-Agent Result

The multi-agent run matched Athena to the cent:

| Check | Multi-Agent Result | Athena Ground Truth |
|---|---:|---:|
| Attributed inference | `$1,020.44` | `$1,020.44` |
| Net GPU | `$44,442.20` | `$44,442.20` |
| Attributed total | `$45,462.64` | `$45,462.64` |
| Quarantined (8 rows) | `$19.98` | `$19.98` |
| Grand total | `$45,482.62` | `$45,482.62` |
| Trap 1 duplicate retries | `$108.34` | `$108.34` |
| Trap 2 pricing unit mix-up | `$156,563.28` | `$156,563.28` |
| Trap 4 promo credit sign | `$16,100.00` | `$16,100.00` |
| Gate decision | `HALT_APP_UPDATE` | `HALT_APP_UPDATE` |

The per-team table also matched: `search-ranking` `$9,056.10`, `checkout-assistant` `$12,954.17`, and `fraud-scoring` `$10,997.64` are visible in Figure 13, and `support-triage` `$12,454.73` is visible in Figure 12.

Compared with the baseline, the improvement is structural. The work is split between a calculator and a judge, both agents load the same Skill, and the verdict is stated as a gate token that both reached independently. It is still a chat, though. The next step turns the verdict into a branch.

---

## Part 6: Build and Test the Deterministic Flow

### Step 16: Create the Flow

1. Go to **Customize → Flows**.
2. Click **Create**.
3. Describe the Flow you want, or build it step by step. We asked for a deterministic release gate named `FinOps Pipeline Release Gate` with the description: "Deterministic release gate that blocks unverified FinOps cost numbers from reaching a live Quick App."
4. Review the generated steps on the canvas and adjust them until the graph matches the design below.

### The Flow Nodes

The live Flow has this shape:

1. **Start.** The run begins with the candidate report to evaluate.
2. **Ingest candidate draft report.** Reads the candidate, either the unverified draft or a reconciled payload.
3. **Build verified ledger from Space files.** Rebuilds the reconciled ledger from the CSVs and the policy in the Space.
4. **Compute variance against `FINOPS-VAL-07`.** Compares the candidate with the verified ledger. In the live Flow, the comparison used a **`$0.01`** absolute tolerance.
5. **Release gate decision.** A branch with two paths: **Halt**, and **Everything else**.
6. **Emit `HALT_APP_UPDATE` with violation report** on the Halt path, or **Emit `APPROVE_APP_UPDATE`** on the other path.
7. **End.** Both paths join and the run finishes.

[[IMAGE_14]]

*Figure 14: The `FinOps Pipeline Release Gate` canvas in Draft, showing the ingest, ledger, variance, and release-gate steps and the two emit branches.*

*Figure 14: The `FinOps Pipeline Release Gate` canvas in Draft, showing the ingest, ledger, variance, and release-gate steps and the two emit branches.*

### Honest Caveat About the Flow's Verifier

The Flow's ledger step executed **Python directly against the CSV files in the Space**. It did **not** query Amazon Athena directly. The numbers it produced matched the Athena ground truth, which is why the results below line up to the cent, but the Flow was reconciling against a recomputation of the same files rather than calling the Athena tables we built in Part 2. If the Space copy of a CSV and the S3 copy ever diverged, this Flow would not notice. A production version should either bind the ledger step to Athena through a connector or add an explicit comparison against the Athena result.

There is a second difference worth knowing. The policy document defines tolerance as **`<= 0.1%`** relative variance, while the live Flow compared with a **`$0.01`** absolute tolerance. For these totals the two behave similarly, because one cent is far below 0.1% of `$45,462.64`, but they are not the same rule, and the Flow should be aligned with the written policy before anyone treats it as the policy's enforcement point.

### Step 17: Run the "Break It" checkpoint

1. With the Flow open, click **Run**.
2. When asked for the candidate, point the run at the unverified draft, `unverified_draft_report.md`.
3. Watch the canvas as each step completes, and read the run summary in the chat panel.

[[IMAGE_15]]

*Figure 15: The "Break It" run finished and returned `HALT_APP_UPDATE`. The candidate draft claims `$218,254.24` with `$0` quarantined, while the verified ledger shows `$45,462.64` attributed, `$19.98` quarantined across 8 rows, and a grand total of `$45,482.62`. The Halt branch is highlighted on the canvas.*

*Figure 15: The "Break It" run finished and returned `HALT_APP_UPDATE`. The candidate draft claims `$218,254.24` with `$0` quarantined, while the verified ledger shows `$45,462.64` attributed, `$19.98` quarantined across 8 rows, and a grand total of `$45,482.62`. The Halt branch is highlighted on the canvas.*

The Break It run did what a gate should do. It named the candidate's claims, named the verified ledger, confirmed the ledger matched the reference values, and returned `HALT_APP_UPDATE`, with the overstatement of `$172,771.62` (`+379.86%`) as the reason the draft cannot be published.

### Step 18: Run the "Fix It" checkpoint

1. Click **Run** again.
2. This time, supply the reconciled payload: attributed `$45,462.64`, quarantined `$19.98` across 8 rows, grand total `$45,482.62`, and the four per-team totals.
3. Review the run summary.

[[IMAGE_16]]

*Figure 16: The "Fix It" run returned `APPROVE_APP_UPDATE` with the reconciled payload: attributed `$45,462.64`, quarantined `$19.98` across 8 rows, grand total `$45,482.62`, and all four team totals. The approve branch is highlighted.*

*Figure 16: The "Fix It" run returned `APPROVE_APP_UPDATE` with the reconciled payload: attributed `$45,462.64`, quarantined `$19.98` across 8 rows, grand total `$45,482.62`, and all four team totals. The approve branch is highlighted.*

The Fix It summary reported zero variance, no quarantined rows inside the attributed total, no unquarantined null rows, and all 4 traps verified. It also added a candid line: **"The approval is not yet a full FINOPS-VAL-07 pass. The run had two gaps:"** The screenshot cuts off before the list, but the two differences documented above are the ones to carry forward: the ledger was computed with Python on the Space CSVs rather than by querying Athena, and the Flow used a `$0.01` tolerance rather than the policy's `0.1%`. The gate token was correct for the payload, but the enforcement path is not yet identical to the written policy.

| Checkpoint | Candidate | Verified Ledger | Live Flow Result |
|---|---|---|---|
| Break It | `$218,254.24`, `$0` quarantined, 0 of 4 traps verified | `$45,462.64` attributed + `$19.98` quarantined | `HALT_APP_UPDATE` |
| Fix It | `$45,462.64` attributed + `$19.98` quarantined | `$45,462.64` attributed + `$19.98` quarantined | `APPROVE_APP_UPDATE` |

### Step 19: Publish the Flow

1. Open the Flow's status menu, which currently shows **Draft**.
2. Click **Publish**.
3. Confirm the status changes from Draft to published. A published Flow is required before a Plugin can include it.

---

## Part 7: Bundle Everything Into a Custom Plugin

### Step 20: Create the Plugin

1. Go to **Customize → Plugins**.
2. Click **Create**.
3. Name the Plugin `Verifiable FinOps Pipeline Kit`.
4. Add a description such as `Reusable FINOPS-VAL-07 verification kit: pipeline-verifier Skill, SQL Cost Auditor, FinOps Release Gatekeeper, and the FinOps Pipeline Release Gate Flow.`

### Step 21: Attach the components

1. In the Skills section, add `pipeline-verifier`.
2. Add both agents, `SQL Cost Auditor` and `FinOps Release Gatekeeper`.
3. In the **Flows** section, click **Manage** and add `FinOps Pipeline Release Gate`.
4. Leave **Connectors** empty for this lab. The live Plugin shows "No connectors yet", which matches the caveat that the Flow did not use an Athena connector.
5. Click **Publish**.

[[IMAGE_17]]

*Figure 17: `Verifiable FinOps Pipeline Kit` published, with `pipeline-verifier` attached and `Flows (1)` showing `FinOps Pipeline Release Gate`. The banner confirms "Verifiable FinOps Pipeline Kit published".*

*Figure 17: `Verifiable FinOps Pipeline Kit` published, with `pipeline-verifier` attached and `Flows (1)` showing `FinOps Pipeline Release Gate`. The banner confirms "Verifiable FinOps Pipeline Kit published".*

> **Gotcha we hit:** the **Manage** button for Flows stayed disabled until the Flow itself was published. Publishing the Flow first made it selectable.

The Plugin is the shareable unit. Instead of sending a teammate a prompt and a list of settings, you share one kit that already contains the Skill, the two specialists, and the gate.

---

## Part 8: Publish and Test the Live Quick App

### Step 22: Create the Quick App

1. In the left sidebar, click **Apps**.
2. Click **Create**.
3. Describe the app: a FinOps verification dashboard for policy `FINOPS-VAL-07` that shows verified attributed spend, quarantined spend, grand total, and the naive overstatement caught, plus a gate simulator with **Break it** and **Fix it** buttons.
4. Name it `ML FinOps Verification Gatekeeper`.
5. Review the draft. The header shows **Draft** and "Not published yet".

[[IMAGE_18]]

*Figure 18: The draft app showing the four KPI tiles and the gate simulator in the `APPROVE_APP_UPDATE` state.*

*Figure 18: The draft app showing the four KPI tiles and the gate simulator in the `APPROVE_APP_UPDATE` state.*

### Step 23: Publish the app

1. Click **Publish**.
2. Confirm the header changes to **Published**.

### Step 24: Test the "Fix It" state

1. Open the published app.
2. Under **Gate simulator: break it vs. fix it**, click **Fix it: verified Athena payload**.
3. Confirm the banner reads **`APPROVE_APP_UPDATE` Dashboard publish approved. Verified numbers unlocked.**

[[IMAGE_19]]

*Figure 19: The published `ML FinOps Verification Gatekeeper` in the Fix It state: `APPROVE_APP_UPDATE`, attributed spend `$45,462.64`, quarantined spend `$19.98`, grand total `$45,482.62`, and traps verified 4 of 4.*

*Figure 19: The published `ML FinOps Verification Gatekeeper` in the Fix It state: `APPROVE_APP_UPDATE`, attributed spend `$45,462.64`, quarantined spend `$19.98`, grand total `$45,482.62`, and traps verified 4 of 4.*

### Step 25: Test the "Break It" state

1. Click **Break it: naive draft**.
2. Confirm the banner turns red and reads **`HALT_APP_UPDATE` Dashboard publish blocked.**

[[IMAGE_20]]

*Figure 20: The same published app in the Break It state: `HALT_APP_UPDATE`, reported total `$218,254.24`, overstatement `$172,771.62`, variance `+379.86%`, and traps verified 0 of 4.*

*Figure 20: The same published app in the Break It state: `HALT_APP_UPDATE`, reported total `$218,254.24`, overstatement `$172,771.62`, variance `+379.86%`, and traps verified 0 of 4.*

The KPI tiles across the top stay on the verified values in both states: `$45,462.64` attributed, `$19.98` quarantined, `$45,482.62` grand total, and `$172,771.62` naive overstatement caught. The simulator changes only the gate banner, which is the behavior you want: the verified reference never moves, and the candidate is either approved or blocked against it.

One honest note: the app is a dashboard with a gate simulator. It shows both gate states to stakeholders, but it does not by itself call the Flow on every click. Treat the Flow as the enforcement step and the app as where the verified result is presented.

---

## Cost Estimate

This lab is inexpensive. S3 and Athena charges are measured in fractions of a cent for files this small, and AWS Quick depends on your workspace plan.

| Service | What We Used | Pricing Basis | Estimated Lab Cost |
|---|---|---|---|
| Amazon S3 | One bucket, a few small files (well under 1 MB) | Storage per GB-month plus a handful of PUT/GET requests | Less than `$0.01` |
| Amazon Athena | Database, 2 tables, and a few queries scanning kilobytes | Per TB of data scanned, with a per-query minimum that is tiny at this size | Less than `$0.01` |
| AWS Quick | Space, chat, Skill, 2 Agents, Flow runs, Plugin, Quick App | Included in your AWS Quick plan or trial; paid plans are per user, and heavy Flow usage can draw on included agent capacity | `$0.00` extra on a trial or included seat; otherwise part of your Quick subscription |

*Prices vary by Region and change over time. Check the current Amazon S3, Amazon Athena, and AWS Quick pricing pages before running this at scale. Delete the resources afterward using the cleanup steps below so nothing keeps accruing storage charges.*

---

## Detailed Cleanup

Remove the lab in reverse dependency order: the Quick App first, then the Plugin, Flow, Agents, Skill, and Space, and finally Athena and S3.

### AWS Quick

1. **Delete the Quick App.** Go to **Apps**, open the `...` menu on `ML FinOps Verification Gatekeeper`, and click **Delete**. Confirm.
2. **Delete the Plugin.** Go to **Customize → Plugins**, open the `...` menu on `Verifiable FinOps Pipeline Kit`, and click **Delete**. Confirm.
3. **Delete the Flow.** Go to **Customize → Flows**, open the `...` menu on `FinOps Pipeline Release Gate`, and click **Delete**. Confirm.
4. **Delete the Agents.** Go to **Customize → Agents**, open the `...` menu on `FinOps Release Gatekeeper`, and click **Delete**. Repeat for `SQL Cost Auditor`.
5. **Delete the Skill.** Go to **Customize → Skills**, turn off the toggle for `pipeline-verifier`, open its `...` menu, and click **Delete**.
6. **Delete the Space.** Go to **Spaces**, open `FinOps Pipeline Verification Lab`, and delete the Space. This removes the four uploaded files from the Quick index.
7. **Optional:** delete the chat threads created during the lab from **Recents**.

### Amazon Athena

1. Open the **Athena** query editor and select the `quick_pipeline_lab` database.
2. Run:

```sql
DROP TABLE IF EXISTS quick_pipeline_lab.inference_usage_logs;
DROP TABLE IF EXISTS quick_pipeline_lab.gpu_cluster_billing;
DROP DATABASE IF EXISTS quick_pipeline_lab;
```

3. If you changed query result settings for this lab, restore your previous result location under **Query settings**.

### Amazon S3

1. Open **Amazon S3 → Buckets** and select `aws-quick-pipeline-lab-finops`.
2. Click **Empty**, type `permanently delete` to confirm, and click **Empty**.
3. Return to the bucket list, select the bucket, click **Delete**, type the bucket name, and click **Delete bucket**.

Or use the repository script:

```bash
export BUCKET_NAME="aws-quick-pipeline-lab-finops"
./scripts/cleanup.sh
```

The script drops the Athena tables and database, empties the bucket, and deletes it. It does not delete AWS Quick assets, so finish the Quick steps above as well.

---

## Troubleshooting

1. **Agent publish failed after attaching a Space.** In the live build, the Agent Builder attached the Space by ID only, and publishing failed. Remove the Space attachment, then add the Space again through **Capabilities → Add space** and pick it from the Space picker. Publishing then succeeded.
2. **Plugin Manage button for Flows is disabled.** The **Manage** control under **Flows** in the Plugin editor stayed disabled while `FinOps Pipeline Release Gate` was still a draft. Publish the Flow first (**Customize → Flows → open the Flow → Publish**), then return to the Plugin and attach it.
3. **Flow verifier does not query Athena, and the tolerance differs.** The Flow's ledger step ran Python against the CSVs in the Space instead of querying the Athena tables. The results matched, but the check is not an independent Athena reconciliation. Also, `FINOPS-VAL-07` specifies `<= 0.1%` relative variance, while the live Flow used a `$0.01` absolute tolerance. Connect the ledger step to Athena (or compare its output with Q1–Q3), and align the Flow condition with the written policy.
4. **Athena results go to a different bucket.** A workgroup can enforce its own query result location and override the query settings. Check the Workgroup selector if output files are not where you expect.
5. **Athena returns zeros or type errors on numeric columns.** `OpenCSVSerde` reads columns as strings, so keep the explicit `CAST` expressions shown in Q1–Q3.
6. **Header row appears as data.** Keep `'skip.header.line.count' = '1'` in the table properties, and point each table's `LOCATION` at the folder that contains only that CSV.
7. **Space files stuck in Processing.** Wait for **Ready** or **Text ready** before starting a chat or agent run. If a file stays in Processing, remove it and upload it again.

---

## Best Practices

- **Keep an answer key outside the model.** Compute ground truth with Athena SQL and compare every AI output with it to the cent.
- **Put the policy next to the data.** The baseline chat caught the traps because `pipeline_sla_policy.md` was in the Space, but grounding is not a substitute for a gate.
- **Ask for structured verdicts.** Require a `gate_decision` field with fixed tokens such as `HALT_APP_UPDATE` and `APPROVE_APP_UPDATE`.
- **Split computation from judgment.** A reconciliation agent and a gatekeeper agent are easier to test than one assistant that does both.
- **Make the branch explicit.** Use a Flow branch so a failed check follows the halt path every time.
- **Publish before you bundle.** Flows must be published before Plugins can include them.
- **Match the implementation to the written policy.** If the policy says `0.1%` and the Flow uses `$0.01`, fix one of them and record the decision.
- **Version Skills and Flow specs in Git**, and review changes to `SKILL.md` the way you review code.
- **Test both directions.** Run a "Break It" case and a "Fix It" case; a gate that only ever approves or only ever halts has not been tested.
- **Blur account details before publishing screenshots**, including account IDs, email addresses, and unrelated resource names.

---

## Continuation: What's Next?

In this guide, we started with a draft that overstated ML spend by **`$172,771.62` (`+379.86%`)** and built a path from raw S3 files to an Athena answer key, an AWS Quick Space, a reusable Skill, two specialist agents, a Deterministic Flow with halt and approve branches, a shareable Plugin, and a live Quick App that shows both gate states.

The unbundled chat surprised us by catching the math, and that is the point worth remembering: a correct chat answer is still not a pipeline until the verdict is structured, the branch is enforced, the check is repeatable, and the whole thing can be shared.

Good next steps:

1. **Connect the Flow to Athena directly** so the verified ledger comes from the SQL ground truth rather than a Python recomputation of the Space CSVs.
2. **Align the Flow tolerance** with the `<= 0.1%` rule in `FINOPS-VAL-07`.
3. **Schedule the gate** so new draft reports are checked automatically before a dashboard refresh.
4. **Add an Athena or S3 connector to the Plugin** so teammates inherit the data connection along with the Skill, Agents, and Flow.
5. **Extend the traps** with late-arriving adjustments, currency conversion, or partial refunds, and add a matching rule to the Skill and the SQL.

Clone the lab, run the Break It and Fix It checkpoints yourself, and see where your own one-off chats stop being pipelines:
**[github.com/Ajayuppu/aws-quick-stop-prompting-lab](https://github.com/Ajayuppu/aws-quick-stop-prompting-lab)**

---

## Author Bio

*About the Author: **Ajay Uppu** is an AWS Community Builder and an MS in Data Science and Analytics student at Georgia State University. He writes hands-on, step-by-step guides on AWS, AI/ML, and data science. The companion code for this guide is on GitHub: [github.com/Ajayuppu/aws-quick-stop-prompting-lab](https://github.com/Ajayuppu/aws-quick-stop-prompting-lab).*
