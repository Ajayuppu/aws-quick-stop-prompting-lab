# FinOps Cost Attribution Validation Policy (FINOPS-VAL-07)

- **Policy ID:** `FINOPS-VAL-07`
- **Pipeline:** `quick_pipeline_lab` (ML Inference & GPU Cost Attribution Verification Pipeline)
- **Owner:** Cloud FinOps & ML Platform Engineering
- **Enforcement Mode:** Mandatory Deterministic Release Gate (blocks live AWS Quick App updates on any failure)

## 1. Mandatory Normalization & Reconciliation Rules

Before any ML Inference + GPU Cluster cost attribution report may update a live executive AWS Quick App, **all five** deterministic rules below must pass:

1. **Rule 1 — Inference Batch Deduplication (Trap 1):**
   - Deduplicate `inference_usage_logs` strictly by `request_batch_id`.
   - Duplicate retry records must be counted and reported under `trap1_duplicate_retry_inflation_usd`, never double-counted in attributed spend.

2. **Rule 2 — Pricing Unit Normalization (Trap 2):**
   - Normalize every deduplicated inference batch to `PER_1M_TOKENS`:
     ```
     true_cost_usd = ROUND((token_volume / 1000000.0) * unit_rate_usd, 2)
     ```
   - Any row tagged `PER_1K_TOKENS` where `reported_cost_usd` was billed per 1K tokens instead of per 1M tokens must be corrected and its delta recorded under `trap2_unit_mismatch_inflation_usd`.

3. **Rule 3 — Corrupted Team Quarantine (Trap 3):**
   - Only the four registered service teams may receive attributed spend:
     `search-ranking`, `checkout-assistant`, `fraud-scoring`, `support-triage`.
   - Rows with empty, null, `UNKNOWN_TEAM`, or `N/A` in `service_team` must **neither** be silently dropped **nor** merged into a valid team.
   - They must be isolated into a dedicated `QUARANTINE` bucket with both row count (`inference_quarantined_rows`) and dollar value (`trap3_quarantined_inference_usd`) explicitly reported.

4. **Rule 4 — GPU Promotional Credit Sign Enforcement (Trap 4):**
   - In `gpu_cluster_billing`, rows with `record_type = 'PROMO_CREDIT'` store positive dollar amounts in `amount_usd`.
   - Net GPU billing **must subtract** `PROMO_CREDIT` rows from `COMPUTE_CHARGE` rows:
     ```
     true_net_gpu_billing_usd = SUM(CASE WHEN record_type = 'PROMO_CREDIT' THEN -amount_usd ELSE amount_usd END)
     ```

5. **Rule 5 — Athena SQL Ground-Truth Tolerance Gate:**
   - Every candidate draft metric (`true_attributed_inference_usd`, `trap3_quarantined_inference_usd`, `true_net_gpu_billing_usd`, `true_attributed_ml_spend_usd`, `true_grand_total_ml_spend_usd`) must match the Amazon Athena SQL ground truth within **`<= 0.1%`** relative variance.

## 2. Deterministic Gate Decisions

| Decision Token | Condition | Downstream Quick App Action |
|---|---|---|
| `APPROVE_APP_UPDATE` | All 5 rules pass AND max variance `<= 0.1%` AND quarantine bucket is explicitly reported | Unlock and publish verified KPIs to the live AWS Quick App |
| `HALT_APP_UPDATE` | Any rule fails, any trap is unaddressed, or variance `> 0.1%` | **Hard halt** — block Quick App write, emit structured violation ledger, route to FinOps remediation |
