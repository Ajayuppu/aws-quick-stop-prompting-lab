-- ============================================================================
-- Amazon Athena Setup for quick_pipeline_lab
-- Replace __BUCKET__ with your S3 bucket name (no dates in bucket name).
-- ============================================================================

CREATE DATABASE IF NOT EXISTS quick_pipeline_lab
COMMENT 'ML Inference & GPU Cost Attribution Verification Pipeline (FINOPS-VAL-07)';

DROP TABLE IF EXISTS quick_pipeline_lab.inference_usage_logs;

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
LOCATION 's3://__BUCKET__/raw/inference_usage_logs/'
TBLPROPERTIES ('skip.header.line.count' = '1');

DROP TABLE IF EXISTS quick_pipeline_lab.gpu_cluster_billing;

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
LOCATION 's3://__BUCKET__/raw/gpu_cluster_billing/'
TBLPROPERTIES ('skip.header.line.count' = '1');
