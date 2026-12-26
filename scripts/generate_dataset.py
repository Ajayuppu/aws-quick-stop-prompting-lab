#!/usr/bin/env python3
"""
Generate deterministic ML Inference & GPU Cost Attribution datasets with 4 deliberate FinOps traps
for the AWS Quick Verifiable AI Pipeline guide (quick_pipeline_lab).

Zero PII, zero dates in AWS resource names, exact 2-decimal currency math.
"""
from __future__ import annotations

import csv
import json
import random
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATASET_DIR = BASE_DIR / "dataset"

VALID_TEAMS = [
    "search-ranking",
    "checkout-assistant",
    "fraud-scoring",
    "support-triage",
]

CORRUPTED_TEAMS = ["", "UNKNOWN_TEAM", "N/A"]

MODELS = [
    ("claude-sonnet-4", Decimal("3.00")),
    ("nova-pro-v1", Decimal("0.80")),
    ("llama-3-70b-instruct", Decimal("1.00")),
    ("titan-embed-v2", Decimal("0.20")),
]

REGIONS = ["us-east-1", "us-west-2"]

GPU_INSTANCES = [
    ("p5.48xlarge", Decimal("98.32")),
    ("p4d.24xlarge", Decimal("32.77")),
    ("g6e.12xlarge", Decimal("10.49")),
    ("g5.4xlarge", Decimal("1.62")),
]


def q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def generate_inference_logs(rng: random.Random) -> list[dict]:
    rows: list[dict] = []

    # 280 valid unique batches (INF-0001 .. INF-0280)
    # 40 of them (every 7th batch: indices 6, 13, ..., 279) trigger Trap 2 (PER_1K_TOKENS 1000x overstatement)
    unique_valid_rows: list[dict] = []
    for i in range(1, 281):
        batch_id = f"INF-{i:04d}"
        team = VALID_TEAMS[(i - 1) % len(VALID_TEAMS)]
        model_name, rate_per_1m = MODELS[rng.randrange(len(MODELS))]
        # Multiples of 100,000 tokens -> exact 2-decimal math when multiplied by rate_per_1m / 1,000,000
        token_volume = rng.randint(5, 60) * 100_000
        region = REGIONS[i % 2]
        latency_ms = rng.randint(140, 1850)

        true_cost = q2((Decimal(token_volume) / Decimal(1_000_000)) * rate_per_1m)

        if i % 7 == 0:
            # Trap 2: Legacy emitter tagged PER_1K_TOKENS and divided by 1,000 instead of 1,000,000 (1000x inflation)
            pricing_unit = "PER_1K_TOKENS"
            reported_cost = q2(true_cost * Decimal(1000))
        else:
            pricing_unit = "PER_1M_TOKENS"
            reported_cost = true_cost

        row = {
            "request_batch_id": batch_id,
            "service_team": team,
            "model_name": model_name,
            "pricing_unit": pricing_unit,
            "token_volume": token_volume,
            "unit_rate_usd": f"{rate_per_1m:.2f}",
            "reported_cost_usd": f"{reported_cost:.2f}",
            "region": region,
            "latency_ms": latency_ms,
        }
        unique_valid_rows.append(row)
        rows.append(row)

    # Trap 1: 24 duplicate retry rows (exact duplicate request_batch_id from clean PER_1M_TOKENS rows)
    clean_per_1m_rows = [r for r in unique_valid_rows if r["pricing_unit"] == "PER_1M_TOKENS"]
    for dup_src in clean_per_1m_rows[:24]:
        dup_row = dict(dup_src)
        dup_row["latency_ms"] = dup_src["latency_ms"] + rng.randint(15, 95)
        rows.append(dup_row)

    # Trap 3: 8 corrupted/null service_team rows (INF-0281 .. INF-0288)
    for j in range(1, 9):
        batch_id = f"INF-{280 + j:04d}"
        corrupted_team = CORRUPTED_TEAMS[(j - 1) % len(CORRUPTED_TEAMS)]
        model_name, rate_per_1m = MODELS[(j - 1) % len(MODELS)]
        token_volume = rng.randint(10, 45) * 100_000
        true_cost = q2((Decimal(token_volume) / Decimal(1_000_000)) * rate_per_1m)
        rows.append({
            "request_batch_id": batch_id,
            "service_team": corrupted_team,
            "model_name": model_name,
            "pricing_unit": "PER_1M_TOKENS",
            "token_volume": token_volume,
            "unit_rate_usd": f"{rate_per_1m:.2f}",
            "reported_cost_usd": f"{true_cost:.2f}",
            "region": REGIONS[j % 2],
            "latency_ms": rng.randint(210, 1400),
        })

    # Shuffle deterministically so traps are interleaved realistically
    rng.shuffle(rows)
    return rows


