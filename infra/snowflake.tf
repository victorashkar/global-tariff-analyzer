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
  # The table the monthly Census files land in, one COPY INTO per new file (dbt run-operation load_census_months),
  # and its file format. The dbt source census_monthly reads it; the incremental model usmca_claims_monthly takes
  # in only the months it does not hold.
  census_table  = "CENSUS_MONTHLY"
  census_format = "TARIFF_CENSUS_CSV"
  # The table the Census 10-digit lines of chapters 44, 87 and 94 land in (dbt run-operation load_census_hts10),
  # and its file format. The dbt source census_hts10 reads it; the models mark each line on the passenger-vehicle
  # and wood-product lists or not.
  census_hts10_table  = "CENSUS_HTS10"
  census_hts10_format = "TARIFF_CENSUS_HTS10_CSV"
  # The table the monthly Census files by 10-digit number land in (dbt run-operation load_census_months_hts10), and
  # its file format. The dbt source census_monthly_hts10 reads it; the incremental model usmca_claims_monthly_hts10
  # takes in only its new months.
  census_monthly_hts10_table  = "CENSUS_MONTHLY_HTS10"
  census_monthly_hts10_format = "TARIFF_CENSUS_MONTHLY_HTS10_CSV"
  # The chapters those files hold: every chapter where the car and wood lists (US notes 33(b), 37), the steel and
  # aluminum derivatives (note 16(c)) and the truck lists (note 38(b), (c), (i)) name lines of 8 and 10 digits
  # (census.CLAIM_CHAPTERS and the dbt var usmca_line_chapters; tests/test_infra.py keeps the three equal). Each
  # month's file holds every line of these chapters, about 15,000 rows, so a COPY INTO of a new month reads one file.
  census_line_chapters = ["40", "44", "70", "72", "73", "74", "76", "83", "84", "85", "87", "90", "94"]
  # The table the monthly Census files by 10-digit number in every chapter land in, the latest 12 months (dbt
  # run-operation load_census_months_hts10_all), and its file format. The dbt source census_monthly_hts10_all reads it;
  # int_note52_line_shares measures note 52's lists on its lines, so the covered shares of Canada and Mexico are read
  # by line in every chapter instead of splitting a code evenly over its subheadings.
  census_hts10_all_table  = "CENSUS_MONTHLY_HTS10_ALL"
  census_hts10_all_format = "TARIFF_CENSUS_MONTHLY_HTS10_ALL_CSV"
  # The chapters those files hold and the Databricks task covered_shares_hts10 reads by line: 01 to 97, every chapter
  # of the schedule (77 is reserved and has no line). census.ALL_CHAPTERS in Python; the job parameter line_chapters
  # of databricks.tf defaults to this list and the bundle's variable line_chapters names the same chapters
  # (tests/test_infra.py and tests/test_databricks_bundle.py keep them equal). About 29,000 rows a month.
  census_all_chapters = [for n in range(1, 98) : format("%02d", n)]
  # The table Census's import charges by country and 10-digit line land in (dbt run-operation load_census_charges),
  # and its file format. The dbt source census_charges reads it; freight_by_code gives each partner and 6-digit code
  # its own FOB / CIF from it.
  census_charges_table  = "CENSUS_CHARGES"
  census_charges_format = "TARIFF_CENSUS_CHARGES_CSV"
  # The table Comtrade's totals over all goods at CIF and at FOB land in (dbt run-operation load_comtrade_totals),
  # and its file format. The dbt source comtrade_totals reads it; int_valuation_basis takes each partner's FOB / CIF
  # from it, which the coverage report and the AVEs are scaled by.
  comtrade_totals_table  = "COMTRADE_TOTALS"
  comtrade_totals_format = "TARIFF_COMTRADE_TOTALS_CSV"
  # The table the UK's cars under the quota's subheadings land in month by month (dbt run-operation
  # load_census_quota_monthly), and its file format. The dbt source census_quota_monthly reads it; quota_fill_monthly
  # fills note 33(i)'s quota from it in order of entry, 25,000 a quarter and 100,000 a year.
  census_quota_monthly_table  = "CENSUS_QUOTA_MONTHLY"
  census_quota_monthly_format = "TARIFF_CENSUS_QUOTA_MONTHLY_CSV"
  # The same lines month by month of the quota's own year, 2026, through the latest month Census has published (dbt
  # run-operation load_census_quota_year). The dbt source census_quota_year reads it; quota_fill_monthly fills the
  # quota with these months and takes 2025's only for the months not yet published.
  census_quota_year_table  = "CENSUS_QUOTA_YEAR"
  census_quota_year_format = "TARIFF_CENSUS_QUOTA_YEAR_CSV"
  # The table the Spark step covered_shares_hts10's shares of note 52's lists by code land in (dbt run-operation
  # load_covered_share_codes), and its file format. The dbt source covered_share_codes reads it; a dbt test holds its
  # line shares to int_note52_code_shares. Each row is marked by its basis, '10-digit lines' or 'even split'.
  covered_share_codes_table  = "COVERED_SHARE_CODES"
  covered_share_codes_format = "TARIFF_COVERED_SHARE_CODES_CSV"
  # The table the Spark job usmca_claims_hts10's sums of Canada's and Mexico's claims by month and 10-digit line in every
  # chapter land in (dbt run-operation load_usmca_claims_hts10_spark), and its file format. The dbt source
  # usmca_claims_hts10_spark reads it; a dbt test holds it to usmca_claims_monthly_hts10_all within a cent.
  usmca_claims_spark_table  = "USMCA_CLAIMS_HTS10_SPARK"
  usmca_claims_spark_format = "TARIFF_USMCA_CLAIMS_HTS10_SPARK_CSV"
  # The table the Spark job bound_unit_aves' ad valorem equivalents of Switzerland's bound duties per 100 kg land in
  # (dbt run-operation load_bound_unit_aves_spark), and its file format. The dbt source bound_unit_aves_spark reads it;
  # a dbt test holds it to int_bound_unit_aves within a cent.
  bound_unit_aves_table  = "BOUND_UNIT_AVES_SPARK"
  bound_unit_aves_format = "TARIFF_BOUND_UNIT_AVES_SPARK_CSV"
  # The table the product lines of the WTO notices against US goods land in (dbt run-operation load_wto_notice_lines),
  # and its file format. The dbt source wto_notice_lines reads it; the mart partner_measures_on_us matches each line's
  # 6-digit code to US exports.
  wto_notice_lines_table  = "WTO_NOTICE_LINES"
  wto_notice_lines_format = "TARIFF_WTO_NOTICE_LINES_CSV"
  # The table each EU member's imports from the US by 8-digit CN line land in (Eurostat's Comext; dbt run-operation
  # load_eurostat_cn8), and its file format. The dbt source eurostat_cn8 reads it; the mart partner_measures_on_us
  # counts only the share of a listed code's euros its printed lines hold.
  eurostat_cn8_table  = "EUROSTAT_CN8"
  eurostat_cn8_format = "TARIFF_EUROSTAT_CN8_CSV"
  # The tables US exports to each EU member land in, by 8-digit Schedule B line and by 6-digit code (Census's export
  # file; dbt run-operation load_census_exports), and their one file format. The dbt sources census_exports_sb8 and
  # census_exports_hs6 read them; the mart partner_measures_on_us reads the listed share on the US side off the lines,
  # and a dbt test holds the lines to the 6-digit totals to the dollar.
  census_exports_sb8_table = "CENSUS_EXPORTS_SB8"
  census_exports_hs6_table = "CENSUS_EXPORTS_HS6"
  census_exports_format    = "TARIFF_CENSUS_EXPORTS_CSV"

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

