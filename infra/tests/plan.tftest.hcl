# `terraform test` plans the configuration against mocked providers: no Snowflake account or Databricks workspace,
# no credential. It checks what the plan would create at the default sizes and that the variable validations
# refuse bad values; it cannot check that Snowflake or Databricks would accept the objects.

mock_provider "snowflake" {}
mock_provider "databricks" {}

run "defaults" {
  command = plan

  assert {
    condition     = snowflake_warehouse.tariff_wh.warehouse_size == "XSMALL" && snowflake_warehouse.tariff_wh.auto_suspend == 60
    error_message = "The warehouse is XSMALL and suspends after 60 idle seconds."
  }

  assert {
    condition     = snowflake_resource_monitor.tariff_wh.credit_quota == 10 && snowflake_resource_monitor.tariff_wh.frequency == "MONTHLY" && snowflake_resource_monitor.tariff_wh.suspend_trigger == 100
    error_message = "The monitor suspends the warehouse at 10 credits a month by default."
  }

  assert {
    condition     = join(",", sort(keys(snowflake_schema.layer))) == "MARTS,RAW,STAGING"
    error_message = "One schema per dbt layer."
  }

  assert {
    condition     = output.dbt_snowflake_env == { SNOWFLAKE_ROLE = "TRANSFORMER", SNOWFLAKE_WAREHOUSE = "TARIFF_WH", SNOWFLAKE_DATABASE = "TARIFF_HISTORY", SNOWFLAKE_SCHEMA = "STAGING" }
    error_message = "The dbt environment names the objects created here."
  }

  assert {
    condition     = output.dbt_vars.snowflake_stage == "raw.tariff_files"
    error_message = "The stage is the dbt var snowflake_stage."
  }

  assert {
    condition     = [for t in databricks_job.trade_by_code.task : t.task_key] == ["covered_shares", "ordinary_rates", "unit_values", "unit_values_hts8"]
    error_message = "Four tasks in the bundle's order."
  }

  assert {
    condition     = [for d in databricks_job.trade_by_code.task[3].depends_on : d.task_key] == ["unit_values"]
    error_message = "unit_values_hts8 runs after unit_values, which writes ordinary_rates.csv before it."
  }

  assert {
    condition     = databricks_job.trade_by_code.task[3].spark_python_task[0].python_file == "spark/jobs/unit_values_hts8.py" && join(" ", databricks_job.trade_by_code.task[3].spark_python_task[0].parameters) == "--base /Volumes/main/tariffatlas/data --partners {{job.parameters.partners}}"
    error_message = "unit_values_hts8 runs its entry point with the base path and the partner list."
  }

  assert {
    condition     = databricks_job.trade_by_code.job_cluster[0].new_cluster[0].num_workers == 1
    error_message = "One worker by default."
  }
}

run "a_bigger_cluster" {
  command = plan

  variables {
    databricks_num_workers = 4
    monthly_credit_quota   = 25
  }

  assert {
    condition     = databricks_job.trade_by_code.job_cluster[0].new_cluster[0].num_workers == 4 && snowflake_resource_monitor.tariff_wh.credit_quota == 25
    error_message = "The cluster and the quota follow their variables."
  }
}

run "no_workers_refused" {
  command = plan
  variables {
    databricks_num_workers = 0
  }
  expect_failures = [var.databricks_num_workers]
}

run "fractional_quota_refused" {
  command = plan
  variables {
    monthly_credit_quota = 2.5
  }
  expect_failures = [var.monthly_credit_quota]
}

run "path_outside_a_volume_refused" {
  command = plan
  variables {
    databricks_base_path = "/dbfs/tmp/data"
  }
  expect_failures = [var.databricks_base_path]
}

run "spark_3_runtime_refused" {
  command = plan
  variables {
    databricks_spark_version = "15.4.x-scala2.12"
  }
  expect_failures = [var.databricks_spark_version]
}
