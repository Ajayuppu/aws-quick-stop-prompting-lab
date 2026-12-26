# Custom Plugin Bundle: Verifiable Pipeline Kit (`verifiable-pipeline-kit`)

## Purpose
Instead of asking every engineer to re-prompt FinOps rules from scratch, we package all four reusable building blocks into a single installable **AWS Quick Custom Plugin** so any team in the organization can invoke the verified pipeline in one click.

## Bundled Components

| Component Type | Asset Name | Role in Bundle |
|---|---|---|
| **Agent Skill** | `pipeline-verifier` (`FINOPS-VAL-07`) | Codifies the 4 trap checks + `<= 0.1%` Athena tolerance rule |
| **Specialist Agent 1** | `sql-auditor-agent` | Reconciles S3/Athena ground truth across inference + GPU tables |
| **Specialist Agent 2** | `release-gatekeeper-agent` | Evaluates candidate report vs. ground truth and emits gate token |
| **Deterministic Flow** | `finops-cost-release-gate-flow` | Enforces hard `HALT_APP_UPDATE` vs. `APPROVE_APP_UPDATE` branch before Quick App write |

## Exposed Plugin Actions
1. **`audit_ml_spend`** — Runs `sql-auditor-agent` against `quick_pipeline_lab` and returns the reconciled attribution ledger.
2. **`validate_release_candidate`** — Executes `finops-cost-release-gate-flow` on a candidate draft report, returning either a blocked violation report (`HALT_APP_UPDATE`) or a live Quick App update confirmation (`APPROVE_APP_UPDATE`).

## Governance Guarantees
- Zero ad-hoc prompt drift: every invocation runs the exact same `FINOPS-VAL-07` skill and deterministic condition node.
- Complete audit trail: quarantined rows (`INF-0281`–`INF-0288`, `$19.98`) are never silently dropped.
- Portable across workspaces: share the plugin bundle with FinOps, ML Platform, and Finance teams without exposing raw S3 write credentials.