# The monthly Census files (data/census/usmca_monthly/YYYY-MM.csv, put in the stage under census/usmca_monthly/).
# Unlike the other stored files, which LOADER replaces whole on each load, this table only grows: each COPY INTO
# adds the files it has not loaded before (Snowflake keeps which files a table has loaded), so a new month's file is
# the only one read. Its columns are typed, and the format refuses a line with too many or too few fields or a
# blank number, so a file of another layout stops the load instead of landing as text.
resource "snowflake_file_format" "census_csv" {
  database                       = snowflake_database.tariff_history.name
  schema                         = snowflake_schema.layer["RAW"].name
  name                           = local.census_format
  format_type                    = "CSV"
  skip_header                    = 1
  field_optionally_enclosed_by   = "\""
  error_on_column_count_mismatch = true
  empty_field_as_null            = false
  null_if                        = []
  encoding                       = "UTF8"
}

resource "snowflake_table" "census_monthly" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.census_table
  comment  = "US imports from Canada and Mexico by month, 6-digit code, program indicator and rate provision (Census)."

  column {
    name     = "YEAR"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "MONTH"
    type     = "NUMBER(2,0)"
    nullable = false
  }
  column {
    name     = "PARTNER"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "HS6"
    type     = "VARCHAR(6)"
    nullable = false
  }
  column {
    name     = "PROGRAM"
    type     = "VARCHAR(2)"
    nullable = false
  }
  column {
    name     = "RATE_PROVISION"
    type     = "VARCHAR(2)"
    nullable = false
  }
  column {
    name     = "KIND"
    type     = "VARCHAR(10)"
    nullable = false
  }
  column {
    name     = "VALUE_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
  column {
    name     = "DUTIABLE_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
  column {
    name     = "DUTY_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
}

# The monthly Census files by 10-digit number in the chapters of local.census_line_chapters
# (data/census/usmca_monthly_hts10/YYYY-MM.csv, put in the stage under census/usmca_monthly_hts10/). Like CENSUS_MONTHLY it only grows: each COPY INTO adds the
# files it has not loaded before, so a new month's file is the only one read. A format of its own, so a line with
# another number of fields stops this load without touching the 6-digit files'.
resource "snowflake_file_format" "census_monthly_hts10_csv" {
  database                       = snowflake_database.tariff_history.name
  schema                         = snowflake_schema.layer["RAW"].name
  name                           = local.census_monthly_hts10_format
  format_type                    = "CSV"
  skip_header                    = 1
  field_optionally_enclosed_by   = "\""
  error_on_column_count_mismatch = true
  empty_field_as_null            = false
  null_if                        = []
  encoding                       = "UTF8"
}

resource "snowflake_table" "census_monthly_hts10" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.census_monthly_hts10_table
  comment  = "US imports from Canada and Mexico by month, 10-digit number (chapters ${join(", ", local.census_line_chapters)}), program indicator and rate provision (Census)."

  column {
    name     = "YEAR"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "MONTH"
    type     = "NUMBER(2,0)"
    nullable = false
  }
  column {
    name     = "PARTNER"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "HTS10"
    type     = "VARCHAR(10)"
    nullable = false
  }
  column {
    name     = "PROGRAM"
    type     = "VARCHAR(2)"
    nullable = false
  }
  column {
    name     = "RATE_PROVISION"
    type     = "VARCHAR(2)"
    nullable = false
  }
  column {
    name     = "KIND"
    type     = "VARCHAR(10)"
    nullable = false
  }
  column {
    name     = "VALUE_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
  column {
    name     = "DUTIABLE_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
  column {
    name     = "DUTY_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
}

# The monthly Census files by 10-digit number in every chapter of local.census_all_chapters, the latest 12 months
# (data/census/usmca_monthly_hts10_all/YYYY-MM.csv, put in the stage under census/usmca_monthly_hts10_all/). It grows as
# CENSUS_MONTHLY_HTS10 does: each COPY INTO adds the files it has not loaded before; the dbt model int_note52_line_shares
# reads the latest 12 months held. A format of its own, so a line with another number of fields stops this load alone.
resource "snowflake_file_format" "census_monthly_hts10_all_csv" {
  database                       = snowflake_database.tariff_history.name
  schema                         = snowflake_schema.layer["RAW"].name
  name                           = local.census_hts10_all_format
  format_type                    = "CSV"
  skip_header                    = 1
  field_optionally_enclosed_by   = "\""
  error_on_column_count_mismatch = true
  empty_field_as_null            = false
  null_if                        = []
  encoding                       = "UTF8"
}

resource "snowflake_table" "census_monthly_hts10_all" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.census_hts10_all_table
  comment  = "US imports from Canada and Mexico by month, 10-digit number (chapters ${local.census_all_chapters[0]} to ${local.census_all_chapters[length(local.census_all_chapters) - 1]}, ${length(local.census_all_chapters)} chapters), program indicator and rate provision, the latest 12 months (Census)."

  column {
    name     = "YEAR"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "MONTH"
    type     = "NUMBER(2,0)"
    nullable = false
  }
  column {
    name     = "PARTNER"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "HTS10"
    type     = "VARCHAR(10)"
    nullable = false
  }
  column {
    name     = "PROGRAM"
    type     = "VARCHAR(2)"
    nullable = false
  }
  column {
    name     = "RATE_PROVISION"
    type     = "VARCHAR(2)"
    nullable = false
  }
  column {
    name     = "KIND"
    type     = "VARCHAR(10)"
    nullable = false
  }
  column {
    name     = "VALUE_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
  column {
    name     = "DUTIABLE_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
  column {
    name     = "DUTY_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
}

# The Census 10-digit lines of chapters 44, 87 and 94 (data/census/imports_hts10_ch44_87_94.csv, put in the stage
# under census/). Like the monthly table it only grows: each COPY INTO adds a file the table has not loaded, so a
# later year's file (its year in every row) adds that year. The format is its own, so that this file's layout can
# change without touching the monthly files' load: a line with another number of fields stops the load.
resource "snowflake_file_format" "census_hts10_csv" {
  database                       = snowflake_database.tariff_history.name
  schema                         = snowflake_schema.layer["RAW"].name
  name                           = local.census_hts10_format
  format_type                    = "CSV"
  skip_header                    = 1
  field_optionally_enclosed_by   = "\""
  error_on_column_count_mismatch = true
  empty_field_as_null            = false
  null_if                        = []
  encoding                       = "UTF8"
}

resource "snowflake_table" "census_hts10" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.census_hts10_table
  comment  = "US imports from every country by year and 10-digit HTS number, chapters 44, 87 and 94 (Census)."

  column {
    name     = "PARTNER"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "YEAR"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "HTS10"
    type     = "VARCHAR(10)"
    nullable = false
  }
  column {
    name     = "VALUE_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
}

# Census's general imports by country and 10-digit number at customs value, import charges and CIF value
# (data/census/charges_hts10.csv, put in the stage under census/), the December files of 2023 and 2025. It only grows
# as CENSUS_HTS10 does: one COPY INTO appends the file, Snowflake skips a file the table has loaded, and a later
# year's file (its year in every row) adds that year. Its own format, so that a line of another layout stops the load.
resource "snowflake_file_format" "census_charges_csv" {
  database                       = snowflake_database.tariff_history.name
  schema                         = snowflake_schema.layer["RAW"].name
  name                           = local.census_charges_format
  format_type                    = "CSV"
  skip_header                    = 1
  field_optionally_enclosed_by   = "\""
  error_on_column_count_mismatch = true
  empty_field_as_null            = false
  null_if                        = []
  encoding                       = "UTF8"
}

resource "snowflake_table" "census_charges" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.census_charges_table
  comment  = "US general imports by country, year and 10-digit HTS number at customs value, charges and CIF (Census)."

  column {
    name     = "PARTNER"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "YEAR"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "HTS10"
    type     = "VARCHAR(10)"
    nullable = false
  }
  column {
    name     = "CUSTOMS_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
  column {
    name     = "CHARGES_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
  column {
    name     = "CIF_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
}

# Comtrade's totals over all goods (data/comtrade/totals.csv, put in the stage under comtrade/): one row per partner
# and year at CIF and at FOB. Unlike the Census tables it does not grow: Comtrade answers the whole year in one call,
# so a refresh replaces the file, and LOADER empties the table before it copies the file in again
# (macros/snowflake_stage.sql, load_comtrade_totals). Its own format, so that a line of another layout stops the load.
resource "snowflake_file_format" "comtrade_totals_csv" {
  database                       = snowflake_database.tariff_history.name
  schema                         = snowflake_schema.layer["RAW"].name
  name                           = local.comtrade_totals_format
  format_type                    = "CSV"
  skip_header                    = 1
  field_optionally_enclosed_by   = "\""
  error_on_column_count_mismatch = true
  empty_field_as_null            = false
  null_if                        = []
  encoding                       = "UTF8"
}

resource "snowflake_table" "comtrade_totals" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.comtrade_totals_table
  comment  = "US imports from each partner over all goods at CIF and at FOB, by year (UN Comtrade, cmdCode=TOTAL)."

  column {
    name     = "PARTNER"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "PARTNER_CODE"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "YEAR"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "CIF_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
  column {
    name     = "FOB_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
}

# The quota partner's US imports of every 10-digit line under a tariff-rate quota's subheadings, month by month
# (data/census/quota_monthly_hts10.csv, put in the stage under census/): one row per quota heading, month and line,
# with the number of vehicles (quantity 1, unit NO) and the value. A refresh reads every month of the year again and
# writes the file whole, so LOADER empties the table before it copies the file in (macros/snowflake_stage.sql,
# load_census_quota_monthly). Quantity and value are signed: a month Census revised below the one before is kept as
# it is, so that the months add up to the year. Its own format, so that a line of another layout stops the load.
resource "snowflake_file_format" "census_quota_monthly_csv" {
  database                       = snowflake_database.tariff_history.name
  schema                         = snowflake_schema.layer["RAW"].name
  name                           = local.census_quota_monthly_format
  format_type                    = "CSV"
  skip_header                    = 1
  field_optionally_enclosed_by   = "\""
  error_on_column_count_mismatch = true
  empty_field_as_null            = false
  null_if                        = []
  encoding                       = "UTF8"
}

resource "snowflake_table" "census_quota_monthly" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.census_quota_monthly_table
  comment  = "US imports for consumption of a quota partner's lines under the quota's subheadings, by month (Census)."

  column {
    name     = "HEADING"
    type     = "VARCHAR(10)"
    nullable = false
  }
  column {
    name     = "PARTNER"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "YEAR"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "MONTH"
    type     = "NUMBER(2,0)"
    nullable = false
  }
  column {
    name     = "HTS10"
    type     = "VARCHAR(10)"
    nullable = false
  }
  column {
    name     = "UNIT1"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "QUANTITY1"
    type     = "NUMBER(18,0)"
    nullable = false
  }
  column {
    name     = "VALUE_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
}

# The same lines month by month of the quota's own year, 2026 (data/census/quota_monthly_hts10_2026.csv, put in the
# stage under census/), through the latest month Census has published: one row per quota heading, month and line. A
# refresh reads every published month of the year again and writes the file whole, so LOADER empties the table before
# it copies the file in (load_census_quota_year). Signed like the 2025 months. Its own format.
resource "snowflake_file_format" "census_quota_year_csv" {
  database                       = snowflake_database.tariff_history.name
  schema                         = snowflake_schema.layer["RAW"].name
  name                           = local.census_quota_year_format
  format_type                    = "CSV"
  skip_header                    = 1
  field_optionally_enclosed_by   = "\""
  error_on_column_count_mismatch = true
  empty_field_as_null            = false
  null_if                        = []
  encoding                       = "UTF8"
}

resource "snowflake_table" "census_quota_year" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.census_quota_year_table
  comment  = "US imports for consumption of a quota partner's lines under the quota's subheadings, by month of the quota's own year (Census)."

  column {
    name     = "HEADING"
    type     = "VARCHAR(10)"
    nullable = false
  }
  column {
    name     = "PARTNER"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "YEAR"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "MONTH"
    type     = "NUMBER(2,0)"
    nullable = false
  }
  column {
    name     = "HTS10"
    type     = "VARCHAR(10)"
    nullable = false
  }
  column {
    name     = "UNIT1"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "QUANTITY1"
    type     = "NUMBER(18,0)"
    nullable = false
  }
  column {
    name     = "VALUE_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
}

# The Spark step covered_shares_hts10's shares of note 52's lists by code for Canada and Mexico
# (data/comtrade/covered_share_codes.csv, put in the stage under comtrade/): one row per partner and 6-digit code of
# their Comtrade trade, marked by its basis: '10-digit lines' where the listed share is the dollars of the code's
# listed 10-digit lines over all its lines in Census's latest 12 months, 'even split' where it is listed subheadings
# over subheadings. The step writes the file whole, so LOADER empties the table before it copies the file in
# (macros/snowflake_stage.sql, load_covered_share_codes). LINE_LISTED_SHARE is empty (NULL) on the even split's rows,
# so this format reads an empty field as NULL; a share can pass 1 or fall below 0 only where a month Census revised
# down makes a line negative, so the shares keep four digits before the point. Its own format, so that a line of
# another layout stops the load.
resource "snowflake_file_format" "covered_share_codes_csv" {
  database                       = snowflake_database.tariff_history.name
  schema                         = snowflake_schema.layer["RAW"].name
  name                           = local.covered_share_codes_format
  format_type                    = "CSV"
  skip_header                    = 1
  field_optionally_enclosed_by   = "\""
  error_on_column_count_mismatch = true
  empty_field_as_null            = true
  null_if                        = [""]
  encoding                       = "UTF8"
}

resource "snowflake_table" "covered_share_codes" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.covered_share_codes_table
  comment  = "Share of each Canadian and Mexican code's trade on note 52's lists, by 10-digit line or even split (Spark)."

  column {
    name     = "PARTNER"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "YEAR"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "HEADING"
    type     = "VARCHAR(10)"
    nullable = false
  }
  column {
    name     = "HS6"
    type     = "VARCHAR(6)"
    nullable = false
  }
  column {
    name     = "BASIS"
    type     = "VARCHAR(14)"
    nullable = false
  }
  column {
    name     = "IMPORTS_USD"
    type     = "NUMBER(18,2)"
    nullable = false
  }
  column {
    name     = "SUBHEADINGS"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "LISTED_SUBHEADINGS"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "EVEN_LISTED_SHARE"
    type     = "NUMBER(13,9)"
    nullable = false
  }
  column {
    name     = "LINES"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "LINE_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
  column {
    name     = "LINE_LISTED_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
  column {
    name     = "LINE_LISTED_SHARE"
    type     = "NUMBER(13,9)"
    nullable = true
  }
  column {
    name     = "LISTED_SHARE"
    type     = "NUMBER(13,9)"
    nullable = false
  }
  column {
    name     = "CONDITIONAL_SHARE"
    type     = "NUMBER(13,9)"
    nullable = false
  }
  column {
    name     = "FIRST_MONTH"
    type     = "VARCHAR(7)"
    nullable = false
  }
  column {
    name     = "LAST_MONTH"
    type     = "VARCHAR(7)"
    nullable = false
  }
}

# The Spark job usmca_claims_hts10's sums of Canada's and Mexico's imports and USMCA claims by month and 10-digit line in
# every chapter (data/census/usmca_claims_hts10_all.csv, put in the stage under census/): one row per year, month,
# partner and line of the months CENSUS_MONTHLY_HTS10_ALL's files hold. The job writes the file whole, so LOADER empties
# the table before it copies the file in (macros/snowflake_stage.sql, load_usmca_claims_hts10_spark). Its own format,
# so that a line of another layout stops the load.
resource "snowflake_file_format" "usmca_claims_hts10_spark_csv" {
  database                       = snowflake_database.tariff_history.name
  schema                         = snowflake_schema.layer["RAW"].name
  name                           = local.usmca_claims_spark_format
  format_type                    = "CSV"
  skip_header                    = 1
  field_optionally_enclosed_by   = "\""
  error_on_column_count_mismatch = true
  empty_field_as_null            = false
  null_if                        = []
  encoding                       = "UTF8"
}

resource "snowflake_table" "usmca_claims_hts10_spark" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.usmca_claims_spark_table
  comment  = "US imports from Canada and Mexico and their USMCA claims by month and 10-digit number in every chapter, summed by the Spark job usmca_claims_hts10."

  column {
    name     = "YEAR"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "MONTH"
    type     = "NUMBER(2,0)"
    nullable = false
  }
  column {
    name     = "PARTNER"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "HTS10"
    type     = "VARCHAR(10)"
    nullable = false
  }
  column {
    name     = "HS6"
    type     = "VARCHAR(6)"
    nullable = false
  }
  column {
    name     = "IMPORTS_USD"
    type     = "NUMBER(18,2)"
    nullable = false
  }
  column {
    name     = "CLAIMED_USD"
    type     = "NUMBER(18,2)"
    nullable = false
  }
  column {
    name     = "CLAIMED_DUTIABLE_USD"
    type     = "NUMBER(18,2)"
    nullable = false
  }
  column {
    name     = "PROGRAM_FREE_USD"
    type     = "NUMBER(18,2)"
    nullable = false
  }
  column {
    name     = "DUTIABLE_USD"
    type     = "NUMBER(18,2)"
    nullable = false
  }
}

# The Spark job bound_unit_aves' ad valorem equivalents (data/wto/bound_unit_aves.csv, put in the stage under wto/): one
# row per line of a Schedule bound per 100 kg and HS2022 code of US exports on it, with the unit value, its basis and
# the equivalent, blank where there is none (with the reason). The job writes the file whole, so LOADER empties the table
# before it copies the file in (macros/snowflake_stage.sql, load_bound_unit_aves_spark). Its own format, so that a line
# of another layout stops the load; an empty field is null (no weight, no equivalent).
resource "snowflake_file_format" "bound_unit_aves_spark_csv" {
  database                       = snowflake_database.tariff_history.name
  schema                         = snowflake_schema.layer["RAW"].name
  name                           = local.bound_unit_aves_format
  format_type                    = "CSV"
  skip_header                    = 1
  field_optionally_enclosed_by   = "\""
  error_on_column_count_mismatch = true
  empty_field_as_null            = true
  encoding                       = "UTF8"
}

resource "snowflake_table" "bound_unit_aves_spark" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.bound_unit_aves_table
  comment  = "Ad valorem equivalents of the bound duties set per 100 kg (Switzerland's), line by line, from the unit value of US exports, by the Spark job bound_unit_aves."

  column {
    name     = "PLACE"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "SCHEDULE"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "HS6"
    type     = "VARCHAR(6)"
    nullable = false
  }
  column {
    name     = "LINE"
    type     = "VARCHAR(12)"
    nullable = false
  }
  column {
    name     = "MATCHED"
    type     = "VARCHAR(12)"
    nullable = false
  }
  column {
    name     = "BOUND_TEXT"
    type     = "VARCHAR(100)"
    nullable = false
  }
  column {
    name     = "DUTY_PER_100KG"
    type     = "NUMBER(12,2)"
    nullable = false
  }
  column {
    name     = "CURRENCY"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "YEAR"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "NATIONAL_PER_USD"
    type     = "NUMBER(20,10)"
    nullable = true
  }
  column {
    name     = "VALUE_USD"
    type     = "NUMBER(18,2)"
    nullable = false
  }
  column {
    name     = "NET_WGT_KG"
    type     = "NUMBER(20,3)"
    nullable = true
  }
  column {
    name     = "NET_WGT_ESTIMATED"
    type     = "VARCHAR(5)"
    nullable = false
  }
  column {
    name     = "BASIS"
    type     = "VARCHAR(10)"
    nullable = true
  }
  column {
    name     = "UNIT_VALUE_PER_100KG"
    type     = "NUMBER(24,4)"
    nullable = true
  }
  column {
    name     = "AVE"
    type     = "NUMBER(24,6)"
    nullable = true
  }
  column {
    name     = "REASON"
    type     = "VARCHAR(40)"
    nullable = true
  }
}

# The product lines of the WTO notices of proposed suspension of concessions against US goods
# (data/wto/notice_lines.csv, put in the stage under wto/): one row per 8-digit CN code a notice lists, with its
# 6-digit HS code and extra rate. A refresh reads every notice again and writes the file whole, so LOADER empties the
# table before it copies the file in (macros/snowflake_stage.sql, load_wto_notice_lines). Its own format: a blank
# extra rate (a notice that names none) is a null, and a line of another layout stops the load.
resource "snowflake_file_format" "wto_notice_lines_csv" {
  database                       = snowflake_database.tariff_history.name
  schema                         = snowflake_schema.layer["RAW"].name
  name                           = local.wto_notice_lines_format
  format_type                    = "CSV"
  skip_header                    = 1
  field_optionally_enclosed_by   = "\""
  error_on_column_count_mismatch = true
  empty_field_as_null            = true
  null_if                        = [""]
  encoding                       = "UTF8"
}

resource "snowflake_table" "wto_notice_lines" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.wto_notice_lines_table
  comment  = "Product lines of the WTO notices of proposed suspension of concessions against US goods (G/SG/N/12)."

  column {
    name     = "SYMBOL"
    type     = "VARCHAR(40)"
    nullable = false
  }
  column {
    name     = "MEMBER"
    type     = "VARCHAR(80)"
    nullable = false
  }
  column {
    name     = "ANNEX"
    type     = "VARCHAR(4)"
    nullable = false
  }
  column {
    name     = "CODE"
    type     = "VARCHAR(8)"
    nullable = false
  }
  column {
    name     = "LINE"
    type     = "VARCHAR(12)"
    nullable = false
  }
  column {
    name     = "HS6"
    type     = "VARCHAR(6)"
    nullable = false
  }
  column {
    name     = "EXTRA_RATE"
    type     = "NUMBER(6,2)"
    nullable = true
  }
}

# Each EU member's imports from the US by 8-digit line of the Combined Nomenclature (data/eurostat/
# imports_from_us_cn8.csv, Eurostat's Comext, put in the stage under eurostat/): one row per member, year and CN line
# with its 6-digit code and its euros. A refresh asks every member again and writes the file whole, so LOADER empties
# the table before it copies the file in (macros/snowflake_stage.sql, load_eurostat_cn8). Every field is filled, so
# its format refuses an empty one; its own format, so that a line of another layout stops the load.
resource "snowflake_file_format" "eurostat_cn8_csv" {
  database                       = snowflake_database.tariff_history.name
  schema                         = snowflake_schema.layer["RAW"].name
  name                           = local.eurostat_cn8_format
  format_type                    = "CSV"
  skip_header                    = 1
  field_optionally_enclosed_by   = "\""
  error_on_column_count_mismatch = true
  empty_field_as_null            = true
  null_if                        = [""]
  encoding                       = "UTF8"
}

resource "snowflake_table" "eurostat_cn8" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.eurostat_cn8_table
  comment  = "Each EU member's imports from the US by 8-digit CN line, in euros (Eurostat Comext DS-045409)."

  column {
    name     = "PARTNER"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "YEAR"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "CN8"
    type     = "VARCHAR(8)"
    nullable = false
  }
  column {
    name     = "HS6"
    type     = "VARCHAR(6)"
    nullable = false
  }
  column {
    name     = "VALUE_EUR"
    type     = "NUMBER(18,0)"
    nullable = false
  }
}

# US exports to each EU member by 8-digit Schedule B line and by 6-digit code (data/census/exports_sb8.csv and
# exports_hs6.csv, Census's December export file, put in the stage under census/). A refresh reads the year again and
# writes both files whole, so LOADER empties each table before it copies its file in (macros/snowflake_stage.sql,
# load_census_exports). Every field is filled, so the format refuses an empty one; a line of another layout stops the
# load.
resource "snowflake_file_format" "census_exports_csv" {
  database                       = snowflake_database.tariff_history.name
  schema                         = snowflake_schema.layer["RAW"].name
  name                           = local.census_exports_format
  format_type                    = "CSV"
  skip_header                    = 1
  field_optionally_enclosed_by   = "\""
  error_on_column_count_mismatch = true
  empty_field_as_null            = true
  null_if                        = [""]
  encoding                       = "UTF8"
}

resource "snowflake_table" "census_exports_sb8" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.census_exports_sb8_table
  comment  = "US exports to each EU member by 8-digit Schedule B line, in dollars (Census EXDB, December year to date)."

  column {
    name     = "PARTNER"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "YEAR"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "SB8"
    type     = "VARCHAR(8)"
    nullable = false
  }
  column {
    name     = "HS6"
    type     = "VARCHAR(6)"
    nullable = false
  }
  column {
    name     = "VALUE_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
}

resource "snowflake_table" "census_exports_hs6" {
  database = snowflake_database.tariff_history.name
  schema   = snowflake_schema.layer["RAW"].name
  name     = local.census_exports_hs6_table
  comment  = "US exports to each EU member by 6-digit code, Census's totals summed from the 10-digit Schedule B numbers."

  column {
    name     = "PARTNER"
    type     = "VARCHAR(3)"
    nullable = false
  }
  column {
    name     = "YEAR"
    type     = "NUMBER(4,0)"
    nullable = false
  }
  column {
    name     = "HS6"
    type     = "VARCHAR(6)"
    nullable = false
  }
  column {
    name     = "VALUE_USD"
    type     = "NUMBER(18,0)"
    nullable = false
  }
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

# LOADER appends the monthly files to the Census table: INSERT (what COPY INTO needs) and SELECT, nothing that
# deletes or replaces it.
resource "snowflake_grant_privileges_to_account_role" "loader_census" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["INSERT", "SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.census_table}\""
  }
  depends_on = [snowflake_table.census_monthly]
}

# LOADER appends the Census 10-digit file the same way: INSERT and SELECT on that one table.
resource "snowflake_grant_privileges_to_account_role" "loader_census_hts10" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["INSERT", "SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.census_hts10_table}\""
  }
  depends_on = [snowflake_table.census_hts10]
}

# LOADER appends the Census charges file the same way: INSERT and SELECT on that one table.
resource "snowflake_grant_privileges_to_account_role" "loader_census_charges" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["INSERT", "SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.census_charges_table}\""
  }
  depends_on = [snowflake_table.census_charges]
}

# LOADER appends the monthly 10-digit files the same way: INSERT and SELECT on that one table.
resource "snowflake_grant_privileges_to_account_role" "loader_census_monthly_hts10" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["INSERT", "SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.census_monthly_hts10_table}\""
  }
  depends_on = [snowflake_table.census_monthly_hts10]
}

# LOADER appends the monthly 10-digit files of every chapter the same way: INSERT and SELECT on that one table.
resource "snowflake_grant_privileges_to_account_role" "loader_census_monthly_hts10_all" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["INSERT", "SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.census_hts10_all_table}\""
  }
  depends_on = [snowflake_table.census_monthly_hts10_all]
}

# LOADER replaces the totals: TRUNCATE to empty the one table, INSERT (what COPY INTO needs) and SELECT; no DELETE or
# UPDATE, and no grant on any other table.
resource "snowflake_grant_privileges_to_account_role" "loader_comtrade_totals" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["INSERT", "SELECT", "TRUNCATE"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.comtrade_totals_table}\""
  }
  depends_on = [snowflake_table.comtrade_totals]
}

