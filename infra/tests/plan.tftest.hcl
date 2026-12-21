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
    condition     = [for t in databricks_job.trade_by_code.task : t.task_key] == ["covered_shares", "freight_by_code", "ordinary_rates", "unit_values", "unit_values_hts8", "list_sets", "covered_shares_hts10", "eu_listed_lines", "bound_rates", "usmca_claims_hts10", "bound_unit_aves"]
    error_message = "Eleven tasks in the bundle's order."
  }

  assert {
    condition     = [for d in databricks_job.trade_by_code.task[1].depends_on : d.task_key] == ["covered_shares"] && [for d in databricks_job.trade_by_code.task[2].depends_on : d.task_key] == ["freight_by_code"]
    error_message = "freight_by_code runs after covered_shares, and ordinary_rates after freight_by_code, whose ratios it reads."
  }

  assert {
    condition     = databricks_job.trade_by_code.task[1].spark_python_task[0].python_file == "spark/jobs/freight_by_code.py" && join(" ", databricks_job.trade_by_code.task[1].spark_python_task[0].parameters) == "--base /Volumes/main/tariffatlas/data --partners {{job.parameters.partners}}"
    error_message = "freight_by_code runs its entry point with the base path and the partner list."
  }

  assert {
    condition     = [for d in databricks_job.trade_by_code.task[4].depends_on : d.task_key] == ["unit_values"]
    error_message = "unit_values_hts8 runs after unit_values, which writes ordinary_rates.csv before it."
  }

  assert {
    condition     = databricks_job.trade_by_code.task[4].spark_python_task[0].python_file == "spark/jobs/unit_values_hts8.py" && join(" ", databricks_job.trade_by_code.task[4].spark_python_task[0].parameters) == "--base /Volumes/main/tariffatlas/data --partners {{job.parameters.partners}}"
    error_message = "unit_values_hts8 runs its entry point with the base path and the partner list."
  }

  assert {
    condition     = [for d in databricks_job.trade_by_code.task[5].depends_on : d.task_key] == ["covered_shares"]
    error_message = "list_sets waits for covered_shares alone and runs beside the other four."
  }

  assert {
    condition     = databricks_job.trade_by_code.task[5].spark_python_task[0].python_file == "spark/jobs/list_sets.py" && join(" ", databricks_job.trade_by_code.task[5].spark_python_task[0].parameters) == "--base /Volumes/main/tariffatlas/data --partners {{job.parameters.partners}}"
    error_message = "list_sets runs its entry point with the base path and the partner list."
  }

  assert {
    condition     = [for d in databricks_job.trade_by_code.task[6].depends_on : d.task_key] == ["covered_shares"]
    error_message = "covered_shares_hts10 rewrites the rows covered_shares wrote, so it waits for that task alone."
  }

  assert {
    condition     = databricks_job.trade_by_code.task[6].spark_python_task[0].python_file == "spark/jobs/covered_shares_hts10.py" && databricks_job.trade_by_code.task[6].spark_python_task[0].source == "GIT" && databricks_job.trade_by_code.task[6].job_cluster_key == "spark" && join(" ", databricks_job.trade_by_code.task[6].spark_python_task[0].parameters) == "--base /Volumes/main/tariffatlas/data --partners {{job.parameters.partners}} --chapters {{job.parameters.line_chapters}}"
    error_message = "covered_shares_hts10 runs its entry point from the checkout on the job cluster with the base path, the partner list and the chapters it reads by line."
  }

  assert {
    condition     = [for p in databricks_job.trade_by_code.parameter : p.name] == ["partners", "line_chapters"] && length(split(",", databricks_job.trade_by_code.parameter[1].default)) == 97 && startswith(databricks_job.trade_by_code.parameter[1].default, "01,02,03,") && endswith(databricks_job.trade_by_code.parameter[1].default, ",96,97")
    error_message = "The job parameter line_chapters names every chapter, 01 to 97, from the local census_all_chapters."
  }

  assert {
    condition     = length(databricks_job.trade_by_code.task[7].depends_on) == 0
    error_message = "eu_listed_lines reads no file another task writes, so it waits for none."
  }

  assert {
    condition     = databricks_job.trade_by_code.task[7].spark_python_task[0].python_file == "spark/jobs/eu_listed_lines.py" && databricks_job.trade_by_code.task[7].spark_python_task[0].source == "GIT" && databricks_job.trade_by_code.task[7].job_cluster_key == "spark" && join(" ", databricks_job.trade_by_code.task[7].spark_python_task[0].parameters) == "--base /Volumes/main/tariffatlas/data --partners {{job.parameters.partners}}"
    error_message = "eu_listed_lines runs its entry point from the checkout on the job cluster with the base path and the partner list."
  }

  assert {
    condition     = length(databricks_job.trade_by_code.task[8].depends_on) == 0
    error_message = "bound_rates reads no file another task writes, so it waits for none."
  }

  assert {
    condition     = databricks_job.trade_by_code.task[8].spark_python_task[0].python_file == "spark/jobs/bound_rates.py" && databricks_job.trade_by_code.task[8].spark_python_task[0].source == "GIT" && databricks_job.trade_by_code.task[8].job_cluster_key == "spark" && join(" ", databricks_job.trade_by_code.task[8].spark_python_task[0].parameters) == "--base /Volumes/main/tariffatlas/data --partners {{job.parameters.partners}}"
    error_message = "bound_rates runs its entry point from the checkout on the job cluster with the base path and the partner list."
  }

  assert {
    condition     = length(databricks_job.trade_by_code.task[9].depends_on) == 0
    error_message = "usmca_claims_hts10 reads no file another task writes, so it waits for none."
  }

  assert {
    condition     = databricks_job.trade_by_code.task[9].spark_python_task[0].python_file == "spark/jobs/usmca_claims_hts10.py" && databricks_job.trade_by_code.task[9].spark_python_task[0].source == "GIT" && databricks_job.trade_by_code.task[9].job_cluster_key == "spark" && join(" ", databricks_job.trade_by_code.task[9].spark_python_task[0].parameters) == "--base /Volumes/main/tariffatlas/data --partners {{job.parameters.partners}}"
    error_message = "usmca_claims_hts10 runs its entry point from the checkout on the job cluster with the base path and the partner list."
  }

  assert {
    condition     = length(databricks_job.trade_by_code.task[10].depends_on) == 0
    error_message = "bound_unit_aves reads no file another task writes, so it waits for none."
  }

  assert {
    condition     = databricks_job.trade_by_code.task[10].spark_python_task[0].python_file == "spark/jobs/bound_unit_aves.py" && databricks_job.trade_by_code.task[10].spark_python_task[0].source == "GIT" && databricks_job.trade_by_code.task[10].job_cluster_key == "spark" && join(" ", databricks_job.trade_by_code.task[10].spark_python_task[0].parameters) == "--base /Volumes/main/tariffatlas/data --partners {{job.parameters.partners}}"
    error_message = "bound_unit_aves runs its entry point from the checkout on the job cluster with the base path and the partner list."
  }

  assert {
    condition     = databricks_job.trade_by_code.job_cluster[0].new_cluster[0].num_workers == 1
    error_message = "One worker by default."
  }
}

