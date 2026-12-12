# What the dbt profile and the Databricks bundle need. None of these is a secret.

output "dbt_snowflake_env" {
  description = "Environment for dbt's snowflake target (warehouse/profiles.yml); these are also the profile's defaults. Add SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER and SNOWFLAKE_PASSWORD yourself."
  value = {
    SNOWFLAKE_ROLE      = snowflake_account_role.transformer.name
    SNOWFLAKE_WAREHOUSE = snowflake_warehouse.tariff_wh.name
    SNOWFLAKE_DATABASE  = snowflake_database.tariff_history.name
    SNOWFLAKE_SCHEMA    = snowflake_schema.layer["STAGING"].name
  }
}

output "dbt_vars" {
  description = "The dbt vars of the snowflake target (warehouse/dbt_project.yml): the schema of the loaded files and the stage."
  value = {
    snowflake_raw_schema = lower(snowflake_schema.layer["RAW"].name)
    snowflake_stage      = lower("${snowflake_schema.layer["RAW"].name}.${snowflake_stage.tariff_files.name}")
  }
}

output "schemas" {
  description = "The schema of each dbt layer."
  value       = { for name, schema in snowflake_schema.layer : lower(name) => schema.name }
}

output "roles" {
  description = "LOADER loads RAW from the stage, TRANSFORMER runs dbt, READER is for Tableau and Power BI (MARTS only)."
  value = {
    loader      = snowflake_account_role.loader.name
    transformer = snowflake_account_role.transformer.name
    reader      = snowflake_account_role.reader.name
  }
}

output "databricks_job_id" {
  description = "ID of the job trade_by_code, for `databricks jobs run-now`."
  value       = databricks_job.trade_by_code.id
}

output "databricks_job_url" {
  description = "Page of the job in the workspace."
  value       = databricks_job.trade_by_code.url
}

output "bundle_vars" {
  description = "The same sizes and volume as --var arguments of `databricks bundle deploy` (databricks.yml), for a team that deploys the bundle instead of this job."
  value = {
    base_path     = var.databricks_base_path
    spark_version = var.databricks_spark_version
    node_type_id  = var.databricks_node_type_id
    num_workers   = var.databricks_num_workers
    partners      = var.databricks_partners
  }
}