# LOADER replaces the quota's months the same way: TRUNCATE, INSERT and SELECT on that one table.
resource "snowflake_grant_privileges_to_account_role" "loader_census_quota_monthly" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["INSERT", "SELECT", "TRUNCATE"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.census_quota_monthly_table}\""
  }
  depends_on = [snowflake_table.census_quota_monthly]
}

# And the quota's own year the same way: TRUNCATE, INSERT and SELECT on that one table.
resource "snowflake_grant_privileges_to_account_role" "loader_census_quota_year" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["INSERT", "SELECT", "TRUNCATE"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.census_quota_year_table}\""
  }
  depends_on = [snowflake_table.census_quota_year]
}

# LOADER replaces the Spark code shares the same way: TRUNCATE, INSERT and SELECT on that one table.
resource "snowflake_grant_privileges_to_account_role" "loader_covered_share_codes" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["INSERT", "SELECT", "TRUNCATE"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.covered_share_codes_table}\""
  }
  depends_on = [snowflake_table.covered_share_codes]
}

# LOADER replaces the Spark claims by line the same way: TRUNCATE, INSERT and SELECT on that one table.
resource "snowflake_grant_privileges_to_account_role" "loader_usmca_claims_hts10_spark" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["INSERT", "SELECT", "TRUNCATE"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.usmca_claims_spark_table}\""
  }
  depends_on = [snowflake_table.usmca_claims_hts10_spark]
}