run "the_refetched_partners" {
  command = plan

  # The 66 partners gaps.csv listed before the run of 12 December 2026, as the job parameter's default.
  variables {
    databricks_partners = "ABW,AFG,AZE,BDI,BEN,BLR,BLZ,BMU,BRB,BWA,CUB,CUW,CYP,DJI,EST,ETH,FLK,FRO,GEO,GNQ,GRD,GRL,KEN,KGZ,KNA,LBR,LCA,LSO,MDA,MDG,MHL,MKD,MMR,MNE,MNG,MOZ,MWI,NCL,PAN,PCN,PNG,PRI,PYF,RWA,SDN,SEN,SGS,SHN,SLE,SMR,SPM,SUR,SWZ,SYR,TCA,TGO,TKM,TLS,UKR,UZB,VGB,VIR,VUT,WLF,WSM,YEM"
  }

  assert {
    condition     = databricks_job.trade_by_code.parameter[0].default == var.databricks_partners && length(split(",", databricks_job.trade_by_code.parameter[0].default)) == 66
    error_message = "The job parameter partners takes the 66-partner list unchanged."
  }
}

run "partners_with_spaces_refused" {
  command = plan
  variables {
    databricks_partners = "GBR, FRA"
  }
  expect_failures = [var.databricks_partners]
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

# The table the monthly Census files land in, its file format and the grants on it: LOADER may only add rows,
# TRANSFORMER (the incremental model usmca_claims_monthly) may only read them.
run "census_months" {
  command = plan

  assert {
    condition     = snowflake_table.census_monthly.name == "CENSUS_MONTHLY" && snowflake_table.census_monthly.schema == "RAW"
    error_message = "The monthly Census files land in RAW.CENSUS_MONTHLY."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.census_monthly.column : c.name]) == "YEAR,MONTH,PARTNER,HS6,PROGRAM,RATE_PROVISION,KIND,VALUE_USD,DUTIABLE_USD,DUTY_USD"
    error_message = "The columns are those of data/census/usmca_monthly/*.csv, in its order (COPY INTO loads by position)."
  }

  assert {
    condition     = alltrue([for c in snowflake_table.census_monthly.column : !c.nullable]) && snowflake_table.census_monthly.column[3].type == "VARCHAR(6)"
    error_message = "No column may be null, and the code is text so that its leading zero stays."
  }

  assert {
    condition     = snowflake_file_format.census_csv.name == "TARIFF_CENSUS_CSV" && snowflake_file_format.census_csv.skip_header == 1 && snowflake_file_format.census_csv.error_on_column_count_mismatch == true
    error_message = "The monthly files skip their header and a line of another layout stops the load."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census.account_role_name == "TRANSFORMER" && toset(snowflake_grant_privileges_to_account_role.transformer_census.privileges) == toset(["SELECT"])
    error_message = "TRANSFORMER only reads the Census table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census.on_schema_object[0].object_type == "TABLE" && snowflake_grant_privileges_to_account_role.transformer_census.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_MONTHLY\""
    error_message = "The grant names the one table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.loader_census.account_role_name == "LOADER" && toset(snowflake_grant_privileges_to_account_role.loader_census.privileges) == toset(["INSERT", "SELECT"])
    error_message = "LOADER adds rows to the Census table and nothing more."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.file_format_usage["loader_census"].account_role_name == "LOADER" && !contains(keys(snowflake_grant_privileges_to_account_role.file_format_usage), "transformer_census")
    error_message = "Only LOADER uses the monthly files' format."
  }
}

