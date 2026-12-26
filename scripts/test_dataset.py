#!/usr/bin/env python3
"""
Deterministic verification suite for quick_pipeline_lab datasets and ground_truth.json.
Verifies all 4 FinOps traps, reconciliation equations, and zero-drift exact currency math.
"""
from __future__ import annotations

import csv
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATASET_DIR = BASE_DIR / "dataset"
VALID_TEAMS = {"search-ranking", "checkout-assistant", "fraud-scoring", "support-triage"}


def q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def main() -> None:
    gt = json.loads((DATASET_DIR / "ground_truth.json").read_text(encoding="utf-8"))

    with (DATASET_DIR / "inference_usage_logs.csv").open(encoding="utf-8") as f:
        inf_rows = list(csv.DictReader(f))
    with (DATASET_DIR / "gpu_cluster_billing.csv").open(encoding="utf-8") as f:
        gpu_rows = list(csv.DictReader(f))

    # 1. Row count assertions
    assert len(inf_rows) == 312, f"Expected 312 inference rows, got {len(inf_rows)}"
    assert len(gpu_rows) == 120, f"Expected 120 GPU rows, got {len(gpu_rows)}"
    assert gt["row_counts"]["inference_raw_rows"] == 312
    assert gt["row_counts"]["inference_unique_batches"] == 288
    assert gt["row_counts"]["inference_duplicate_retry_rows"] == 24
    assert gt["row_counts"]["inference_per_1k_mismatch_rows"] == 40
    assert gt["row_counts"]["inference_quarantined_rows"] == 8
    assert gt["row_counts"]["gpu_raw_rows"] == 120
    assert gt["row_counts"]["gpu_compute_charge_rows"] == 104
    assert gt["row_counts"]["gpu_promo_credit_rows"] == 16

    # 2. Trap 1: Duplicate request_batch_id check
    seen = {}
    dups = []
    for r in inf_rows:
        bid = r["request_batch_id"]
        if bid in seen:
            dups.append(r)
            assert r["reported_cost_usd"] == seen[bid]["reported_cost_usd"], "Duplicate cost mismatch"
            assert r["pricing_unit"] == seen[bid]["pricing_unit"], "Duplicate unit mismatch"
        else:
            seen[bid] = r
    assert len(dups) == 24
    trap1 = q2(sum(Decimal(r["reported_cost_usd"]) for r in dups))
    assert float(trap1) == gt["inference_reconciliation"]["trap1_duplicate_retry_inflation_usd"]

    # 3. Trap 2: PER_1K_TOKENS 1000x factor check
    per_1k = [r for r in seen.values() if r["pricing_unit"] == "PER_1K_TOKENS"]
    assert len(per_1k) == 40
    for r in per_1k:
        true_c = q2((Decimal(r["token_volume"]) / Decimal(1_000_000)) * Decimal(r["unit_rate_usd"]))
        rep_c = Decimal(r["reported_cost_usd"])
        assert rep_c == q2(true_c * Decimal(1000)), f"Row {r['request_batch_id']} not exact 1000x"
    rep_1k = q2(sum(Decimal(r["reported_cost_usd"]) for r in per_1k))
    true_1k = q2(sum(q2((Decimal(r["token_volume"]) / Decimal(1_000_000)) * Decimal(r["unit_rate_usd"])) for r in per_1k))
    assert rep_1k == q2(true_1k * Decimal(1000))
    assert float(rep_1k - true_1k) == gt["inference_reconciliation"]["trap2_unit_mismatch_inflation_usd"]

    # 4. Trap 3: Corrupted / null service_team quarantine check
    quarantined = [r for r in seen.values() if r["service_team"].strip() not in VALID_TEAMS]
    assert len(quarantined) == 8
    q_cost = q2(sum(q2((Decimal(r["token_volume"]) / Decimal(1_000_000)) * Decimal(r["unit_rate_usd"])) for r in quarantined))
    assert float(q_cost) == gt["inference_reconciliation"]["trap3_quarantined_inference_usd"]

    # 5. Exact inference reconciliation identity:
    # naive_reported = true_attributed + quarantined + trap1_dup + trap2_unit
    naive_inf = q2(sum(Decimal(r["reported_cost_usd"]) for r in inf_rows))
    true_attr_inf = Decimal(str(gt["inference_reconciliation"]["true_attributed_inference_usd"]))
    reconstructed_naive_inf = q2(true_attr_inf + q_cost + trap1 + (rep_1k - true_1k))
    assert naive_inf == reconstructed_naive_inf, f"{naive_inf} != {reconstructed_naive_inf}"

    # 6. Trap 4: GPU PROMO_CREDIT sign-flip check
    compute_sum = q2(sum(Decimal(r["amount_usd"]) for r in gpu_rows if r["record_type"] == "COMPUTE_CHARGE"))
    credit_sum = q2(sum(Decimal(r["amount_usd"]) for r in gpu_rows if r["record_type"] == "PROMO_CREDIT"))
    naive_gpu = q2(sum(Decimal(r["amount_usd"]) for r in gpu_rows))
    net_gpu = q2(compute_sum - credit_sum)
    assert naive_gpu == q2(compute_sum + credit_sum)
    assert q2(naive_gpu - net_gpu) == q2(credit_sum * Decimal(2))
    assert float(net_gpu) == gt["gpu_reconciliation"]["true_net_gpu_billing_usd"]
    assert float(naive_gpu - net_gpu) == gt["gpu_reconciliation"]["trap4_credit_sign_overstatement_usd"]

    # 7. Team breakdown sums match attributed totals to the cent
    team_inf_sum = q2(sum(Decimal(str(v["inference_usd"])) for v in gt["team_breakdown"].values()))
    team_gpu_sum = q2(sum(Decimal(str(v["gpu_net_usd"])) for v in gt["team_breakdown"].values()))
    team_tot_sum = q2(sum(Decimal(str(v["total_usd"])) for v in gt["team_breakdown"].values()))
    assert team_inf_sum == true_attr_inf
    assert team_gpu_sum == net_gpu
    assert team_tot_sum == q2(true_attr_inf + net_gpu)
    assert float(team_tot_sum) == gt["combined_summary"]["true_attributed_ml_spend_usd"]

    # 8. Grand total identity
    grand_total = q2(true_attr_inf + q_cost + net_gpu)
    assert float(grand_total) == gt["combined_summary"]["true_grand_total_ml_spend_usd"]

    print("ALL 8 DETERMINISTIC ASSERTION GROUPS PASSED (100% EXACT MATCH TO THE CENT).")


if __name__ == "__main__":
    main()
