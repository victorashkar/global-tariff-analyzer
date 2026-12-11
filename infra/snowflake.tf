# The warehouse of the dbt project's snowflake target (warehouse/profiles.yml) with the least privileges:
#
#   LOADER       copies the stored files from the stage into RAW (dbt run-operation load_stored_files)
#   TRANSFORMER  dbt: reads RAW and the stage, creates tables and views in STAGING and MARTS
#   READER       Tableau and Power BI: reads MARTS, nothing else
#
# Snowflake keeps unquoted names in upper case, so the lower-case names in the dbt project (raw.tariff_files,
# marts) are these objects.

locals {
  database  = "TARIFF_HISTORY"
  warehouse = "TARIFF_WH"
  # One schema per dbt layer: the loaded files, the staging and intermediate models with the snapshots, the marts.
  schemas     = ["RAW", "STAGING", "MARTS"]
  stage       = "TARIFF_FILES"
  csv_format  = "TARIFF_CSV"
  json_format = "TARIFF_JSON"

  loader_role      = "LOADER"
  transformer_role = "TRANSFORMER"
  reader_role      = "READER"
}

resource "snowflake_database" "tariff_history" {
  name                        = local.database
  comment                     = "The dated tariff history built by the dbt project of warehouse/."
  data_retention_time_in_days = 1
}

resource "snowflake_schema" "layer" {
  for_each = toset(local.schemas)

  database = snowflake_database.tariff_history.name
  name     = each.key
  comment  = "dbt layer ${lower(each.key)}"
}

# Credits: a monitor that suspends the warehouse once the month's quota is used, so that a forgotten query loop
# cannot run up a bill.
resource "snowflake_resource_monitor" "tariff_wh" {
  name            = "${local.warehouse}_MONITOR"
  credit_quota    = var.monthly_credit_quota
  frequency       = "MONTHLY"
  start_timestamp = "IMMEDIATELY"

  notify_triggers           = [80]
  suspend_trigger           = 100
  suspend_immediate_trigger = 110
}

resource "snowflake_warehouse" "tariff_wh" {
  name           = local.warehouse
  comment        = "dbt builds and the dashboards' queries."
  warehouse_size = "XSMALL"
  # Suspended after 60 idle seconds (Snowflake bills at least 60 seconds each time it resumes), resumed by the
  # next query.
  auto_suspend        = 60
  auto_resume         = "true"
  initially_suspended = true
  resource_monitor    = snowflake_resource_monitor.tariff_wh.name
}

# The internal stage that holds a copy of data/ (the stored files and data/history/*.csv), and the two file
# formats COPY INTO reads them with (warehouse/macros/snowflake_stage.sql). CSV: header skipped, empty fields kept
# as '' (the models test for ''), only a quoted field may hold a comma.
resource "snowflake_stage" "tariff_files" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.stage
  comment  = "A copy of data/: put each file in the folder it has under data/."
}

resource "snowflake_file_format" "csv" {
  database                     = snowflake_database.tariff_history.name
  schema                       = snowflake_schema.layer["RAW"].name
  name                         = local.csv_format
  format_type                  = "CSV"
  skip_header                  = 1
  field_optionally_enclosed_by = "\""
  empty_field_as_null          = false
  null_if                      = []
  encoding                     = "UTF8"
}

resource "snowflake_file_format" "json" {
  database          = snowflake_database.tariff_history.name
  schema            = snowflake_schema.layer["RAW"].name
  name              = local.json_format
  format_type       = "JSON"
  strip_outer_array = true
}

# Roles. Each is granted to SYSADMIN, so that administrators see what the roles create; users are granted the
# roles by hand (GRANT ROLE READER TO USER ...), outside this configuration.
resource "snowflake_account_role" "loader" {
  name    = local.loader_role
  comment = "Copies the stored files from the stage into RAW."
}

resource "snowflake_account_role" "transformer" {
  name    = local.transformer_role
  comment = "dbt: reads RAW, builds STAGING and MARTS."
}

resource "snowflake_account_role" "reader" {
  name    = local.reader_role
  comment = "Tableau and Power BI: selects from MARTS only."
}

resource "snowflake_grant_account_role" "to_sysadmin" {
  for_each = {
    loader      = snowflake_account_role.loader.name
    transformer = snowflake_account_role.transformer.name
    reader      = snowflake_account_role.reader.name
  }

  role_name        = each.value
  parent_role_name = "SYSADMIN"
}

# Every role uses the warehouse and the database.
resource "snowflake_grant_privileges_to_account_role" "warehouse_usage" {
  for_each = {
    loader      = snowflake_account_role.loader.name
    transformer = snowflake_account_role.transformer.name
    reader      = snowflake_account_role.reader.name
  }

  account_role_name = each.value
  privileges        = ["USAGE"]
  on_account_object {
    object_type = "WAREHOUSE"
    object_name = snowflake_warehouse.tariff_wh.name
  }
}

