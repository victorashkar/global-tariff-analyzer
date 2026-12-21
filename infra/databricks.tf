# The Databricks job of resources/trade_by_code_job.yml, for a team that keeps its jobs in Terraform rather than
# deploying the asset bundle: the same eleven tasks with the same dependencies on one job cluster, each a file of
# spark/jobs/ with --base on a Unity Catalog volume. Use one of the two, not both, or the workspace has two jobs.
#
# The bundle uploads the repository; here the job checks out git_url at git_branch instead, so the tasks import
# the tariffatlas package and read data/hts from that checkout (spark/jobs/task.py finds it two folders up).
resource "databricks_job" "trade_by_code" {
  name                = "tariffatlas trade by code"
  max_concurrent_runs = 1

  # The partners the tasks read, as the bundle's job parameter: a comma list of ISO codes, empty for every file.
  # Its default is var.databricks_partners, the twin of the bundle's variable `partners`.
  parameter {
    name    = "partners"
    default = var.databricks_partners
  }

  # The chapters the task covered_shares_hts10 reads by 10-digit line, a comma list: local.census_all_chapters, the
  # chapters the Snowflake table CENSUS_MONTHLY_HTS10_ALL holds, the twin of the bundle's variable `line_chapters`.
  parameter {
    name    = "line_chapters"
    default = join(",", local.census_all_chapters)
  }

  git_source {
    url      = var.git_url
    provider = "gitHub"
    branch   = var.git_branch
  }

  job_cluster {
    job_cluster_key = "spark"
    new_cluster {
      spark_version = var.databricks_spark_version
      node_type_id  = var.databricks_node_type_id
      num_workers   = var.databricks_num_workers
      # A Unity Catalog access mode, so that the tasks can read and write the volume.
      data_security_mode = "SINGLE_USER"
    }
  }

  task {
    task_key        = "covered_shares"
    job_cluster_key = "spark"
    spark_python_task {
      source      = "GIT"
      python_file = "spark/jobs/covered_shares.py"
      parameters  = ["--base", var.databricks_base_path, "--partners", "{{job.parameters.partners}}"]
    }
  }

  # Each partner's and 6-digit code's own FOB / CIF from Census's import charges by 10-digit line, the partner's
  # ratio where Census has no line (it also reads census/charges_hts10.csv and comtrade/totals.csv under the base
  # path). The ordinary rates and the AVEs read what it writes, so they wait for it.
  task {
    task_key        = "freight_by_code"
    job_cluster_key = "spark"
    depends_on {
      task_key = "covered_shares"
    }
    spark_python_task {
      source      = "GIT"
      python_file = "spark/jobs/freight_by_code.py"
      parameters  = ["--base", var.databricks_base_path, "--partners", "{{job.parameters.partners}}"]
    }
  }

  task {
    task_key        = "ordinary_rates"
    job_cluster_key = "spark"
    depends_on {
      task_key = "freight_by_code"
    }
    spark_python_task {
      source      = "GIT"
      python_file = "spark/jobs/ordinary_rates.py"
      parameters  = ["--base", var.databricks_base_path, "--partners", "{{job.parameters.partners}}"]
    }
  }

  task {
    task_key        = "unit_values"
    job_cluster_key = "spark"
    depends_on {
      task_key = "ordinary_rates"
    }
    spark_python_task {
      source      = "GIT"
      python_file = "spark/jobs/unit_values.py"
      parameters  = ["--base", var.databricks_base_path, "--partners", "{{job.parameters.partners}}"]
    }
  }

  # Last, because it rewrites ordinary_rates.csv after unit_values: AVEs from each 8-digit subheading's own unit
  # value in Census's 10-digit quantities (it also reads census/imports_hts10_units.csv under the base path).
  task {
    task_key        = "unit_values_hts8"
    job_cluster_key = "spark"
    depends_on {
      task_key = "unit_values"
    }
    spark_python_task {
      source      = "GIT"
      python_file = "spark/jobs/unit_values_hts8.py"
      parameters  = ["--base", var.databricks_base_path, "--partners", "{{job.parameters.partners}}"]
    }
  }

  # Every set of live product lists that name a good in common, split into its exclusive parts. It reads the files
  # the dbt build writes to list_sets/ under the base path and the trade by code, nothing the other tasks write, so it
  # waits for covered_shares alone and runs beside the other four.
  task {
    task_key        = "list_sets"
    job_cluster_key = "spark"
    depends_on {
      task_key = "covered_shares"
    }
    spark_python_task {
      source      = "GIT"
      python_file = "spark/jobs/list_sets.py"
      parameters  = ["--base", var.databricks_base_path, "--partners", "{{job.parameters.partners}}"]
    }
  }

  # Note 52's covered shares by 10-digit line for the partners Census gives lines for (Canada and Mexico, in the
  # chapters of the job parameter line_chapters): it reads census/usmca_monthly_hts10_all/*.csv under the base path
  # and the trade by code, writes
  # comtrade/covered_share_codes.csv and rewrites those partners' rows of the covered_shares.csv the first task wrote,
  # so it waits for covered_shares alone; no other task reads that file.
  task {
    task_key        = "covered_shares_hts10"
    job_cluster_key = "spark"
    depends_on {
      task_key = "covered_shares"
    }
    spark_python_task {
      source      = "GIT"
      python_file = "spark/jobs/covered_shares_hts10.py"
      parameters = ["--base", var.databricks_base_path, "--partners", "{{job.parameters.partners}}",
      "--chapters", "{{job.parameters.line_chapters}}"]
    }
  }

  # The EU's notified lists matched to each member's imports from the US by 8-digit CN line: it reads
  # eurostat/imports_from_us_cn8.csv and wto/notice_lines.csv under the base path and writes eurostat/listed_codes.csv
  # and eurostat/listed_groups.csv, which no other task reads, so it waits for none and none waits for it.
  task {
    task_key        = "eu_listed_lines"
    job_cluster_key = "spark"
    spark_python_task {
      source      = "GIT"
      python_file = "spark/jobs/eu_listed_lines.py"
      parameters  = ["--base", var.databricks_base_path, "--partners", "{{job.parameters.partners}}"]
    }
  }

  # The bound duty of every tariff line of the WTO Schedules read, averaged by product group, simple and weighted by
  # US exports to each place: it reads wto/bound_lines.csv, wto/bound_places.csv, wto/bound_editions.csv, the US
  # exports of wto/ and hs/hs6_codes.csv under the base path and the seed warehouse/seeds/hs_correlations.csv of the
  # bundle's files, walks each Schedule's codes to HS2022 through the WCO's correlation tables and writes
  # wto/bound_groups.csv, which no other task reads, so it waits for none and none waits for it.
  task {
    task_key        = "bound_rates"
    job_cluster_key = "spark"
    spark_python_task {
      source      = "GIT"
      python_file = "spark/jobs/bound_rates.py"
      parameters  = ["--base", var.databricks_base_path, "--partners", "{{job.parameters.partners}}"]
    }
  }

  # Canada's and Mexico's imports and USMCA claims by month and 10-digit line in every chapter: it reads
  # census/usmca_monthly_hts10_all/*.csv under the base path and writes census/usmca_claims_hts10_all.csv, which a dbt
  # test holds to the model usmca_claims_monthly_hts10_all and no other task reads, so it waits for none.
  task {
    task_key        = "usmca_claims_hts10"
    job_cluster_key = "spark"
    spark_python_task {
      source      = "GIT"
      python_file = "spark/jobs/usmca_claims_hts10.py"
      parameters  = ["--base", var.databricks_base_path, "--partners", "{{job.parameters.partners}}"]
    }
  }

  # The ad valorem equivalents of the duties Switzerland's Schedule binds per 100 kg: it reads the bound lines, the US
  # exports with their net weights and the IMF's exchange rate under the base path and writes wto/bound_unit_aves.csv,
  # which a dbt test holds to the model int_bound_unit_aves and no other task reads, so it waits for none.
  task {
    task_key        = "bound_unit_aves"
    job_cluster_key = "spark"
    spark_python_task {
      source      = "GIT"
      python_file = "spark/jobs/bound_unit_aves.py"
      parameters  = ["--base", var.databricks_base_path, "--partners", "{{job.parameters.partners}}"]
    }
  }
}