# LOADER replaces the Spark AVEs the same way: TRUNCATE, INSERT and SELECT on that one table.
resource "snowflake_grant_privileges_to_account_role" "loader_bound_unit_aves_spark" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["INSERT", "SELECT", "TRUNCATE"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.bound_unit_aves_table}\""
  }
  depends_on = [snowflake_table.bound_unit_aves_spark]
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

# The incremental model usmca_claims_monthly reads the Census table it grows from: SELECT on that one table, granted
# by name so that it holds whatever the order in which Terraform creates the table and the grants on all and future
# tables of RAW. That is all the model needs beyond what every model has: it is built in MARTS, where TRANSFORMER
# creates tables and owns them, so it may merge into its own table and drop the temporary view dbt merges from.
# No INSERT, UPDATE or DELETE on RAW: dbt never writes there.
resource "snowflake_grant_privileges_to_account_role" "transformer_census" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.census_table}\""
  }
  depends_on = [snowflake_table.census_monthly]
}

# The models stg_census_hts10 and int_vehicles_wood_lines read the 10-digit table: SELECT on it by name, as for the
# monthly table, and nothing that writes.
resource "snowflake_grant_privileges_to_account_role" "transformer_census_hts10" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.census_hts10_table}\""
  }
  depends_on = [snowflake_table.census_hts10]
}

