"""The four files the dbt mart comtrade_imf_reconciliation reads, written with their headers only, for the
hand-made refreshes of the warehouse tests: with no IMF figure and no codes the mart is built empty."""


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
