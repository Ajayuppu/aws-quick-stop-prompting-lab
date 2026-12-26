-- ============================================================================
-- FINOPS-VAL-07 Deterministic Verification Queries (Amazon Athena / Trino SQL)
-- Database: quick_pipeline_lab
-- Note: OpenCSVSerde stores columns as STRING at runtime; explicit CASTs ensure
-- exact numeric behavior across Athena engine v3.
-- ============================================================================

-- Q1: Inference Reconciliation (Traps 1, 2, and 3)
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

-- Q2: GPU Cluster Billing Reconciliation (Trap 4)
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

-- Q3: Per-Team Reconciled Attribution Breakdown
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