# stg_census_charges reads the charges table: SELECT on it by name, and nothing that writes.
resource "snowflake_grant_privileges_to_account_role" "transformer_census_charges" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.census_charges_table}\""
  }
  depends_on = [snowflake_table.census_charges]
}

# stg_census_imports_hts10 reads the monthly 10-digit table: SELECT on it by name, and nothing that writes.
resource "snowflake_grant_privileges_to_account_role" "transformer_census_monthly_hts10" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.census_monthly_hts10_table}\""
  }
  depends_on = [snowflake_table.census_monthly_hts10]
}

# stg_census_imports_hts10_all reads the monthly 10-digit table of every chapter: SELECT on it by name, nothing that
# writes.
resource "snowflake_grant_privileges_to_account_role" "transformer_census_monthly_hts10_all" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.census_hts10_all_table}\""
  }
  depends_on = [snowflake_table.census_monthly_hts10_all]
}

# LOADER replaces the WTO notices' lines as it does the totals: TRUNCATE, INSERT and SELECT on that one table.
resource "snowflake_grant_privileges_to_account_role" "loader_wto_notice_lines" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["INSERT", "SELECT", "TRUNCATE"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.wto_notice_lines_table}\""
  }
  depends_on = [snowflake_table.wto_notice_lines]
}

