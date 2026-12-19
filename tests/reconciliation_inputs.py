"""The four files the dbt mart comtrade_imf_reconciliation reads, written with their headers only, for the
hand-made refreshes of the warehouse tests: with no IMF figure and no codes the mart is built empty. Also a
monthly Census file by 10-digit number with its header only (the source census_monthly_hts10 reads a folder of
them): with no line, every month is read by 6-digit code (int_usmca_claims_parts). Census's charges by 10-digit
line with their header only: with no codes the mart freight_by_code is built empty. And the three files of the WTO
notices against US goods with their headers only: with no notice the mart partner_measures_on_us is built empty.
And the quota's monthly Census lines with their header only: with no month the mart quota_fill_monthly is built
empty. And the Spark step covered_shares_hts10's code shares with their header only: with no code the test that holds
them to int_note52_code_shares has nothing to compare. And Eurostat's CN lines with their header only: with no line,
every listed code is counted whole (basis '6-digit upper bound'). And the EU's enacted acts with their headers only. And the WTO Schedules' HS editions with their header
only, beside the stored code lists of the HS editions and the WCO's tables. And the Spark job usmca_claims_hts10's sums
by 10-digit line with their header only: with no row the test that holds them to usmca_claims_monthly_hts10_all checks
nothing."""

import shutil

from tariffatlas import enacted, wto_refresh
from tariffatlas.paths import DATA
from tariffatlas.spark import usmca_claims_hts10
from tariffatlas.spark.covered_shares_hts10 import CODE_FIELDS
from tariffatlas.sources import census, census_exports, cts, eu_acts, eurostat, hs_correlation, wto


