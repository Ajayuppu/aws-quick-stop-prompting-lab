#!/usr/bin/env bash
# ============================================================================
# Deploy S3 bucket + Amazon Athena tables + run FINOPS-VAL-07 verification
# Root account, us-east-1, NO dates in AWS resource names.
# Usage:
#   BUCKET_NAME="aws-quick-bundle-pipeline-lab-<suffix>" ./scripts/deploy_aws.sh
# ============================================================================
set -euo pipefail

REGION="${AWS_REGION:-us-east-1}"
DATABASE="quick_pipeline_lab"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

if ! command -v aws >/dev/null 2>&1; then
  echo "ERROR: aws CLI is not installed or not on PATH." >&2
  exit 1
fi

echo "Verifying AWS credentials..."
aws sts get-caller-identity --region "${REGION}" >/dev/null

if [[ -z "${BUCKET_NAME:-}" ]]; then
  RAND_SUFFIX="$(LC_ALL=C tr -dc 'a-z0-9' </dev/urandom | head -c 6 || true)"
  BUCKET_NAME="aws-quick-bundle-pipeline-lab-${RAND_SUFFIX}"
fi

echo "Target S3 bucket (no dates): ${BUCKET_NAME} in ${REGION}"

if ! aws s3api head-bucket --bucket "${BUCKET_NAME}" 2>/dev/null; then
  aws s3api create-bucket --bucket "${BUCKET_NAME}" --region "${REGION}"
  aws s3api put-public-access-block \
    --bucket "${BUCKET_NAME}" \
    --public-access-block-configuration "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
fi

echo "Uploading raw CSV datasets to separate S3 prefixes..."
aws s3 cp "${ROOT_DIR}/dataset/inference_usage_logs.csv" "s3://${BUCKET_NAME}/raw/inference_usage_logs/inference_usage_logs.csv"
aws s3 cp "${ROOT_DIR}/dataset/gpu_cluster_billing.csv" "s3://${BUCKET_NAME}/raw/gpu_cluster_billing/gpu_cluster_billing.csv"
aws s3api put-object --bucket "${BUCKET_NAME}" --key "athena-results/" >/dev/null

run_athena_query() {
  local sql="$1"
  local qid
  qid="$(aws athena start-query-execution \
    --region "${REGION}" \
    --query-string "${sql}" \
    --result-configuration "OutputLocation=s3://${BUCKET_NAME}/athena-results/" \
    --query 'QueryExecutionId' \
    --output text)"

  while true; do
    local state
    state="$(aws athena get-query-execution \
      --region "${REGION}" \
      --query-execution-id "${qid}" \
      --query 'QueryExecution.Status.State' \
      --output text)"
    case "${state}" in
      SUCCEEDED) break ;;
      FAILED|CANCELLED)
        aws athena get-query-execution --region "${REGION}" --query-execution-id "${qid}" >&2
        return 1
        ;;
      *) sleep 2 ;;
    esac
  done
  echo "${qid}"
}

echo "Creating Athena database and external tables..."
run_athena_query "CREATE DATABASE IF NOT EXISTS ${DATABASE}" >/dev/null
run_athena_query "DROP TABLE IF EXISTS ${DATABASE}.inference_usage_logs" >/dev/null
run_athena_query "CREATE EXTERNAL TABLE ${DATABASE}.inference_usage_logs (
  request_batch_id STRING, service_team STRING, model_name STRING,
  pricing_unit STRING, token_volume BIGINT, unit_rate_usd DOUBLE,
  reported_cost_usd DOUBLE, region STRING, latency_ms INT
) ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
WITH SERDEPROPERTIES ('separatorChar' = ',', 'quoteChar' = '"', 'escapeChar' = '\\')
STORED AS TEXTFILE LOCATION 's3://${BUCKET_NAME}/raw/inference_usage_logs/'
TBLPROPERTIES ('skip.header.line.count' = '1')" >/dev/null

run_athena_query "DROP TABLE IF EXISTS ${DATABASE}.gpu_cluster_billing" >/dev/null
run_athena_query "CREATE EXTERNAL TABLE ${DATABASE}.gpu_cluster_billing (
  billing_record_id STRING, cluster_id STRING, service_team STRING,
  instance_type STRING, record_type STRING, gpu_hours INT,
  amount_usd DOUBLE, region STRING
) ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
WITH SERDEPROPERTIES ('separatorChar' = ',', 'quoteChar' = '"', 'escapeChar' = '\\')
STORED AS TEXTFILE LOCATION 's3://${BUCKET_NAME}/raw/gpu_cluster_billing/'
TBLPROPERTIES ('skip.header.line.count' = '1')" >/dev/null

echo "Deployment complete. Run sql/verification_queries.sql in Athena against database '${DATABASE}'."
echo "Remember to save your bucket name for cleanup: export BUCKET_NAME=${BUCKET_NAME}"