# stg_wto_notice_lines reads the WTO notices' lines: SELECT on the table by name, and nothing that writes.
resource "snowflake_grant_privileges_to_account_role" "transformer_wto_notice_lines" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.wto_notice_lines_table}\""
  }
  depends_on = [snowflake_table.wto_notice_lines]
}

# LOADER replaces Eurostat's CN lines the same way: TRUNCATE, INSERT and SELECT on that one table.
resource "snowflake_grant_privileges_to_account_role" "loader_eurostat_cn8" {
  account_role_name = snowflake_account_role.loader.name
  privileges        = ["INSERT", "SELECT", "TRUNCATE"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.eurostat_cn8_table}\""
  }
  depends_on = [snowflake_table.eurostat_cn8]
}

# stg_eurostat_cn8 reads Eurostat's CN lines: SELECT on the table by name, and nothing that writes.
resource "snowflake_grant_privileges_to_account_role" "transformer_eurostat_cn8" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.eurostat_cn8_table}\""
  }
  depends_on = [snowflake_table.eurostat_cn8]
}

# LOADER replaces Census's export lines and totals the same way: TRUNCATE, INSERT and SELECT on those two tables.
resource "snowflake_grant_privileges_to_account_role" "loader_census_exports" {
  for_each = {
    sb8 = local.census_exports_sb8_table
    hs6 = local.census_exports_hs6_table
  }

  account_role_name = snowflake_account_role.loader.name
  privileges        = ["INSERT", "SELECT", "TRUNCATE"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${each.value}\""
  }
  depends_on = [snowflake_table.census_exports_sb8, snowflake_table.census_exports_hs6]
}