# The table the monthly Census files by 10-digit number land in, its own file format and the grants on it: LOADER may
# only add rows, TRANSFORMER (stg_census_imports_hts10) may only read them.
run "census_monthly_hts10" {
  command = plan

  assert {
    condition     = snowflake_table.census_monthly_hts10.name == "CENSUS_MONTHLY_HTS10" && snowflake_table.census_monthly_hts10.schema == "RAW"
    error_message = "The monthly 10-digit files land in RAW.CENSUS_MONTHLY_HTS10."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.census_monthly_hts10.column : c.name]) == "YEAR,MONTH,PARTNER,HTS10,PROGRAM,RATE_PROVISION,KIND,VALUE_USD,DUTIABLE_USD,DUTY_USD"
    error_message = "The columns are those of data/census/usmca_monthly_hts10/*.csv, in its order (COPY INTO loads by position)."
  }

  assert {
    condition     = strcontains(snowflake_table.census_monthly_hts10.comment, "(chapters 40, 44, 70, 72, 73, 74, 76, 83, 84, 85, 87, 90, 94)")
    error_message = "The table names the 13 chapters of the steel, aluminum, truck, car and wood lists' 8- and 10-digit lines."
  }

  assert {
    condition     = alltrue([for c in snowflake_table.census_monthly_hts10.column : !c.nullable]) && snowflake_table.census_monthly_hts10.column[3].type == "VARCHAR(10)"
    error_message = "No column may be null, and the 10-digit number is text so that its leading zero stays."
  }

  assert {
    condition     = snowflake_file_format.census_monthly_hts10_csv.name == "TARIFF_CENSUS_MONTHLY_HTS10_CSV" && snowflake_file_format.census_monthly_hts10_csv.skip_header == 1 && snowflake_file_format.census_monthly_hts10_csv.error_on_column_count_mismatch == true
    error_message = "The file skips its header and a line of another layout stops the load."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.loader_census_monthly_hts10.account_role_name == "LOADER" && toset(snowflake_grant_privileges_to_account_role.loader_census_monthly_hts10.privileges) == toset(["INSERT", "SELECT"])
    error_message = "LOADER adds rows to the monthly 10-digit table and nothing more."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census_monthly_hts10.account_role_name == "TRANSFORMER" && toset(snowflake_grant_privileges_to_account_role.transformer_census_monthly_hts10.privileges) == toset(["SELECT"])
    error_message = "TRANSFORMER only reads the monthly 10-digit table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census_monthly_hts10.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_MONTHLY_HTS10\"" && snowflake_grant_privileges_to_account_role.loader_census_monthly_hts10.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_MONTHLY_HTS10\""
    error_message = "Both grants name the one table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.file_format_usage["loader_hts10_mon"].account_role_name == "LOADER" && !contains(keys(snowflake_grant_privileges_to_account_role.file_format_usage), "transformer_hts10_mon")
    error_message = "Only LOADER uses the monthly 10-digit files' format."
  }
}

# The table the monthly Census files of every chapter by 10-digit number land in, its own file format and the grants
# on it: LOADER may only add rows, TRANSFORMER (stg_census_imports_hts10_all) may only read them.
run "census_monthly_hts10_all" {
  command = plan

  assert {
    condition     = snowflake_table.census_monthly_hts10_all.name == "CENSUS_MONTHLY_HTS10_ALL" && snowflake_table.census_monthly_hts10_all.schema == "RAW"
    error_message = "The monthly 10-digit files of every chapter land in RAW.CENSUS_MONTHLY_HTS10_ALL."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.census_monthly_hts10_all.column : c.name]) == "YEAR,MONTH,PARTNER,HTS10,PROGRAM,RATE_PROVISION,KIND,VALUE_USD,DUTIABLE_USD,DUTY_USD"
    error_message = "The columns are those of data/census/usmca_monthly_hts10_all/*.csv, in its order (COPY INTO loads by position)."
  }

  assert {
    condition     = strcontains(snowflake_table.census_monthly_hts10_all.comment, "(chapters 01 to 97, 97 chapters)")
    error_message = "The table names the chapters of the local census_all_chapters: every chapter, 01 to 97."
  }

  assert {
    condition     = alltrue([for c in snowflake_table.census_monthly_hts10_all.column : !c.nullable]) && snowflake_table.census_monthly_hts10_all.column[3].type == "VARCHAR(10)"
    error_message = "No column may be null, and the 10-digit number is text so that its leading zero stays."
  }

  assert {
    condition     = snowflake_file_format.census_monthly_hts10_all_csv.name == "TARIFF_CENSUS_MONTHLY_HTS10_ALL_CSV" && snowflake_file_format.census_monthly_hts10_all_csv.skip_header == 1 && snowflake_file_format.census_monthly_hts10_all_csv.error_on_column_count_mismatch == true
    error_message = "The file skips its header and a line of another layout stops the load."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.loader_census_monthly_hts10_all.account_role_name == "LOADER" && toset(snowflake_grant_privileges_to_account_role.loader_census_monthly_hts10_all.privileges) == toset(["INSERT", "SELECT"])
    error_message = "LOADER adds rows to the table of every chapter and nothing more."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census_monthly_hts10_all.account_role_name == "TRANSFORMER" && toset(snowflake_grant_privileges_to_account_role.transformer_census_monthly_hts10_all.privileges) == toset(["SELECT"])
    error_message = "TRANSFORMER only reads the table of every chapter."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census_monthly_hts10_all.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_MONTHLY_HTS10_ALL\"" && snowflake_grant_privileges_to_account_role.loader_census_monthly_hts10_all.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_MONTHLY_HTS10_ALL\""
    error_message = "Both grants name the one table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.file_format_usage["loader_hts10_all"].account_role_name == "LOADER" && !contains(keys(snowflake_grant_privileges_to_account_role.file_format_usage), "transformer_hts10_all")
    error_message = "Only LOADER uses the format of the files of every chapter."
  }
}

