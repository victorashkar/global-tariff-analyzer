# The Snowflake objects the dbt project's snowflake target needs and the Databricks job of the three Spark jobs.
# Written for `terraform plan` and `apply`; CI runs only `terraform fmt -check`, `init -backend=false` and
# `validate`, which sign in nowhere. It has never been applied to a Snowflake account or a Databricks workspace.
#
# The provider versions are exact, and .terraform.lock.hcl holds their checksums, so every init installs the same
# provider builds.
terraform {
  required_version = ">= 1.7.0" # terraform test with mock_provider (infra/tests) needs 1.7

  required_providers {
    snowflake = {
      source  = "Snowflake-Labs/snowflake"
      version = "1.0.5"
    }
    databricks = {
      source  = "databricks/databricks"
      version = "1.147.1"
    }
  }
}