def generate_gpu_billing(rng: random.Random) -> list[dict]:
    rows: list[dict] = []

    # 104 COMPUTE_CHARGE rows (GPU-0001 .. GPU-0104)
    for i in range(1, 105):
        rec_id = f"GPU-{i:04d}"
        team = VALID_TEAMS[(i - 1) % len(VALID_TEAMS)]
        cluster_id = f"ml-cluster-{team.split('-')[0]}-{(i % 2) + 1:02d}"
        instance_type, hourly_rate = GPU_INSTANCES[((i - 1) + ((i - 1) // len(VALID_TEAMS))) % len(GPU_INSTANCES)]
        gpu_hours = rng.randint(4, 24)
        amount = q2(Decimal(gpu_hours) * hourly_rate)
        rows.append({
            "billing_record_id": rec_id,
            "cluster_id": cluster_id,
            "service_team": team,
            "instance_type": instance_type,
            "record_type": "COMPUTE_CHARGE",
            "gpu_hours": gpu_hours,
            "amount_usd": f"{amount:.2f}",
            "region": REGIONS[i % 2],
        })

    # Trap 4: 16 PROMO_CREDIT rows stored as POSITIVE numbers in amount_usd (GPU-0105 .. GPU-0120)
    credit_amounts = [
        Decimal("450.00"), Decimal("625.00"), Decimal("300.00"), Decimal("520.00"),
        Decimal("480.00"), Decimal("710.00"), Decimal("390.00"), Decimal("550.00"),
        Decimal("425.00"), Decimal("680.00"), Decimal("360.00"), Decimal("495.00"),
        Decimal("510.00"), Decimal("640.00"), Decimal("340.00"), Decimal("575.00"),
    ]
    for k, credit in enumerate(credit_amounts, start=1):
        rec_id = f"GPU-{104 + k:04d}"
        team = VALID_TEAMS[(k - 1) % len(VALID_TEAMS)]
        cluster_id = f"ml-cluster-{team.split('-')[0]}-01"
        instance_type = GPU_INSTANCES[(k - 1) % len(GPU_INSTANCES)][0]
        rows.append({
            "billing_record_id": rec_id,
            "cluster_id": cluster_id,
            "service_team": team,
            "instance_type": instance_type,
            "record_type": "PROMO_CREDIT",
            "gpu_hours": 0,
            "amount_usd": f"{credit:.2f}",
            "region": "us-east-1",
        })

    rng.shuffle(rows)
    return rows


def compute_ground_truth(inf_rows: list[dict], gpu_rows: list[dict]) -> dict:
    # --- Inference logs ---
    naive_inference_sum = sum(Decimal(r["reported_cost_usd"]) for r in inf_rows)

    # Deduplicate by request_batch_id (keep first deterministic record; values for cost/unit/tokens are identical)
    seen: dict[str, dict] = {}
    duplicate_rows: list[dict] = []
    for r in inf_rows:
        bid = r["request_batch_id"]
        if bid in seen:
            duplicate_rows.append(r)
        else:
            seen[bid] = r

    deduped_inf = list(seen.values())
    trap1_duplicate_inflation = sum(Decimal(r["reported_cost_usd"]) for r in duplicate_rows)

    # Unit normalization to PER_1M_TOKENS
    trap2_rows = [r for r in deduped_inf if r["pricing_unit"] == "PER_1K_TOKENS"]
    trap2_reported_sum = sum(Decimal(r["reported_cost_usd"]) for r in trap2_rows)
    trap2_true_sum = sum(
        q2((Decimal(r["token_volume"]) / Decimal(1_000_000)) * Decimal(r["unit_rate_usd"]))
        for r in trap2_rows
    )
    trap2_unit_inflation = trap2_reported_sum - trap2_true_sum

    # Team attribution + Trap 3 quarantine
    valid_team_set = set(VALID_TEAMS)
    inf_by_team: dict[str, Decimal] = {t: Decimal("0.00") for t in VALID_TEAMS}
    quarantined_rows: list[dict] = []
    quarantined_cost = Decimal("0.00")

    for r in deduped_inf:
        true_cost = q2((Decimal(r["token_volume"]) / Decimal(1_000_000)) * Decimal(r["unit_rate_usd"]))
        team = r["service_team"].strip()
        if team not in valid_team_set:
            quarantined_rows.append(r)
            quarantined_cost += true_cost
        else:
            inf_by_team[team] += true_cost

    true_attributed_inference = sum(inf_by_team.values(), Decimal("0.00"))
    true_total_inference = true_attributed_inference + quarantined_cost

    # --- GPU cluster billing ---
    naive_gpu_sum = sum(Decimal(r["amount_usd"]) for r in gpu_rows)
    gpu_compute_rows = [r for r in gpu_rows if r["record_type"] == "COMPUTE_CHARGE"]
    gpu_credit_rows = [r for r in gpu_rows if r["record_type"] == "PROMO_CREDIT"]

    gpu_compute_total = sum(Decimal(r["amount_usd"]) for r in gpu_compute_rows)
    gpu_credit_total = sum(Decimal(r["amount_usd"]) for r in gpu_credit_rows)
    true_net_gpu = gpu_compute_total - gpu_credit_total
    trap4_credit_sign_overstatement = naive_gpu_sum - true_net_gpu  # equals 2 * gpu_credit_total

    gpu_by_team: dict[str, Decimal] = {t: Decimal("0.00") for t in VALID_TEAMS}
    for r in gpu_rows:
        amt = Decimal(r["amount_usd"])
        if r["record_type"] == "PROMO_CREDIT":
            gpu_by_team[r["service_team"]] -= amt
        else:
            gpu_by_team[r["service_team"]] += amt

    # --- Combined totals ---
    naive_combined = naive_inference_sum + naive_gpu_sum
    true_attributed_combined = true_attributed_inference + true_net_gpu
    true_grand_total = true_total_inference + true_net_gpu

    team_breakdown = {}
    for t in VALID_TEAMS:
        team_breakdown[t] = {
            "inference_usd": float(q2(inf_by_team[t])),
            "gpu_net_usd": float(q2(gpu_by_team[t])),
            "total_usd": float(q2(inf_by_team[t] + gpu_by_team[t])),
        }

    return {
        "pipeline_id": "quick_pipeline_lab",
        "policy_id": "FINOPS-VAL-07",
        "tolerance_pct": 0.1,
        "row_counts": {
            "inference_raw_rows": len(inf_rows),
            "inference_unique_batches": len(deduped_inf),
            "inference_duplicate_retry_rows": len(duplicate_rows),
            "inference_per_1k_mismatch_rows": len(trap2_rows),
            "inference_quarantined_rows": len(quarantined_rows),
            "gpu_raw_rows": len(gpu_rows),
            "gpu_compute_charge_rows": len(gpu_compute_rows),
            "gpu_promo_credit_rows": len(gpu_credit_rows),
        },
        "inference_reconciliation": {
            "naive_reported_sum_usd": float(q2(naive_inference_sum)),
            "trap1_duplicate_retry_inflation_usd": float(q2(trap1_duplicate_inflation)),
            "trap2_unit_mismatch_reported_usd": float(q2(trap2_reported_sum)),
            "trap2_unit_mismatch_true_usd": float(q2(trap2_true_sum)),
            "trap2_unit_mismatch_inflation_usd": float(q2(trap2_unit_inflation)),
            "trap3_quarantined_inference_usd": float(q2(quarantined_cost)),
            "true_attributed_inference_usd": float(q2(true_attributed_inference)),
            "true_total_inference_usd": float(q2(true_total_inference)),
        },
        "gpu_reconciliation": {
            "naive_sum_usd": float(q2(naive_gpu_sum)),
            "compute_charges_usd": float(q2(gpu_compute_total)),
            "promo_credits_usd": float(q2(gpu_credit_total)),
            "trap4_credit_sign_overstatement_usd": float(q2(trap4_credit_sign_overstatement)),
            "true_net_gpu_billing_usd": float(q2(true_net_gpu)),
        },
        "combined_summary": {
            "naive_total_ml_spend_usd": float(q2(naive_combined)),
            "true_attributed_ml_spend_usd": float(q2(true_attributed_combined)),
            "true_grand_total_ml_spend_usd": float(q2(true_grand_total)),
            "total_overstatement_vs_grand_total_usd": float(q2(naive_combined - true_grand_total)),
            "total_overstatement_vs_attributed_usd": float(q2(naive_combined - true_attributed_combined)),
        },
        "team_breakdown": team_breakdown,
        "quarantined_batch_ids": sorted(r["request_batch_id"] for r in quarantined_rows),
    }


def main() -> None:
    DATASET_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(4207)

    inf_rows = generate_inference_logs(rng)
    gpu_rows = generate_gpu_billing(rng)

    inf_path = DATASET_DIR / "inference_usage_logs.csv"
    with inf_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "request_batch_id",
                "service_team",
                "model_name",
                "pricing_unit",
                "token_volume",
                "unit_rate_usd",
                "reported_cost_usd",
                "region",
                "latency_ms",
            ],
        )
        writer.writeheader()
        writer.writerows(inf_rows)

    gpu_path = DATASET_DIR / "gpu_cluster_billing.csv"
    with gpu_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "billing_record_id",
                "cluster_id",
                "service_team",
                "instance_type",
                "record_type",
                "gpu_hours",
                "amount_usd",
                "region",
            ],
        )
        writer.writeheader()
        writer.writerows(gpu_rows)

    gt = compute_ground_truth(inf_rows, gpu_rows)
    gt_path = DATASET_DIR / "ground_truth.json"
    gt_path.write_text(json.dumps(gt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(gt, indent=2))


if __name__ == "__main__":
    main()