# stg_census_exports_sb8 and stg_census_exports_hs6 read them: SELECT on each table by name, and nothing that writes.
resource "snowflake_grant_privileges_to_account_role" "transformer_census_exports" {
  for_each = {
    sb8 = local.census_exports_sb8_table
    hs6 = local.census_exports_hs6_table
  }

  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${each.value}\""
  }
  depends_on = [snowflake_table.census_exports_sb8, snowflake_table.census_exports_hs6]
}

# int_valuation_basis reads the totals table: SELECT on it by name, and nothing that writes.
resource "snowflake_grant_privileges_to_account_role" "transformer_comtrade_totals" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.comtrade_totals_table}\""
  }
  depends_on = [snowflake_table.comtrade_totals]
}

# stg_census_quota_monthly reads the quota's months: SELECT on the table by name, and nothing that writes.
resource "snowflake_grant_privileges_to_account_role" "transformer_census_quota_monthly" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.census_quota_monthly_table}\""
  }
  depends_on = [snowflake_table.census_quota_monthly]
}

# stg_census_quota_year reads the quota's own year: SELECT on the table by name, and nothing that writes.
resource "snowflake_grant_privileges_to_account_role" "transformer_census_quota_year" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.census_quota_year_table}\""
  }
  depends_on = [snowflake_table.census_quota_year]
}

