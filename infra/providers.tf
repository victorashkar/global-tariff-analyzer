# No credential is written here or in a .tfvars file: each provider reads its own environment variables.
#
# Snowflake: SNOWFLAKE_ORGANIZATION_NAME, SNOWFLAKE_ACCOUNT_NAME, SNOWFLAKE_USER and SNOWFLAKE_PASSWORD (or
# SNOWFLAKE_PRIVATE_KEY), with SNOWFLAKE_ROLE=ACCOUNTADMIN: only ACCOUNTADMIN may create a resource monitor.
# Unset SNOWFLAKE_ROLE again before running dbt, whose profile then defaults to TRANSFORMER.
provider "snowflake" {
  # The stage, file format and table resources are preview features in provider 1.0.5 and must be turned on by name.
  preview_features_enabled = ["snowflake_stage_resource", "snowflake_file_format_resource", "snowflake_table_resource"]
}

# Databricks: DATABRICKS_HOST and DATABRICKS_TOKEN (or DATABRICKS_CLIENT_ID and DATABRICKS_CLIENT_SECRET).
provider "databricks" {}
