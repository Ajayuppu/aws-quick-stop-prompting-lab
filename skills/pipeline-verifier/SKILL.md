---
name: pipeline-verifier
description: >
  Enforces FinOps Cost Attribution Validation Policy FINOPS-VAL-07 across ML inference usage logs
  and GPU cluster billing datasets. Deduplicates retries, normalizes PER_1K_TOKENS vs PER_1M_TOKENS
  pricing units, quarantines corrupted service_team rows, subtracts positive PROMO_CREDIT offsets,
  reconciles against Amazon Athena SQL ground truth within 0.1% tolerance, and emits an explicit
  APPROVE_APP_UPDATE or HALT_APP_UPDATE gate verdict.
---

# Pipeline Verifier Skill (`FINOPS-VAL-07`)

## When to Invoke
Invoke this skill whenever an agent or AWS Quick Flow audits ML inference spend, reconciles GPU cluster billing, or validates a candidate draft report before updating a live AWS Quick App.

## Deterministic Verification Checklist

Execute every check in exact order. Do **not** skip a step or estimate numbers:

1. **Trap 1 — Deduplicate Inference Batches:**
   - Group `inference_usage_logs` by `request_batch_id`.
   - Count duplicate retry rows (`COUNT(*) - COUNT(DISTINCT request_batch_id)`) and compute `trap1_duplicate_retry_inflation_usd`.
   - Retain exactly one record per unique `request_batch_id`.

2. **Trap 2 — Normalize Pricing Units to `PER_1M_TOKENS`:**
   - Compute `true_cost_usd = ROUND((token_volume / 1000000.0) * unit_rate_usd, 2)` for every unique batch.
   - Flag all `pricing_unit = 'PER_1K_TOKENS'` rows and calculate `trap2_unit_mismatch_inflation_usd = SUM(reported_cost_usd - true_cost_usd)`.

3. **Trap 3 — Quarantine Corrupted / Null `service_team` Rows:**
   - Valid teams are strictly: `search-ranking`, `checkout-assistant`, `fraud-scoring`, `support-triage`.
   - Route any row with empty, null, `UNKNOWN_TEAM`, or `N/A` into `QUARANTINE`.
   - Report `inference_quarantined_rows` and `trap3_quarantined_inference_usd` explicitly. Never drop them silently and never assign them to a valid team.

4. **Trap 4 — Subtract GPU Promotional Credits:**
   - In `gpu_cluster_billing`, rows with `record_type = 'PROMO_CREDIT'` store positive `amount_usd` values.
   - Compute `true_net_gpu_billing_usd = SUM(COMPUTE_CHARGE) - SUM(PROMO_CREDIT)`.
   - Report `trap4_credit_sign_overstatement_usd = 2 * SUM(PROMO_CREDIT)`.

5. **Athena SQL Reconciliation Gate (`<= 0.1%` Tolerance):**
   - Compare every candidate report metric against the verified Amazon Athena SQL totals.
   - If **any** metric differs by `> 0.1%` OR any of Traps 1–4 is unhandled, output **`HALT_APP_UPDATE`**.
   - Only when **all 5 checks pass** with `<= 0.1%` variance, output **`APPROVE_APP_UPDATE`**.

## Required Output Contract (JSON / Structured Block)

```json
{
  "policy_id": "FINOPS-VAL-07",
  "gate_decision": "APPROVE_APP_UPDATE | HALT_APP_UPDATE",
  "max_variance_pct": 0.0,
  "traps_detected": {
    "trap1_duplicate_retries_usd": 0.0,
    "trap2_unit_mismatch_usd": 0.0,
    "trap3_quarantined_usd": 0.0,
    "trap4_credit_sign_overstatement_usd": 0.0
  },
  "reconciled_totals": {
    "true_attributed_inference_usd": 0.0,
    "quarantined_inference_usd": 0.0,
    "true_net_gpu_billing_usd": 0.0,
    "true_attributed_ml_spend_usd": 0.0,
    "true_grand_total_ml_spend_usd": 0.0
  },
  "violations": []
}
```