# The table Census's import charges by country and 10-digit line land in, its own file format and the grants on it:
# LOADER may only add rows, TRANSFORMER (stg_census_charges) may only read them.
run "census_charges" {
  command = plan

  assert {
    condition     = snowflake_table.census_charges.name == "CENSUS_CHARGES" && snowflake_table.census_charges.schema == "RAW"
    error_message = "The Census charges land in RAW.CENSUS_CHARGES."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.census_charges.column : c.name]) == "PARTNER,YEAR,HTS10,CUSTOMS_USD,CHARGES_USD,CIF_USD"
    error_message = "The columns are those of data/census/charges_hts10.csv, in its order (COPY INTO loads by position)."
  }

  assert {
    condition     = alltrue([for c in snowflake_table.census_charges.column : !c.nullable]) && snowflake_table.census_charges.column[2].type == "VARCHAR(10)" && snowflake_table.census_charges.column[4].type == "NUMBER(18,0)"
    error_message = "No column may be null, the 10-digit number is text so that its leading zero stays, and the dollars are whole."
  }

  assert {
    condition     = snowflake_file_format.census_charges_csv.name == "TARIFF_CENSUS_CHARGES_CSV" && snowflake_file_format.census_charges_csv.skip_header == 1 && snowflake_file_format.census_charges_csv.error_on_column_count_mismatch == true
    error_message = "The file skips its header and a line of another layout stops the load."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.loader_census_charges.account_role_name == "LOADER" && toset(snowflake_grant_privileges_to_account_role.loader_census_charges.privileges) == toset(["INSERT", "SELECT"])
    error_message = "LOADER adds rows to the charges table and nothing more."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census_charges.account_role_name == "TRANSFORMER" && toset(snowflake_grant_privileges_to_account_role.transformer_census_charges.privileges) == toset(["SELECT"])
    error_message = "TRANSFORMER only reads the charges table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census_charges.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_CHARGES\"" && snowflake_grant_privileges_to_account_role.loader_census_charges.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_CHARGES\""
    error_message = "Both grants name the one table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.file_format_usage["loader_charges"].account_role_name == "LOADER" && !contains(keys(snowflake_grant_privileges_to_account_role.file_format_usage), "transformer_charges")
    error_message = "Only LOADER uses the charges file's format."
  }
}

# The table the Census 10-digit lines of chapters 44, 87 and 94 land in, its own file format and the grants on it:
# LOADER may only add rows, TRANSFORMER (stg_census_hts10) may only read them.
run "census_hts10" {
  command = plan

  assert {
    condition     = snowflake_table.census_hts10.name == "CENSUS_HTS10" && snowflake_table.census_hts10.schema == "RAW"
    error_message = "The Census 10-digit lines land in RAW.CENSUS_HTS10."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.census_hts10.column : c.name]) == "PARTNER,YEAR,HTS10,VALUE_USD"
    error_message = "The columns are those of data/census/imports_hts10_ch44_87_94.csv, in its order (COPY INTO loads by position)."
  }

  assert {
    condition     = alltrue([for c in snowflake_table.census_hts10.column : !c.nullable]) && snowflake_table.census_hts10.column[2].type == "VARCHAR(10)"
    error_message = "No column may be null, and the 10-digit number is text so that its leading zero stays."
  }

  assert {
    condition     = snowflake_file_format.census_hts10_csv.name == "TARIFF_CENSUS_HTS10_CSV" && snowflake_file_format.census_hts10_csv.skip_header == 1 && snowflake_file_format.census_hts10_csv.error_on_column_count_mismatch == true
    error_message = "The file skips its header and a line of another layout stops the load."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.loader_census_hts10.account_role_name == "LOADER" && toset(snowflake_grant_privileges_to_account_role.loader_census_hts10.privileges) == toset(["INSERT", "SELECT"])
    error_message = "LOADER adds rows to the 10-digit table and nothing more."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census_hts10.account_role_name == "TRANSFORMER" && toset(snowflake_grant_privileges_to_account_role.transformer_census_hts10.privileges) == toset(["SELECT"])
    error_message = "TRANSFORMER only reads the 10-digit table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census_hts10.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_HTS10\"" && snowflake_grant_privileges_to_account_role.loader_census_hts10.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_HTS10\""
    error_message = "Both grants name the one table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.file_format_usage["loader_hts10"].account_role_name == "LOADER" && !contains(keys(snowflake_grant_privileges_to_account_role.file_format_usage), "transformer_hts10")
    error_message = "Only LOADER uses the 10-digit file's format."
  }
}

# The table Comtrade's totals land in, its own file format and the grants on it: LOADER empties and refills it,
# TRANSFORMER (int_valuation_basis) only reads it.
run "comtrade_totals" {
  command = plan

  assert {
    condition     = snowflake_table.comtrade_totals.name == "COMTRADE_TOTALS" && snowflake_table.comtrade_totals.schema == "RAW"
    error_message = "Comtrade's totals land in RAW.COMTRADE_TOTALS."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.comtrade_totals.column : c.name]) == "PARTNER,PARTNER_CODE,YEAR,CIF_USD,FOB_USD"
    error_message = "The columns are those of data/comtrade/totals.csv, in its order (COPY INTO loads by position)."
  }

  assert {
    condition     = alltrue([for c in snowflake_table.comtrade_totals.column : !c.nullable]) && snowflake_table.comtrade_totals.column[3].type == "NUMBER(18,0)" && snowflake_table.comtrade_totals.column[4].type == "NUMBER(18,0)"
    error_message = "No column may be null, and both totals are whole dollars large enough for the world's trillions."
  }

  assert {
    condition     = snowflake_file_format.comtrade_totals_csv.name == "TARIFF_COMTRADE_TOTALS_CSV" && snowflake_file_format.comtrade_totals_csv.skip_header == 1 && snowflake_file_format.comtrade_totals_csv.error_on_column_count_mismatch == true
    error_message = "The file skips its header and a line of another layout stops the load."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.loader_comtrade_totals.account_role_name == "LOADER" && toset(snowflake_grant_privileges_to_account_role.loader_comtrade_totals.privileges) == toset(["INSERT", "SELECT", "TRUNCATE"])
    error_message = "LOADER empties and refills the totals table and nothing more: no DELETE, UPDATE or OWNERSHIP."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_comtrade_totals.account_role_name == "TRANSFORMER" && toset(snowflake_grant_privileges_to_account_role.transformer_comtrade_totals.privileges) == toset(["SELECT"])
    error_message = "TRANSFORMER only reads the totals table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_comtrade_totals.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"COMTRADE_TOTALS\"" && snowflake_grant_privileges_to_account_role.loader_comtrade_totals.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"COMTRADE_TOTALS\""
    error_message = "Both grants name the one table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.file_format_usage["loader_totals"].account_role_name == "LOADER" && !contains(keys(snowflake_grant_privileges_to_account_role.file_format_usage), "transformer_totals")
    error_message = "Only LOADER uses the totals file's format."
  }
}

