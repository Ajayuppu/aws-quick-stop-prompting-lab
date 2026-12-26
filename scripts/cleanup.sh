#!/usr/bin/env bash
# ============================================================================
# Full Cleanup for quick_pipeline_lab (Athena tables + DB + S3 bucket)
# Usage:
#   BUCKET_NAME="aws-quick-bundle-pipeline-lab-<suffix>" ./scripts/cleanup.sh
# ============================================================================
set -euo pipefail

REGION="${AWS_REGION:-us-east-1}"
DATABASE="quick_pipeline_lab"

if [[ -z "${BUCKET_NAME:-}" ]]; then
  echo "ERROR: Set BUCKET_NAME before running cleanup.sh" >&2
  exit 1
fi

echo "Dropping Athena tables and database '${DATABASE}'..."
for stmt in \
  "DROP TABLE IF EXISTS ${DATABASE}.inference_usage_logs" \
  "DROP TABLE IF EXISTS ${DATABASE}.gpu_cluster_billing" \
  "DROP DATABASE IF EXISTS ${DATABASE}"; do
  aws athena start-query-execution \
    --region "${REGION}" \
    --query-string "${stmt}" \
    --result-configuration "OutputLocation=s3://${BUCKET_NAME}/athena-results/" >/dev/null
  sleep 2
done

echo "Emptying and deleting S3 bucket '${BUCKET_NAME}'..."
aws s3 rm "s3://${BUCKET_NAME}" --recursive --region "${REGION}"
aws s3api delete-bucket --bucket "${BUCKET_NAME}" --region "${REGION}"

echo "Cleanup complete. Remember to delete the AWS Quick Space, Skill, Agents, Flow, Plugin, and App in the AWS Quick console."