def write_empty(folder):
    (folder / "imf").mkdir(parents=True, exist_ok=True)
    (folder / "comtrade").mkdir(parents=True, exist_ok=True)
    (folder / "census").mkdir(parents=True, exist_ok=True)
    (folder / "imf" / "us_imports.csv").write_text("partner,year,imports_usd\n")
    (folder / "comtrade" / "chapter99.csv").write_text("partner,partner_code,year,chapter99_usd,reason\n")
    (folder / "comtrade" / "totals.csv").write_text("partner,partner_code,year,cif_usd,fob_usd\n")
    (folder / "census" / "country_totals.csv").write_text(
        "partner,year,general_customs_usd,general_charges_usd,general_cif_usd,consumption_customs_usd,"
        "consumption_charges_usd,consumption_cif_usd,chapter98_cif_usd,chapter99_cif_usd\n")
    if not (folder / "census" / census.CHARGES_FILE).exists():
        (folder / "census" / census.CHARGES_FILE).write_text(",".join(census.CHARGES_FIELDNAMES) + "\n")
    (folder / "hts").mkdir(parents=True, exist_ok=True)
    if not (folder / "hts" / "quotas.csv").exists():
        (folder / "hts" / "quotas.csv").write_text(
            "list_key,heading,note,subdivision,partner,unit,subheadings,first_year,first_year_limit,annual_from,"
            "annual_limit,quarter_limit,quote\n")
    if not (folder / "census" / "quota_lines_hts10.csv").exists():
        (folder / "census" / "quota_lines_hts10.csv").write_text(
            "heading,partner,year,hts10,unit1,quantity1,unit2,quantity2,value_usd\n")
    if not (folder / "census" / census.QUOTA_MONTHLY_FILE).exists():
        (folder / "census" / census.QUOTA_MONTHLY_FILE).write_text(",".join(census.QUOTA_MONTHLY_FIELDNAMES) + "\n")
    if not (folder / "census" / census.QUOTA_YEAR_FILE).exists():
        (folder / "census" / census.QUOTA_YEAR_FILE).write_text(",".join(census.QUOTA_MONTHLY_FIELDNAMES) + "\n")
    if not (folder / "census" / census.QUOTA_YEAR_HS6_FILE).exists():
        (folder / "census" / census.QUOTA_YEAR_HS6_FILE).write_text(",".join(census.QUOTA_HS6_FIELDNAMES) + "\n")
    if not (folder / "comtrade" / "covered_share_codes.csv").exists():
        (folder / "comtrade" / "covered_share_codes.csv").write_text(",".join(CODE_FIELDS) + "\n")
    if not (folder / "census" / usmca_claims_hts10.OUTPUT).exists():
        (folder / "census" / usmca_claims_hts10.OUTPUT).write_text(",".join(usmca_claims_hts10.FIELDS) + "\n")
    hts10 = folder / "census" / "usmca_monthly_hts10"
    hts10.mkdir(parents=True, exist_ok=True)
    if not any(hts10.glob("*.csv")):
        (hts10 / "2025-04.csv").write_text(
            "year,month,partner,hts10,program,rate_provision,kind,value_usd,dutiable_usd,duty_usd\n")
    # The monthly 10-digit files of every chapter (int_note52_line_shares): none, so every code keeps the even split.
    every_chapter = folder / "census" / census.HTS10_ALL_FOLDER
    every_chapter.mkdir(parents=True, exist_ok=True)
    if not any(every_chapter.glob("*.csv")):
        (every_chapter / "2025-04.csv").write_text(",".join(census.HTS10_MONTHLY_FIELDNAMES) + "\n")
    notices = folder / "wto"
    notices.mkdir(parents=True, exist_ok=True)
    for name, fields in (("notices.csv", wto.NOTICE_FIELDS), ("notice_lines.csv", wto_refresh.LINE_FIELDS),
                         ("us_exports_hs6.csv", wto_refresh.EXPORT_FIELDS)):
        if not (notices / name).exists():
            (notices / name).write_text(",".join(fields) + "\n")
    # The EU's enacted acts, annexes, lines and suspensions with their headers only: with no act the mart
    # partner_measure_lines holds the notified lines alone.
    enacted_folder = folder / "enacted"
    enacted_folder.mkdir(parents=True, exist_ok=True)
    for name, fields in ((enacted.ACTS, eu_acts.ACT_FIELDS), (enacted.ANNEXES, eu_acts.ANNEX_FIELDS),
                         (enacted.LINES, eu_acts.LINE_FIELDS), (enacted.SUSPENSIONS, eu_acts.SUSPENSION_FIELDS)):
        if not (enacted_folder / name).exists():
            (enacted_folder / name).write_text(",".join(fields) + "\n")
    # The HS editions' codes and the WCO's tables are the stored ones: the seed hs_correlations is read from them and
    # its tests find every row on its page.
    (folder / "hs").mkdir(parents=True, exist_ok=True)
    for name in (hs_correlation.CODES, hs_correlation.TEXTS):
        if not (folder / "hs" / name).exists():
            shutil.copy(DATA / "hs" / name, folder / "hs" / name)
    cn = folder.joinpath(*wto_refresh.CN_FOLDER)
    cn.mkdir(parents=True, exist_ok=True)
    if not (cn / wto_refresh.CN_LINES).exists():
        (cn / wto_refresh.CN_LINES).write_text(",".join(eurostat.FIELDS) + "\n")
    # US exports by Schedule B line and by 6-digit code: none, so the US side of partner_measures_on_us has no lines.
    for name, fields in ((census_exports.EXPORTS_SB8, census_exports.LINE_FIELDS),
                         (census_exports.EXPORTS_HS6, census_exports.CODE_FIELDS)):
        (folder / "census").mkdir(parents=True, exist_ok=True)
        if not (folder / "census" / name).exists():
            (folder / "census" / name).write_text(",".join(fields) + "\n")
    # The bound rates by tariff line: no Schedule read, so bound_rates_by_group builds with no rows.
    from tariffatlas.spark import bound_rates
    for name, fields in (("bound_lines.csv", cts.FIELDS), ("bound_places.csv", ["schedule", "place"]),
                         ("bound_editions.csv", cts.EDITION_FIELDS),
                         ("us_exports_bound_hs6.csv", ["partner", "year", "hs6", "value_usd"]),
                         ("bound_groups.csv", bound_rates.FIELDS)):
        if not (notices / name).exists():
            (notices / name).write_text(",".join(fields) + "\n")