resource "snowflake_grant_privileges_to_account_role" "database_usage" {
  for_each = {
    loader      = snowflake_account_role.loader.name
    transformer = snowflake_account_role.transformer.name
    reader      = snowflake_account_role.reader.name
  }

  account_role_name = each.value
  privileges        = ["USAGE"]
  on_account_object {
    object_type = "DATABASE"
    object_name = snowflake_database.tariff_history.name
  }
}

# LOADER: creates the tables of RAW and fills them from the stage.
resource "snowflake_grant_privileges_to_account_role" "loader_raw" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["USAGE", "CREATE TABLE"]
  on_schema {
    schema_name = "\"${local.database}\".\"RAW\""
  }
  depends_on = [snowflake_schema.layer]
}

resource "snowflake_grant_privileges_to_account_role" "loader_stage" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["READ", "WRITE"]
  on_schema_object {
    object_type = "STAGE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.stage}\""
  }
  depends_on = [snowflake_stage.tariff_files]
}

# TRANSFORMER: reads RAW and the stage (restore_history copies data/history/*.csv from it into STAGING) ...
resource "snowflake_grant_privileges_to_account_role" "transformer_raw" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["USAGE"]
  on_schema {
    schema_name = "\"${local.database}\".\"RAW\""
  }
  depends_on = [snowflake_schema.layer]
}

resource "snowflake_grant_privileges_to_account_role" "transformer_raw_tables" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    all {
      object_type_plural = "TABLES"
      in_schema          = "\"${local.database}\".\"RAW\""
    }
  }
  depends_on = [snowflake_schema.layer]
}

resource "snowflake_grant_privileges_to_account_role" "transformer_raw_future_tables" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    future {
      object_type_plural = "TABLES"
      in_schema          = "\"${local.database}\".\"RAW\""
    }
  }
  depends_on = [snowflake_schema.layer]
}

resource "snowflake_grant_privileges_to_account_role" "transformer_stage" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["READ"]
  on_schema_object {
    object_type = "STAGE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.stage}\""
  }
  depends_on = [snowflake_stage.tariff_files]
}

# Both loading roles use both file formats.
resource "snowflake_grant_privileges_to_account_role" "file_format_usage" {
  for_each = {
    loader_csv       = [snowflake_account_role.loader.name, local.csv_format]
    loader_json      = [snowflake_account_role.loader.name, local.json_format]
    transformer_csv  = [snowflake_account_role.transformer.name, local.csv_format]
    transformer_json = [snowflake_account_role.transformer.name, local.json_format]
  }

  account_role_name = each.value[0]
  privileges        = ["USAGE"]
  on_schema_object {
    object_type = "FILE FORMAT"
    object_name = "\"${local.database}\".\"RAW\".\"${each.value[1]}\""
  }
  depends_on = [snowflake_file_format.csv, snowflake_file_format.json]
}

# ... and builds STAGING and MARTS. It owns what it creates there, so it can replace its own tables and views.
resource "snowflake_grant_privileges_to_account_role" "transformer_build" {
  for_each = toset(["STAGING", "MARTS"])

  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["USAGE", "CREATE TABLE", "CREATE VIEW"]
  on_schema {
    schema_name = "\"${local.database}\".\"${each.key}\""
  }
  depends_on = [snowflake_schema.layer]
}

# READER: USAGE on the schema MARTS and SELECT on its tables and views, those there now and those dbt creates
# later. No grant on RAW or STAGING, and no privilege that writes.
resource "snowflake_grant_privileges_to_account_role" "reader_marts" {
  account_role_name = snowflake_account_role.reader.name
  privileges        = ["USAGE"]
  on_schema {
    schema_name = "\"${local.database}\".\"MARTS\""
  }
  depends_on = [snowflake_schema.layer]
}

resource "snowflake_grant_privileges_to_account_role" "reader_marts_objects" {
  for_each = toset(["TABLES", "VIEWS"])

  account_role_name = snowflake_account_role.reader.name
  privileges        = ["SELECT"]
  on_schema_object {
    all {
      object_type_plural = each.key
      in_schema          = "\"${local.database}\".\"MARTS\""
    }
  }
  depends_on = [snowflake_schema.layer]
}

resource "snowflake_grant_privileges_to_account_role" "reader_marts_future_objects" {
  for_each = toset(["TABLES", "VIEWS"])

  account_role_name = snowflake_account_role.reader.name
  privileges        = ["SELECT"]
  on_schema_object {
    future {
      object_type_plural = each.key
      in_schema          = "\"${local.database}\".\"MARTS\""
    }
  }
  depends_on = [snowflake_schema.layer]
}