# stg_covered_share_codes reads the Spark code shares: SELECT on the table by name, and nothing that writes.
resource "snowflake_grant_privileges_to_account_role" "transformer_covered_share_codes" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.covered_share_codes_table}\""
  }
  depends_on = [snowflake_table.covered_share_codes]
}

# stg_usmca_claims_hts10_spark reads the Spark claims by line: SELECT on the table by name, and nothing that writes.
resource "snowflake_grant_privileges_to_account_role" "transformer_usmca_claims_hts10_spark" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.usmca_claims_spark_table}\""
  }
  depends_on = [snowflake_table.usmca_claims_hts10_spark]
}

# stg_bound_unit_aves_spark reads the Spark AVEs: SELECT on the table by name, and nothing that writes.
resource "snowflake_grant_privileges_to_account_role" "transformer_bound_unit_aves_spark" {
  account_role_name = snowflake_account_role.transformer.name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${local.database}\".\"RAW\".\"${local.bound_unit_aves_table}\""
  }
  depends_on = [snowflake_table.bound_unit_aves_spark]
}

# Both loading roles use both file formats; only LOADER loads the Census files, the Comtrade totals, the Spark code
# shares, claims by line and AVEs, the WTO notices' lines, Eurostat's CN lines and Census's export lines and totals to their own tables, so
# only it uses their formats.
resource "snowflake_grant_privileges_to_account_role" "file_format_usage" {
  for_each = {
    loader_csv       = [snowflake_account_role.loader.name, local.csv_format]
    loader_json      = [snowflake_account_role.loader.name, local.json_format]
    loader_census    = [snowflake_account_role.loader.name, local.census_format]
    loader_hts10     = [snowflake_account_role.loader.name, local.census_hts10_format]
    loader_hts10_mon = [snowflake_account_role.loader.name, local.census_monthly_hts10_format]
    loader_hts10_all = [snowflake_account_role.loader.name, local.census_hts10_all_format]
    loader_charges   = [snowflake_account_role.loader.name, local.census_charges_format]
    loader_totals    = [snowflake_account_role.loader.name, local.comtrade_totals_format]
    loader_wto       = [snowflake_account_role.loader.name, local.wto_notice_lines_format]
    loader_quota     = [snowflake_account_role.loader.name, local.census_quota_monthly_format]
    loader_quota_yr  = [snowflake_account_role.loader.name, local.census_quota_year_format]
    loader_covered   = [snowflake_account_role.loader.name, local.covered_share_codes_format]
    loader_claims    = [snowflake_account_role.loader.name, local.usmca_claims_spark_format]
    loader_aves      = [snowflake_account_role.loader.name, local.bound_unit_aves_format]
    loader_eurostat  = [snowflake_account_role.loader.name, local.eurostat_cn8_format]
    loader_exports   = [snowflake_account_role.loader.name, local.census_exports_format]
    transformer_csv  = [snowflake_account_role.transformer.name, local.csv_format]
    transformer_json = [snowflake_account_role.transformer.name, local.json_format]
  }

  account_role_name = each.value[0]
  privileges        = ["USAGE"]
  on_schema_object {
    object_type = "FILE FORMAT"
    object_name = "\"${local.database}\".\"RAW\".\"${each.value[1]}\""
  }
  depends_on = [snowflake_file_format.csv, snowflake_file_format.json, snowflake_file_format.census_csv,
    snowflake_file_format.census_hts10_csv, snowflake_file_format.census_monthly_hts10_csv,
    snowflake_file_format.census_monthly_hts10_all_csv,
    snowflake_file_format.census_charges_csv, snowflake_file_format.census_quota_monthly_csv,
    snowflake_file_format.census_quota_year_csv,
    snowflake_file_format.covered_share_codes_csv, snowflake_file_format.usmca_claims_hts10_spark_csv,
    snowflake_file_format.bound_unit_aves_spark_csv,
    snowflake_file_format.eurostat_cn8_csv,
    snowflake_file_format.census_exports_csv,
  snowflake_file_format.comtrade_totals_csv, snowflake_file_format.wto_notice_lines_csv]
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
