# Hybrid Deterministic + AI Flow (`finops-cost-release-gate-flow`)

## Why a Deterministic Flow Instead of a Single Chat?
A one-off chat can summarize a CSV convincingly while quietly inflating spend by **$172,771.62 (+379.86%)**. Wrapping our Skill + Multi-Agent Orchestration inside an **AWS Quick Deterministic Flow** turns verification into a repeatable, branch-enforced release gate that physically prevents unverified numbers from reaching a live Quick App.

## Flow Architecture (6 Nodes)

1. **Node 1 — Trigger & Inputs:**
   - `candidate_report`: Markdown/JSON report proposed for publication.
   - `mode`: `"BREAK_IT"` (`dataset/unverified_draft_report.md`) or `"FIX_IT"` (reconciled Athena payload).
2. **Node 2 — Specialist 1 Call (`sql-auditor-agent`):**
   - Runs `pipeline-verifier` Skill against Amazon Athena `quick_pipeline_lab` tables and produces the verified ground-truth ledger (`$45,462.64` attributed / `$45,482.62` grand total / `$19.98` quarantined).
3. **Node 3 — Specialist 2 Call (`release-gatekeeper-agent`):**
   - Compares `candidate_report` against Node 2's verified ledger under `FINOPS-VAL-07` (`<= 0.1%` tolerance).
   - Emits `GATE_DECISION: HALT_APP_UPDATE` or `GATE_DECISION: APPROVE_APP_UPDATE`.
4. **Node 4 — Deterministic Condition Branch (No LLM discretion):**
   - Exact string match on `GATE_DECISION == "APPROVE_APP_UPDATE"`.
5. **Node 5A — FALSE Branch (`HALT_APP_UPDATE` — Break It Path):**
   - **Blocks** the Quick App update.
   - Writes a structured FinOps Violation Incident Ticket summarizing all failed `FINOPS-VAL-07` rules and exact dollar overstatements.
6. **Node 5B — TRUE Branch (`APPROVE_APP_UPDATE` — Fix It Path):**
   - **Unlocks** and pushes the verified KPI payload (attributed inference, net GPU billing, per-team breakdown, and quarantined bucket) to the live **AWS Quick App** (`ML Spend Attribution Live Console`).

## Break It vs. Fix It Verification Matrix

| Checkpoint | Input Payload | Candidate Total | Athena Ground Truth | Variance | Deterministic Flow Verdict | Live Quick App State |
|---|---|---:|---:|---:|---|---|
| **Break It** | `dataset/unverified_draft_report.md` | `$218,254.24` | `$45,482.62` | `+379.86%` | **`HALT_APP_UPDATE`** | Protected (zero corruption) |
| **Fix It** | Reconciled Athena SQL Output | `$45,482.62` (`$45,462.64` attr. + `$19.98` quar.) | `$45,482.62` | `0.00%` | **`APPROVE_APP_UPDATE`** | Updated with verified KPIs |