# The table the UK's cars under the quota's subheadings land in month by month, its own file format and the grants on
# it: LOADER empties and refills it, TRANSFORMER (stg_census_quota_monthly) only reads it.
run "census_quota_monthly" {
  command = plan

  assert {
    condition     = snowflake_table.census_quota_monthly.name == "CENSUS_QUOTA_MONTHLY" && snowflake_table.census_quota_monthly.schema == "RAW"
    error_message = "The quota's months land in RAW.CENSUS_QUOTA_MONTHLY."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.census_quota_monthly.column : c.name]) == "HEADING,PARTNER,YEAR,MONTH,HTS10,UNIT1,QUANTITY1,VALUE_USD"
    error_message = "The columns are those of data/census/quota_monthly_hts10.csv, in its order (COPY INTO loads by position)."
  }

  assert {
    condition     = alltrue([for c in snowflake_table.census_quota_monthly.column : !c.nullable]) && snowflake_table.census_quota_monthly.column[4].type == "VARCHAR(10)" && snowflake_table.census_quota_monthly.column[6].type == "NUMBER(18,0)"
    error_message = "No column may be null, the 10-digit number is text so that its leading zero stays, and the vehicles are whole."
  }

  assert {
    condition     = snowflake_file_format.census_quota_monthly_csv.name == "TARIFF_CENSUS_QUOTA_MONTHLY_CSV" && snowflake_file_format.census_quota_monthly_csv.skip_header == 1 && snowflake_file_format.census_quota_monthly_csv.error_on_column_count_mismatch == true
    error_message = "The file skips its header and a line of another layout stops the load."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.loader_census_quota_monthly.account_role_name == "LOADER" && toset(snowflake_grant_privileges_to_account_role.loader_census_quota_monthly.privileges) == toset(["INSERT", "SELECT", "TRUNCATE"])
    error_message = "LOADER empties and refills the quota's months and nothing more: no DELETE, UPDATE or OWNERSHIP."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census_quota_monthly.account_role_name == "TRANSFORMER" && toset(snowflake_grant_privileges_to_account_role.transformer_census_quota_monthly.privileges) == toset(["SELECT"])
    error_message = "TRANSFORMER only reads the quota's months."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census_quota_monthly.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_QUOTA_MONTHLY\"" && snowflake_grant_privileges_to_account_role.loader_census_quota_monthly.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_QUOTA_MONTHLY\""
    error_message = "Both grants name the one table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.file_format_usage["loader_quota"].account_role_name == "LOADER" && !contains(keys(snowflake_grant_privileges_to_account_role.file_format_usage), "transformer_quota")
    error_message = "Only LOADER uses the quota months file's format."
  }
}

# The table the Spark step covered_shares_hts10's code shares land in, its own file format and the grants on it:
# LOADER empties and refills it, TRANSFORMER (stg_covered_share_codes) only reads it.
run "covered_share_codes" {
  command = plan

  assert {
    condition     = snowflake_table.covered_share_codes.name == "COVERED_SHARE_CODES" && snowflake_table.covered_share_codes.schema == "RAW"
    error_message = "The Spark code shares land in RAW.COVERED_SHARE_CODES."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.covered_share_codes.column : c.name]) == "PARTNER,YEAR,HEADING,HS6,BASIS,IMPORTS_USD,SUBHEADINGS,LISTED_SUBHEADINGS,EVEN_LISTED_SHARE,LINES,LINE_USD,LINE_LISTED_USD,LINE_LISTED_SHARE,LISTED_SHARE,CONDITIONAL_SHARE,FIRST_MONTH,LAST_MONTH"
    error_message = "The columns are those of data/comtrade/covered_share_codes.csv, in its order (COPY INTO loads by position)."
  }

  assert {
    condition     = [for c in snowflake_table.covered_share_codes.column : c.name if c.nullable] == ["LINE_LISTED_SHARE"] && snowflake_table.covered_share_codes.column[3].type == "VARCHAR(6)" && snowflake_table.covered_share_codes.column[4].type == "VARCHAR(14)"
    error_message = "Only the line share may be null (on the even split's rows), the code is text so that its leading zero stays, and the basis fits '10-digit lines'."
  }

  assert {
    condition     = snowflake_file_format.covered_share_codes_csv.name == "TARIFF_COVERED_SHARE_CODES_CSV" && snowflake_file_format.covered_share_codes_csv.skip_header == 1 && snowflake_file_format.covered_share_codes_csv.error_on_column_count_mismatch == true && snowflake_file_format.covered_share_codes_csv.empty_field_as_null == true
    error_message = "The file skips its header, a line of another layout stops the load, and an empty line share loads as NULL."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.loader_covered_share_codes.account_role_name == "LOADER" && toset(snowflake_grant_privileges_to_account_role.loader_covered_share_codes.privileges) == toset(["INSERT", "SELECT", "TRUNCATE"])
    error_message = "LOADER empties and refills the code shares and nothing more: no DELETE, UPDATE or OWNERSHIP."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_covered_share_codes.account_role_name == "TRANSFORMER" && toset(snowflake_grant_privileges_to_account_role.transformer_covered_share_codes.privileges) == toset(["SELECT"])
    error_message = "TRANSFORMER only reads the code shares."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_covered_share_codes.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"COVERED_SHARE_CODES\"" && snowflake_grant_privileges_to_account_role.loader_covered_share_codes.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"COVERED_SHARE_CODES\""
    error_message = "Both grants name the one table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.file_format_usage["loader_covered"].account_role_name == "LOADER" && !contains(keys(snowflake_grant_privileges_to_account_role.file_format_usage), "transformer_covered")
    error_message = "Only LOADER uses the code shares file's format."
  }
}

