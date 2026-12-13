# Sizes and places only. The object names are fixed in locals (snowflake.tf) because dbt's profile defaults to
# them (warehouse/profiles.yml) and tests/test_infra.py checks that the two agree.

variable "monthly_credit_quota" {
  description = "Snowflake credits the warehouse may use per calendar month. The resource monitor notifies at 80% and suspends the warehouse at 100%; an XSMALL warehouse uses 1 credit per hour it runs."
  type        = number
  default     = 10

  validation {
    condition     = var.monthly_credit_quota >= 1 && var.monthly_credit_quota <= 1000 && floor(var.monthly_credit_quota) == var.monthly_credit_quota
    error_message = "monthly_credit_quota must be a whole number of credits from 1 to 1000."
  }
}

variable "databricks_spark_version" {
  description = "Databricks Runtime of the job cluster. Spark 4 like pyspark 4.0.1 in spark/requirements.txt; the same default as databricks.yml."
  type        = string
  default     = "17.3.x-scala2.13"

  validation {
    condition     = can(regex("^1[7-9]\\.[0-9]+\\.x-scala2\\.13$", var.databricks_spark_version))
    error_message = "databricks_spark_version must be a Databricks Runtime 17 or later (Spark 4), such as 17.3.x-scala2.13."
  }
}

variable "databricks_node_type_id" {
  description = "Instance type of the driver and the workers. The default is an AWS type, as in databricks.yml; change it on Azure or GCP."
  type        = string
  default     = "m5d.large"

  validation {
    condition     = length(trimspace(var.databricks_node_type_id)) > 0
    error_message = "databricks_node_type_id must name an instance type."
  }
}

variable "databricks_num_workers" {
  description = "Workers of the job cluster besides the driver. Ten partners fit on one; the full 234 are about 160,000 rows (databricks.yml)."
  type        = number
  default     = 1

  validation {
    condition     = var.databricks_num_workers >= 1 && var.databricks_num_workers <= 8 && floor(var.databricks_num_workers) == var.databricks_num_workers
    error_message = "databricks_num_workers must be a whole number from 1 to 8."
  }
}

variable "databricks_partners" {
  description = "Default of the job parameter partners: ISO codes joined by commas (ABW,AFG,AZE), empty for every partner file. The twin of the bundle's variable partners."
  type        = string
  default     = ""

  validation {
    condition     = can(regex("^([A-Z]{3}(,[A-Z]{3})*)?$", var.databricks_partners))
    error_message = "databricks_partners must be empty or three-letter ISO codes in capitals joined by commas, with no spaces."
  }
}

variable "databricks_base_path" {
  description = "Folder laid out like data/ that the five tasks read and write (--base): a Unity Catalog volume, as in databricks.yml."
  type        = string
  default     = "/Volumes/main/tariffatlas/data"

  validation {
    condition     = can(regex("^/Volumes/[^/]+/[^/]+/[^/]+", var.databricks_base_path))
    error_message = "databricks_base_path must be a Unity Catalog volume path, /Volumes/<catalog>/<schema>/<volume>[/...]."
  }
}

variable "git_url" {
  description = "Repository the job checks out to run spark/jobs/*.py and import the tariffatlas package."
  type        = string
  default     = "https://github.com/victorashkar/global-tariff-analyzer"

  validation {
    condition     = can(regex("^https://github\\.com/[^/]+/[^/]+$", var.git_url))
    error_message = "git_url must be an https://github.com/<owner>/<repository> address."
  }
}

variable "git_branch" {
  description = "Branch of git_url the job runs."
  type        = string
  default     = "main"

  validation {
    condition     = length(trimspace(var.git_branch)) > 0
    error_message = "git_branch must not be empty."
  }
}