# The table the Spark job usmca_claims_hts10's claims by line land in, its own file format and the grants on it: LOADER
# empties and refills it, TRANSFORMER (stg_usmca_claims_hts10_spark) only reads it.
run "usmca_claims_hts10_spark" {
  command = plan

  assert {
    condition     = snowflake_table.usmca_claims_hts10_spark.name == "USMCA_CLAIMS_HTS10_SPARK" && snowflake_table.usmca_claims_hts10_spark.schema == "RAW"
    error_message = "The Spark claims by line land in RAW.USMCA_CLAIMS_HTS10_SPARK."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.usmca_claims_hts10_spark.column : c.name]) == "YEAR,MONTH,PARTNER,HTS10,HS6,IMPORTS_USD,CLAIMED_USD,CLAIMED_DUTIABLE_USD,PROGRAM_FREE_USD,DUTIABLE_USD"
    error_message = "The columns are those of data/census/usmca_claims_hts10_all.csv, in its order (COPY INTO loads by position)."
  }

  assert {
    condition     = length([for c in snowflake_table.usmca_claims_hts10_spark.column : c.name if c.nullable]) == 0 && snowflake_table.usmca_claims_hts10_spark.column[3].type == "VARCHAR(10)" && snowflake_table.usmca_claims_hts10_spark.column[4].type == "VARCHAR(6)" && snowflake_table.usmca_claims_hts10_spark.column[5].type == "NUMBER(18,2)"
    error_message = "No column may be null, the line and code are text so that their leading zeros stay, and the dollars keep their cents."
  }

  assert {
    condition     = snowflake_file_format.usmca_claims_hts10_spark_csv.name == "TARIFF_USMCA_CLAIMS_HTS10_SPARK_CSV" && snowflake_file_format.usmca_claims_hts10_spark_csv.skip_header == 1 && snowflake_file_format.usmca_claims_hts10_spark_csv.error_on_column_count_mismatch == true
    error_message = "The file skips its header and a line of another layout stops the load."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.loader_usmca_claims_hts10_spark.account_role_name == "LOADER" && toset(snowflake_grant_privileges_to_account_role.loader_usmca_claims_hts10_spark.privileges) == toset(["INSERT", "SELECT", "TRUNCATE"])
    error_message = "LOADER empties and refills the claims by line and nothing more: no DELETE, UPDATE or OWNERSHIP."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_usmca_claims_hts10_spark.account_role_name == "TRANSFORMER" && toset(snowflake_grant_privileges_to_account_role.transformer_usmca_claims_hts10_spark.privileges) == toset(["SELECT"])
    error_message = "TRANSFORMER only reads the claims by line."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_usmca_claims_hts10_spark.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"USMCA_CLAIMS_HTS10_SPARK\"" && snowflake_grant_privileges_to_account_role.loader_usmca_claims_hts10_spark.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"USMCA_CLAIMS_HTS10_SPARK\""
    error_message = "Both grants name the one table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.file_format_usage["loader_claims"].account_role_name == "LOADER" && !contains(keys(snowflake_grant_privileges_to_account_role.file_format_usage), "transformer_claims")
    error_message = "Only LOADER uses the claims file's format."
  }
}

# The table the Spark job bound_unit_aves' AVEs land in, its own file format and the grants on it: LOADER empties and
# refills it, TRANSFORMER (stg_bound_unit_aves_spark) only reads it.
run "bound_unit_aves_spark" {
  command = plan

  assert {
    condition     = snowflake_table.bound_unit_aves_spark.name == "BOUND_UNIT_AVES_SPARK" && snowflake_table.bound_unit_aves_spark.schema == "RAW"
    error_message = "The Spark AVEs land in RAW.BOUND_UNIT_AVES_SPARK."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.bound_unit_aves_spark.column : c.name]) == "PLACE,SCHEDULE,HS6,LINE,MATCHED,BOUND_TEXT,DUTY_PER_100KG,CURRENCY,YEAR,NATIONAL_PER_USD,VALUE_USD,NET_WGT_KG,NET_WGT_ESTIMATED,BASIS,UNIT_VALUE_PER_100KG,AVE,REASON"
    error_message = "The columns are those of data/wto/bound_unit_aves.csv, in its order (COPY INTO loads by position)."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.bound_unit_aves_spark.column : c.name if c.nullable]) == "NATIONAL_PER_USD,NET_WGT_KG,BASIS,UNIT_VALUE_PER_100KG,AVE,REASON" && snowflake_table.bound_unit_aves_spark.column[2].type == "VARCHAR(6)" && snowflake_table.bound_unit_aves_spark.column[3].type == "VARCHAR(12)"
    error_message = "Only what a line with no weight or no rate lacks may be null, and the code and line are text so that their leading zeros stay."
  }

  assert {
    condition     = snowflake_file_format.bound_unit_aves_spark_csv.name == "TARIFF_BOUND_UNIT_AVES_SPARK_CSV" && snowflake_file_format.bound_unit_aves_spark_csv.skip_header == 1 && snowflake_file_format.bound_unit_aves_spark_csv.error_on_column_count_mismatch == true && snowflake_file_format.bound_unit_aves_spark_csv.empty_field_as_null == true
    error_message = "The file skips its header, a line of another layout stops the load and an empty field is null."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.loader_bound_unit_aves_spark.account_role_name == "LOADER" && toset(snowflake_grant_privileges_to_account_role.loader_bound_unit_aves_spark.privileges) == toset(["INSERT", "SELECT", "TRUNCATE"])
    error_message = "LOADER empties and refills the AVEs and nothing more: no DELETE, UPDATE or OWNERSHIP."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_bound_unit_aves_spark.account_role_name == "TRANSFORMER" && toset(snowflake_grant_privileges_to_account_role.transformer_bound_unit_aves_spark.privileges) == toset(["SELECT"])
    error_message = "TRANSFORMER only reads the AVEs."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_bound_unit_aves_spark.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"BOUND_UNIT_AVES_SPARK\"" && snowflake_grant_privileges_to_account_role.loader_bound_unit_aves_spark.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"BOUND_UNIT_AVES_SPARK\""
    error_message = "Both grants name the one table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.file_format_usage["loader_aves"].account_role_name == "LOADER" && !contains(keys(snowflake_grant_privileges_to_account_role.file_format_usage), "transformer_aves")
    error_message = "Only LOADER uses the AVE file's format."
  }
}

# The table Eurostat's CN lines land in, its own file format and the grants on it: LOADER empties and refills it,
# TRANSFORMER (stg_eurostat_cn8) only reads it.
run "eurostat_cn8" {
  command = plan

  assert {
    condition     = snowflake_table.eurostat_cn8.name == "EUROSTAT_CN8" && snowflake_table.eurostat_cn8.schema == "RAW"
    error_message = "Eurostat's CN lines land in RAW.EUROSTAT_CN8."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.eurostat_cn8.column : c.name]) == "PARTNER,YEAR,CN8,HS6,VALUE_EUR"
    error_message = "The columns are those of data/eurostat/imports_from_us_cn8.csv, in its order (COPY INTO loads by position)."
  }

  assert {
    condition     = alltrue([for c in snowflake_table.eurostat_cn8.column : !c.nullable]) && snowflake_table.eurostat_cn8.column[2].type == "VARCHAR(8)" && snowflake_table.eurostat_cn8.column[3].type == "VARCHAR(6)"
    error_message = "No column may be null, and the codes are text so that their leading zero stays."
  }

  assert {
    condition     = snowflake_file_format.eurostat_cn8_csv.name == "TARIFF_EUROSTAT_CN8_CSV" && snowflake_file_format.eurostat_cn8_csv.skip_header == 1 && snowflake_file_format.eurostat_cn8_csv.error_on_column_count_mismatch == true
    error_message = "The file skips its header and a line of another layout stops the load."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.loader_eurostat_cn8.account_role_name == "LOADER" && toset(snowflake_grant_privileges_to_account_role.loader_eurostat_cn8.privileges) == toset(["INSERT", "SELECT", "TRUNCATE"])
    error_message = "LOADER empties and refills the CN lines and nothing more: no DELETE, UPDATE or OWNERSHIP."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_eurostat_cn8.account_role_name == "TRANSFORMER" && toset(snowflake_grant_privileges_to_account_role.transformer_eurostat_cn8.privileges) == toset(["SELECT"])
    error_message = "TRANSFORMER only reads the CN lines."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_eurostat_cn8.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"EUROSTAT_CN8\"" && snowflake_grant_privileges_to_account_role.loader_eurostat_cn8.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"EUROSTAT_CN8\""
    error_message = "Both grants name the one table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.file_format_usage["loader_eurostat"].account_role_name == "LOADER" && !contains(keys(snowflake_grant_privileges_to_account_role.file_format_usage), "transformer_eurostat")
    error_message = "Only LOADER uses the CN lines file's format."
  }
}

# The tables Census's export lines and totals land in, their one file format and the grants on them: LOADER empties
# and refills them, TRANSFORMER (stg_census_exports_sb8 and stg_census_exports_hs6) only reads them.
run "census_exports" {
  command = plan

  assert {
    condition     = snowflake_table.census_exports_sb8.name == "CENSUS_EXPORTS_SB8" && snowflake_table.census_exports_sb8.schema == "RAW" && snowflake_table.census_exports_hs6.name == "CENSUS_EXPORTS_HS6"
    error_message = "Census's Schedule B lines land in RAW.CENSUS_EXPORTS_SB8, its 6-digit totals in RAW.CENSUS_EXPORTS_HS6."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.census_exports_sb8.column : c.name]) == "PARTNER,YEAR,SB8,HS6,VALUE_USD" && join(",", [for c in snowflake_table.census_exports_hs6.column : c.name]) == "PARTNER,YEAR,HS6,VALUE_USD"
    error_message = "The columns are those of data/census/exports_sb8.csv and exports_hs6.csv, in their order (COPY INTO loads by position)."
  }

  assert {
    condition     = alltrue([for c in concat(snowflake_table.census_exports_sb8.column, snowflake_table.census_exports_hs6.column) : !c.nullable]) && snowflake_table.census_exports_sb8.column[2].type == "VARCHAR(8)" && snowflake_table.census_exports_hs6.column[2].type == "VARCHAR(6)"
    error_message = "No column may be null, and the codes are text so that their leading zero stays."
  }

  assert {
    condition     = snowflake_file_format.census_exports_csv.name == "TARIFF_CENSUS_EXPORTS_CSV" && snowflake_file_format.census_exports_csv.skip_header == 1 && snowflake_file_format.census_exports_csv.error_on_column_count_mismatch == true
    error_message = "The files skip their header and a line of another layout stops the load."
  }

  assert {
    condition     = alltrue([for g in snowflake_grant_privileges_to_account_role.loader_census_exports : g.account_role_name == "LOADER" && toset(g.privileges) == toset(["INSERT", "SELECT", "TRUNCATE"])]) && length(snowflake_grant_privileges_to_account_role.loader_census_exports) == 2
    error_message = "LOADER empties and refills both tables and nothing more: no DELETE, UPDATE or OWNERSHIP."
  }

  assert {
    condition     = alltrue([for g in snowflake_grant_privileges_to_account_role.transformer_census_exports : g.account_role_name == "TRANSFORMER" && toset(g.privileges) == toset(["SELECT"])]) && length(snowflake_grant_privileges_to_account_role.transformer_census_exports) == 2
    error_message = "TRANSFORMER only reads both tables."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census_exports["sb8"].on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_EXPORTS_SB8\"" && snowflake_grant_privileges_to_account_role.loader_census_exports["hs6"].on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_EXPORTS_HS6\""
    error_message = "Each grant names its one table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.file_format_usage["loader_exports"].account_role_name == "LOADER" && !contains(keys(snowflake_grant_privileges_to_account_role.file_format_usage), "transformer_exports")
    error_message = "Only LOADER uses the export files' format."
  }
}

# The table the UK's cars under the quota's subheadings land in month by month of the quota's own year, 2026, its own
# file format and the grants on it: LOADER empties and refills it, TRANSFORMER (stg_census_quota_year) only reads it.
run "census_quota_year" {
  command = plan

  assert {
    condition     = snowflake_table.census_quota_year.name == "CENSUS_QUOTA_YEAR" && snowflake_table.census_quota_year.schema == "RAW"
    error_message = "The quota's own year lands in RAW.CENSUS_QUOTA_YEAR."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.census_quota_year.column : c.name]) == "HEADING,PARTNER,YEAR,MONTH,HTS10,UNIT1,QUANTITY1,VALUE_USD"
    error_message = "The columns are those of data/census/quota_monthly_hts10_2026.csv, in its order (COPY INTO loads by position)."
  }

  assert {
    condition     = alltrue([for c in snowflake_table.census_quota_year.column : !c.nullable]) && snowflake_table.census_quota_year.column[4].type == "VARCHAR(10)" && snowflake_table.census_quota_year.column[6].type == "NUMBER(18,0)"
    error_message = "No column may be null, the 10-digit number is text so that its leading zero stays, and the vehicles are whole."
  }

  assert {
    condition     = snowflake_file_format.census_quota_year_csv.name == "TARIFF_CENSUS_QUOTA_YEAR_CSV" && snowflake_file_format.census_quota_year_csv.skip_header == 1 && snowflake_file_format.census_quota_year_csv.error_on_column_count_mismatch == true
    error_message = "The file skips its header and a line of another layout stops the load."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.loader_census_quota_year.account_role_name == "LOADER" && toset(snowflake_grant_privileges_to_account_role.loader_census_quota_year.privileges) == toset(["INSERT", "SELECT", "TRUNCATE"])
    error_message = "LOADER empties and refills the quota's own year and nothing more: no DELETE, UPDATE or OWNERSHIP."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census_quota_year.account_role_name == "TRANSFORMER" && toset(snowflake_grant_privileges_to_account_role.transformer_census_quota_year.privileges) == toset(["SELECT"])
    error_message = "TRANSFORMER only reads the quota's own year."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_census_quota_year.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_QUOTA_YEAR\"" && snowflake_grant_privileges_to_account_role.loader_census_quota_year.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"CENSUS_QUOTA_YEAR\""
    error_message = "Both grants name the one table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.file_format_usage["loader_quota_yr"].account_role_name == "LOADER" && !contains(keys(snowflake_grant_privileges_to_account_role.file_format_usage), "transformer_quota_yr")
    error_message = "Only LOADER uses the quota year file's format."
  }
}

# The table the WTO notices' product lines land in, its own file format and the grants on it: LOADER empties and
# refills it, TRANSFORMER (stg_wto_notice_lines) only reads it.
run "wto_notice_lines" {
  command = plan

  assert {
    condition     = snowflake_table.wto_notice_lines.name == "WTO_NOTICE_LINES" && snowflake_table.wto_notice_lines.schema == "RAW"
    error_message = "The WTO notices' lines land in RAW.WTO_NOTICE_LINES."
  }

  assert {
    condition     = join(",", [for c in snowflake_table.wto_notice_lines.column : c.name]) == "SYMBOL,MEMBER,ANNEX,CODE,LINE,HS6,EXTRA_RATE"
    error_message = "The columns are those of data/wto/notice_lines.csv, in its order (COPY INTO loads by position)."
  }

  assert {
    condition     = alltrue([for c in slice(snowflake_table.wto_notice_lines.column, 0, 6) : !c.nullable]) && snowflake_table.wto_notice_lines.column[6].nullable && snowflake_table.wto_notice_lines.column[5].type == "VARCHAR(6)"
    error_message = "Only the extra rate may be null (a notice that names none), and the 6-digit code is text so that its leading zero stays."
  }

  assert {
    condition     = snowflake_file_format.wto_notice_lines_csv.name == "TARIFF_WTO_NOTICE_LINES_CSV" && snowflake_file_format.wto_notice_lines_csv.skip_header == 1 && snowflake_file_format.wto_notice_lines_csv.error_on_column_count_mismatch == true && snowflake_file_format.wto_notice_lines_csv.empty_field_as_null == true
    error_message = "The file skips its header, reads a blank rate as null and a line of another layout stops the load."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.loader_wto_notice_lines.account_role_name == "LOADER" && toset(snowflake_grant_privileges_to_account_role.loader_wto_notice_lines.privileges) == toset(["INSERT", "SELECT", "TRUNCATE"])
    error_message = "LOADER empties and refills the lines table and nothing more: no DELETE, UPDATE or OWNERSHIP."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_wto_notice_lines.account_role_name == "TRANSFORMER" && toset(snowflake_grant_privileges_to_account_role.transformer_wto_notice_lines.privileges) == toset(["SELECT"])
    error_message = "TRANSFORMER only reads the lines table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.transformer_wto_notice_lines.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"WTO_NOTICE_LINES\"" && snowflake_grant_privileges_to_account_role.loader_wto_notice_lines.on_schema_object[0].object_name == "\"TARIFF_HISTORY\".\"RAW\".\"WTO_NOTICE_LINES\""
    error_message = "Both grants name the one table."
  }

  assert {
    condition     = snowflake_grant_privileges_to_account_role.file_format_usage["loader_wto"].account_role_name == "LOADER" && !contains(keys(snowflake_grant_privileges_to_account_role.file_format_usage), "transformer_wto")
    error_message = "Only LOADER uses the lines file's format."
  }
}
