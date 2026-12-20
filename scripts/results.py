"""Print the figures in the README's Results section, computed from the stored data.

    python scripts/results.py

Nothing is fetched; the same data gives the same output.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tariffatlas import analysis, impact, market_refresh, market_tests, model_check, recorded, trade_shift  # noqa: E402
from tariffatlas.paths import DATA                                         # noqa: E402
from tariffatlas.store import default_store                                # noqa: E402

BILLION = 1e9


def recorded_section(store):
    shift = recorded.shift(store, 2024, 2025)
    rows = {r["iso3"]: r for r in shift["rows"]}
    print("1. Recorded US imports, 2024 to 2025 (IMF)")
    print("   All partners: $%.1f bn -> $%.1f bn (%+.2f%%)" % (
        shift["world_before"] / BILLION, shift["world_after"] / BILLION,
        shift["world_change"] / shift["world_before"] * 100))
    for iso3 in ("CHN", "TWN", "VNM", "MEX", "CAN"):
        r = rows[iso3]
        print("   %-8s $%6.1f bn -> $%6.1f bn (%+6.2f%%), share %5.2f%% -> %5.2f%%" % (
            r["name"][:8], r["before"] / BILLION, r["after"] / BILLION, r["change_pct"],
            r["share_before"], r["share_after"]))
    print()


def model_section(store):
    model = trade_shift.every_origin(store)
    check = model_check.compare(model, recorded.shift(store, 2024, 2025), 5e9)
    lost = sum(p["record_says_lost"] for p in check["pairs"])
    print("2. Every-origin model against the record (origins with at least $5 bn of US imports in 2024)")
    print("   Model, all imports under today's duties: %+.2f%%; record, 2024 to 2025: %+.2f%%" % (
        check["model_pct"], check["record_pct"]))
    print("   Origins compared: %d" % check["n"])
    print("   Spearman rank correlation, predicted vs recorded %% change: %+.3f (p = %.2f)" % (
        check["spearman"], check["p"]))
    print("   Gained or lost ground as the model said: %d of %d" % (check["hits"], check["n"]))
    print("   Origins that really lost share: %d of %d (guessing 'all lose' gets this many right)" % (
        lost, check["n"]))
    worst = sorted(check["pairs"], key=lambda p: p["predicted_pct"] - p["recorded_pct"])[:5]
    print("   Largest misses (predicted vs recorded):",
          ", ".join("%s %+.1f%% vs %+.1f%%" % (p["iso3"], p["predicted_pct"], p["recorded_pct"]) for p in worst))
    print()


def event_section(size=12):
    market = json.loads(market_refresh.study_file(DATA, size).read_text(encoding="utf-8"))
    rows = market_tests.tabulate(market)
    below = market_tests.count_below(rows)
    print("3. Event study of %d US industries on real returns, two windows (signing day and next; ten days before)"
          % size)
    print("   Averages tested: %d; largest |t|: %.2f" % (len(rows), max(abs(r["t"]) for r in rows)))
    print("   Below 5%%: t test %d, calendar-time %d, adjusted t %d, sign %d, rank %d; after Holm %d, after "
          "Benjamini-Hochberg %d; calendar-time after Holm %d, after Benjamini-Hochberg %d" % (
              below["p"], below["calendar_p"], below["adjusted_p"], below["sign"], below["rank"], below["holm"],
              below["bh"], below["calendar_holm"], below["calendar_bh"]))
    largest = max(rows, key=lambda r: abs(r["t"]))
    print("   Largest |t|: %s after %s (%s window), %d events, p %.3f" % (
        largest["industry"], largest["direction"], largest["window"], largest["events"], largest["p"]))
    for direction, block in market["pre_event"]["directions"].items():
        o = block["overlap"]
        print("   Pre-event window, %s: %d events, %d share days with another, %d pairs share %d days; "
              "%d event-days on %d trading days" % (direction, o["events"], o["events_sharing"], o["pairs_sharing"],
                                                    o["shared_days"], o["event_days"], o["calendar_days"]))
    for r in sorted((r for r in rows if r["window"] == "pre"), key=lambda r: r["p"])[:3]:
        print("     %s after %s, before signing: average %.2f, t %.2f (p %.3f), adjusted t %.2f (p %.3f), "
              "calendar-time %.3f a day over %d days, t %.2f (p %.3f)" % (
                  r["industry"], r["direction"], r["mean"], r["t"], r["p"], r["adjusted_t"], r["adjusted_p"],
                  r["calendar_mean"], r["calendar_days"], r["calendar_t"], r["calendar_p"]))
    best = min(rows, key=lambda r: r["calendar_p"])
    print("   Smallest calendar-time p: %s after %s (%s window), t %.2f over %d days, p %.3f, Holm %.3f" % (
        best["industry"], best["direction"], best["window"], best["calendar_t"], best["calendar_days"],
        best["calendar_p"], best["calendar_holm"]))
    placebo = json.loads(market_refresh.placebo_file(DATA, size).read_text(encoding="utf-8"))
    rows = market_tests.tabulate(market, placebo)
    below = market_tests.count_below(rows)
    passed = placebo["passed"]
    print("   Placebo dates: %d runs of %s days from %d candidates (seed %d)" % (
        placebo["runs"], "+".join(str(n) for n in placebo["draw"].values()), placebo["candidate_days"], placebo["seed"]))
    print("   Runs with at least one average below 5%% by the t test: %.1f%%; mean per run %.2f; real study %d" % (
        100 * (1 - passed["runs_by_count"].get("0", 0) / placebo["runs"]), passed["mean"], passed["real"]))
    print("   Below 5%% against placebo averages: %d (after Holm %d); against placebo t: %d" % (
        below["placebo"], below["placebo_holm"], below["placebo_t"]))
    for r in sorted((r for r in rows if r["window"] == "signing"), key=lambda r: r["placebo"])[:3]:
        spread = placebo["directions"][r["direction"]][r["industry"]]
        print("     %s after %s: average %.2f, placebo 2.5%%-97.5%% %.2f to %.2f, p average %.3f (Holm %.3f), "
              "t %.2f, p t %.3f" % (r["industry"], r["direction"], r["mean"], spread["percentiles"][0],
                                    spread["percentiles"][-1], r["placebo"], r["placebo_holm"], r["t"], r["placebo_t"]))
    matched = placebo["matched"]
    print("   Matched to the market move: event days by tenth of candidates' move %s" % (
        {d: n for d, n in matched["events_by_decile"].items()},))
    print("   Runs with at least one average below 5%% by the t test: %.1f%%; mean per run %.2f" % (
        100 * (1 - matched["passed"]["runs_by_count"].get("0", 0) / placebo["runs"]), matched["passed"]["mean"]))
    print("   Below 5%% against matched averages: %d (after Holm %d); against matched t: %d" % (
        below["matched"], below["matched_holm"], below["matched_t"]))
    for r in sorted((r for r in rows if r["window"] == "signing"), key=lambda r: r["matched"])[:3]:
        spread = matched["directions"][r["direction"]][r["industry"]]
        print("     %s after %s: matched 2.5%%-97.5%% %.2f to %.2f, p average %.3f (Holm %.3f), p t %.3f" % (
            r["industry"], r["direction"], spread["percentiles"][0], spread["percentiles"][-1], r["matched"],
            r["matched_holm"], r["matched_t"]))
    stormy = placebo["volatility_matched"]
    print("   Matched to each industry's own volatility over the %d days ending %d before the window:" % (
        stormy["volatility_days"], stormy["gap_days"] + 1))
    print("   Industry-event pairs by tenth of the industry's own volatility: %s" % (
        [sum(found["events_by_decile"][d][k] for found in stormy["industries"].values() for d in found["events_by_decile"])
         for k in range(10)],))
    print("   Runs with at least one average below 5%% by the t test: %.1f%%; mean per run %.2f" % (
        100 * (1 - stormy["passed"]["runs_by_count"].get("0", 0) / placebo["runs"]), stormy["passed"]["mean"]))
    print("   Below 5%% against volatility-matched averages: %d (after Holm %d); against their t: %d" % (
        below["volatility"], below["volatility_holm"], below["volatility_t"]))
    for r in sorted(rows, key=lambda r: r["volatility"])[:3]:
        spread = (stormy if r["window"] == "signing" else placebo["pre_event"]["volatility_matched"])[
            "directions"][r["direction"]][r["industry"]]
        print("     %s after %s (%s window): volatility-matched 2.5%%-97.5%% %.2f to %.2f, p average %.3f (Holm %.3f), "
              "p t %.3f" % (r["industry"], r["direction"], r["window"], spread["percentiles"][0],
                            spread["percentiles"][-1], r["volatility"], r["volatility_holm"], r["volatility_t"]))
    pre = placebo["pre_event"]
    print("   Pre-event window placebo: %d runs of %s days from %d candidates; shared days real %s, mean per run %s "
          "(any day), %s (matched), %s (volatility-matched)" % (
              pre["runs"], "+".join(str(n) for n in pre["draw"].values()), pre["candidate_days"],
              pre["shared_days"]["real"], pre["shared_days"]["placebo"], pre["shared_days"]["matched"],
              pre["shared_days"]["volatility_matched"]))
    print("   Runs with at least one pre-event average below 5%% by the t test: %.1f%%; real study %d" % (
        100 * (1 - pre["passed"]["runs_by_count"].get("0", 0) / pre["runs"]), pre["passed"]["real"]))
    for r in sorted((r for r in rows if r["window"] == "pre"), key=lambda r: r["matched"])[:3]:
        print("     %s after %s, before signing: p average any day %.3f (Holm %.3f), matched %.3f (Holm %.3f), "
              "volatility-matched %.3f (Holm %.3f); p t %.3f / %.3f / %.3f" % (
                  r["industry"], r["direction"], r["placebo"], r["placebo_holm"], r["matched"], r["matched_holm"],
                  r["volatility"], r["volatility_holm"], r["placebo_t"], r["matched_t"], r["volatility_t"]))
    shifted = pre.get("shifted")
    if shifted:
        print("   Pre-event windows shifted together: %d offsets allowed (%d to %d trading days), %d drawn; shared days "
              "of every draw %s" % (shifted["offsets_allowed"], shifted["offset_range"][0], shifted["offset_range"][1],
                                    shifted["offsets_drawn"], shifted["shared_days_every_draw"]))
        print("   Runs with at least one pre-event average below 5%% by the t test: %.1f%%; mean per run %.2f "
              "(any day %.2f)" % (100 * (1 - shifted["passed"]["runs_by_count"].get("0", 0) / pre["runs"]),
                                  shifted["passed"]["mean"], pre["passed"]["mean"]))
        pre_rows = [r for r in rows if r["window"] == "pre"]
        print("   Pre-event averages below 5%%: against any day %d, shifted %d (Holm %d, BH %d over %d); against the "
              "placebo t %d, shifted t %d" % (
                  sum(r["placebo"] < 0.05 for r in pre_rows), below["shifted"], below["shifted_holm"],
                  below["shifted_bh"], len(pre_rows), sum(r["placebo_t"] < 0.05 for r in pre_rows), below["shifted_t"]))
        for r in sorted(pre_rows, key=lambda r: r["shifted"])[:3]:
            spread = shifted["directions"][r["direction"]][r["industry"]]
            print("     %s after %s, before signing: shifted 2.5%%-97.5%% %.2f to %.2f, p average %.3f (Holm %.3f, "
                  "BH %.3f), p t %.3f" % (r["industry"], r["direction"], spread["percentiles"][0],
                                          spread["percentiles"][-1], r["shifted"], r["shifted_holm"], r["shifted_bh"],
                                          r["shifted_t"]))
    if "shifted_draws" in pre:
        print("   Shifted draws by side: %s" % pre["shifted_draws"])
        for key in ("shifted", "shifted_forward"):
            side = pre[key]
            if side["draws"]:
                print("     %s: %d offsets (%d to %d), %d of %d averages below 5%% (Holm %d, BH %d); mean share of "
                      "placebo averages beyond the real one %.3f, %d averages with under 2.5%% beyond" % (
                          side["side"], side["offsets_allowed"], side["offset_range"][0], side["offset_range"][1],
                          below[key], side["beyond"]["averages"], below[key + "_holm"], below[key + "_bh"],
                          side["beyond"]["mean_share"], side["beyond"]["under_2_5_percent"]))
            else:
                closest = side["closest"]
                print("     %s: no offset fits; %d trading days follow the last real window, and the closest of the %d "
                      "offsets that keep the set in the data (%+d) moves %d of %d windows off the candidate days" % (
                          side["side"], side["trading_days_after_last_window"], closest["fit_in_data"],
                          closest["offset"], closest["windows_off"], closest["windows"]))
        grouped = pre.get("grouped_forward")
        if grouped and grouped["draws"]:
            print("     after, group by group: %d groups, %d runs, %d of %d averages below 5%% (Holm %d, BH %d); mean "
                  "share of placebo averages beyond the real one %.3f" % (
                      grouped["groups"], grouped["draws"], below["grouped_forward"], grouped["beyond"]["averages"],
                      below["grouped_forward_holm"], below["grouped_forward_bh"], grouped["beyond"]["mean_share"]))
        elif grouped:
            print("     after, group by group: no draw fits; %d groups need %d trading days, %d are free%s" % (
                grouped["groups"], grouped["room"]["days_needed"], grouped["room"]["days_free"],
                "; the closest of %d tries leaves %d groups sharing a day" % (
                    grouped["closest"]["tries"], grouped["closest"]["groups_clashing"])
                if grouped.get("closest") else ""))


CODE_KEYS = ("cover_high", "cover_low", "code_trade", "code_year", "claimed_share", "claimed_usd",
             "claimed_base_usd", "claimed_scope")
CLAIM_KEYS = ("claimed_share", "claimed_usd", "claimed_base_usd", "claimed_scope")


def scenario_section(store):
    """Each country's live duty with the exemption lists matched to its trade by code, and with the flat
    coverage assumption the scenario used before the lists were read."""
    print("4. Country scenarios with the exemption lists of US notes 50 and 52 and, for Canada and Mexico, the share "
          "entered free under USMCA (US imports side, 4,000 draws)")
    for iso3 in ("CAN", "MEX", "CHN"):
        result = analysis.analyse(store, iso3)
        run = result["imports"]
        groups = run["groups"]
        before = sum(g["imports"] for g in groups)
        coded = [g for g in groups if "cover_high" in g]
        high = sum(g["imports"] * g["cover_high"] for g in coded) / sum(g["imports"] for g in coded)
        low = sum(g["imports"] * g["cover_low"] for g in coded) / sum(g["imports"] for g in coded)
        flat = [{k: v for k, v in g.items() if k not in CODE_KEYS} for g in groups]
        flat_lost = impact.central(flat, impact.US_IMPORTS)["lost_sales"]
        flat_band = impact.simulate(flat, impact.US_IMPORTS)["lost_sales"]
        band = run["band"]["lost_sales"]
        print("   %s, heading %s (%g points), trade in the scenario $%.1f bn, WITS %s" % (
            store.name(iso3), result["heading"]["htsno"], result["points"], before / BILLION,
            run["citation"]["period"]))
        print("     groups matched by code: %d of %d; share the duty reaches, trade-weighted: %.1f%% if no "
              "condition is met, %.1f%% if all are" % (len(coded), len(groups), high * 100, low * 100))
        print("     lost sales, central (5%%-95%%): $%.2f bn ($%.2f bn to $%.2f bn); with the flat coverage "
              "assumption: $%.2f bn ($%.2f bn to $%.2f bn)" % (
                  run["central"]["lost_sales"] / BILLION, band["p5"] / BILLION, band["p95"] / BILLION,
                  flat_lost / BILLION, flat_band["p5"] / BILLION, flat_band["p95"] / BILLION))
        claimed = [g for g in coded if "claimed_share" in g]
        if claimed:
            base = sum(g["claimed_base_usd"] for g in claimed)
            midpoint = [{k: v for k, v in g.items() if k not in CLAIM_KEYS} for g in groups]
            mid_lost = impact.central(midpoint, impact.US_IMPORTS)["lost_sales"]
            mid_band = impact.simulate(midpoint, impact.US_IMPORTS)["lost_sales"]
            print("     entered free under USMCA, %s (Census): $%.1f bn of $%.1f bn in the %d groups (%.1f%%), "
                  "one share per group in place of the condition_met range" % (
                      result["usmca"]["period"], sum(g["claimed_usd"] for g in claimed) / BILLION, base / BILLION,
                      len(claimed), 100 * sum(g["claimed_usd"] for g in claimed) / base))
            print("     with condition_met drawn from 0 to 1 instead (centre 0.5): $%.2f bn ($%.2f bn to $%.2f bn)" % (
                mid_lost / BILLION, mid_band["p5"] / BILLION, mid_band["p95"] / BILLION))
            for w in result["usmca_windows"]:
                print("     claimed share over %s (%s), off %s: %.2f%%, lost sales $%.2f bn%s" % (
                    w["window"], w["months"], result["usmca_scope"], 100 * w["share"], w["lost_sales"] / BILLION,
                    " (used)" if w["used"] else ""))
    print()


def binding_section(store):
    """Room under WTO bindings, all products, for the ten largest US suppliers of 2024 (IMF)."""
    print("5. Binding overhang, all products: bound minus MFN simple average (WITS via World Bank WDI)")
    suppliers = sorted((iso for iso in store.us_imports if iso not in ("WLD", "USA") and 2024 in store.us_imports[iso]),
                       key=lambda iso: -store.us_imports[iso][2024])[:10]
    for iso3 in suppliers:
        rows = {r["product_group"]: r for r in store.bindings(iso3)}
        row = rows.get("All Products")
        if row is None:
            print("   %s: no bound rate in the source" % store.name(iso3))
        elif row["overhang"] is not None:
            print("   %s, %d: bound %.2f%%, MFN %.2f%%, %.2f%% of lines bound -> overhang %.2f points" % (
                store.name(iso3), row["year"], row["bound_simple"], row["mfn_simple"], row["bound_lines_share"],
                row["overhang"]))
        else:
            print("   %s, %d: bound %.2f%%, MFN %.2f%%, %.2f%% of lines bound -> %s, no overhang" % (
                store.name(iso3), row["year"], row["bound_simple"], row["mfn_simple"], row["bound_lines_share"],
                row["binding"]))
    judged = [r for iso in store.bound for r in store.bindings(iso) if r["product_group"] == "All Products"]
    print("   All %d reporters with bound rates: %s" % (len(judged), ", ".join(
        "%s %d" % (b, sum(r["binding"] == b for r in judged)) for b in ("fully bound", "partly bound", "not comparable"))))
    print()


def taiwan_section(store):
    """Taiwan's ordinary US rate from its own trade by code (data/comtrade/ordinary_rates.csv) against the US MFN
    average over all origins (WITS) that its scenarios used before, and what the change does to its scenario."""
    print("6. Taiwan's ordinary US rate from its own trade by code (UN Comtrade 2023, HTS chapters 1 to 97)")
    own, world = store.ordinary_rates("TWN"), store.table(analysis.US, analysis.WORLD)
    imports = sum(r["imports_usd"] for r in own.values())
    ad_valorem = sum(r["ad_valorem_usd"] for r in own.values())
    lines = sum(r["ad_valorem_lines"] for r in own.values())
    simple = sum(r["simple_average"] * r["ad_valorem_lines"] for r in own.values() if r["ad_valorem_lines"]) / lines
    weighted = sum(r["weighted_average"] * r["ad_valorem_usd"] for r in own.values() if r["ad_valorem_usd"]) / ad_valorem
    print("   All groups: $%.1f bn by code; %d ad valorem subheadings, simple %.2f%%, trade-weighted %.2f%%; "
          "US MFN over all origins, weighted: %.2f%% (WITS %d)" % (
              imports / BILLION, lines, simple, weighted, world.total["mfn_weighted"], world.year))
    print("   Trade at specific, compound or other rates, not averaged: $%.2f bn (%.2f%%) on %d subheadings" % (
        sum(r["other_usd"] for r in own.values()) / BILLION,
        100 * sum(r["other_usd"] for r in own.values()) / imports, sum(r["other_lines"] for r in own.values())))
    with_lines = lines + sum(r["ave_lines"] for r in own.values())
    with_usd = ad_valorem + sum(r["ave_usd"] or 0.0 for r in own.values())
    simple_ave = sum(r["simple_average_with_ave"] * (r["ad_valorem_lines"] + r["ave_lines"])
                     for r in own.values() if r["simple_average_with_ave"] is not None) / with_lines
    weighted_ave = sum(r["weighted_average_with_ave"] * (r["ad_valorem_usd"] + (r["ave_usd"] or 0.0))
                       for r in own.values() if r["weighted_average_with_ave"] is not None) / with_usd
    print("   With ad valorem equivalents of the rates per unit: %d more subheadings ($%.2f bn), simple %.2f%%, "
          "trade-weighted %.2f%%; still left out: $%.2f bn on %d subheadings" % (
              with_lines - lines, (with_usd - ad_valorem) / BILLION, simple_ave, weighted_ave,
              (imports - with_usd - sum(r["unmatched_usd"] for r in own.values())) / BILLION,
              sum(r["other_lines"] - r["ave_lines"] for r in own.values())))
    for group in ("Food Products", "Vegetable", "Textiles and Clothing", "Footwear"):
        r = own[group]
        print("   %-21s ad valorem only: simple %.2f%%, weighted %.2f%%; with AVE: simple %.2f%%, weighted %.2f%% "
              "(%d of %d subheadings at rates per unit converted)" % (
                  group, r["simple_average"], r["weighted_average"], r["simple_average_with_ave"],
                  r["weighted_average_with_ave"], r["ave_lines"], r["other_lines"]))
    for group in ("Mach and Elec", "Metals", "Plastic or Rubber", "Footwear", "Fuels"):
        r = own[group]
        print("   %-17s $%5.1f bn: simple %.2f%%, weighted %.2f%%, all origins %.2f%%; not ad valorem %.1f%% of trade" % (
            group, r["imports_usd"] / BILLION, r["simple_average"], r["weighted_average"],
            world.rows[group]["mfn_weighted"], 100 * r["other_usd"] / r["imports_usd"]))
    result = analysis.analyse(store, "TWN")
    groups = result["imports"]["groups"]
    old = []
    for g in groups:
        rate = world.rows[g["group"]]["mfn_weighted"]
        extra = impact.effective_extra(result["points"], result["kind"], rate)
        old.append(dict(g, old_rate=rate / 100, extra_rate=extra / 100, extra_points=extra))
    band = result["imports"]["band"]["lost_sales"]
    print("   Scenario, heading %s (%g points in total), trade $%.1f bn: lost sales $%.2f bn ($%.2f bn to $%.2f bn); "
          "at the all-origin MFN rates: $%.2f bn" % (
              result["heading"]["htsno"], result["points"], sum(g["imports"] for g in groups) / BILLION,
              result["imports"]["central"]["lost_sales"] / BILLION, band["p5"] / BILLION, band["p95"] / BILLION,
              impact.central(old, impact.US_IMPORTS)["lost_sales"] / BILLION))
    print()


# The partners with trade by code before the run of the 40 largest partners (issue 64).
EARLIER = ("CAN", "MEX", "CHN", "TWN", "VNM", "DEU", "JPN", "KOR", "IND")


def own_rate(own):
    """The trade-weighted ordinary US rate over every group of a partner's own goods, with the AVEs where the
    file has them (else the ad valorem lines only), and the dollars it is weighted over."""
    usd, total = 0.0, 0.0
    for r in own.values():
        if r["weighted_average_with_ave"] is not None:
            weight = r["ad_valorem_usd"] + (r["ave_usd"] or 0.0)
            usd, total = usd + weight, total + weight * r["weighted_average_with_ave"]
        elif r["weighted_average"] is not None:
            usd, total = usd + r["ad_valorem_usd"], total + r["ad_valorem_usd"] * r["weighted_average"]
    return total / usd, usd


def new_partners_section(store):
    """The partners that came in with the runs of the trade DAG: how much of their IMF total the codes cover,
    the share of their trade the country-wide duty reaches, their scenario with and without it, and the
    ordinary rate on their own goods against the all-origin average, split into the mix of groups and the mix
    inside groups."""
    import csv
    print("7. Partners that left the coverage assumption with the runs of the trade DAG (UN Comtrade 2023)")
    with (DATA / "comtrade" / "coverage_report.csv").open(newline="", encoding="utf-8") as handle:
        report = {r["partner"]: r for r in csv.DictReader(handle)}
    world = store.table(analysis.US, analysis.WORLD)
    every = trade_shift.every_origin(store)
    coded = set(every["covered_by_code"])
    new = [p for p in report if p not in EARLIER]
    print("   Partners with trade by code: %d (%d before); every-origin rows on covered shares: %d" % (
        len(report), len(EARLIER), len(coded)))
    short = [p for p in report if report[p]["share_cif"] and float(report[p]["share_cif"]) < 0.95]
    cleared = [p for p in short if report[p]["flagged_cif"] == "no"]
    print("   Codes alone more than 5%% short of the IMF total, 2023: %d; chapter 99 closes the gap of %d: %s" % (
        len(short), len(cleared), ", ".join(cleared)))
    for basis, flag, share in (("CIF", "flagged_cif", "share_with_chapter99_cif"),
                               ("FOB", "flagged", "share_with_chapter99_fob")):
        flagged = [p for p in report if report[p][flag] == "yes"]
        below = [p for p in flagged if float(report[p][share]) < 1]
        print("   Codes and chapter 99 at %s flagged beyond 5%%: %d, %d of them below the IMF total: %s" % (
            basis, len(flagged), len(below),
            ", ".join("%s %.1f%%" % (p, 100 * float(report[p][share])) for p in flagged) or "none"))
    for iso3 in new:
        line = report[iso3]
        result = analysis.analyse(store, iso3)
        run = result["imports"]
        text = "   %-3s rank %2s, codes %s%% of IMF" % (iso3, line["rank"],
                                                        "%.1f" % (100 * float(line["share_cif"])) if line["share_cif"] else "?")
        if run:
            groups = run["groups"]
            codes = [g for g in groups if "cover_high" in g]
            reach = (sum(g["imports"] * g["cover_high"] for g in codes) / sum(g["imports"] for g in codes)
                     if codes else None)
            flat = [{k: v for k, v in g.items() if k not in CODE_KEYS} for g in groups]
            text += "; %s %s, reach %s; lost sales $%.2f bn (flat coverage $%.2f bn)" % (
                result["heading"]["htsno"] if result["heading"] else "no heading", result["rates_from"],
                "%.1f%%" % (100 * reach) if reach is not None else "-", run["central"]["lost_sales"] / BILLION,
                impact.central(flat, impact.US_IMPORTS)["lost_sales"] / BILLION)
        own = store.ordinary_rates(iso3)
        if own:
            rate, usd = own_rate(own)
            weights = {g: r["imports_usd"] for g, r in own.items() if g in world.rows and
                       world.rows[g]["mfn_weighted"] is not None}
            mixed = sum(w * world.rows[g]["mfn_weighted"] for g, w in weights.items()) / sum(weights.values())
            text += "; own goods %.2f%%, all origins %.2f%%, all origins at its group mix %.2f%%" % (
                rate, world.total["mfn_weighted"], mixed)
        print(text + ("; every-origin row by code" if iso3 in coded else ""))
    print()


def diversion_claims_section(store):
    """Canada's and Mexico's diversion results with each group's share claimed off note 52's lists over each window
    of months (the latest 12 used, as on the country page) and with half of the conditional trade taken to meet the
    USMCA condition (before the claims)."""
    print("8. Diversion and every-origin pages, Canada and Mexico: USMCA claims off note 52's lists by window, "
          "against half")
    windows, store.usmca_windows = store.usmca_windows, {}
    try:
        before = {iso3: trade_shift.run(store, iso3) for iso3 in ("CAN", "MEX")}
        every_before = trade_shift.every_origin(store)
    finally:
        store.usmca_windows = windows
    every = trade_shift.every_origin(store)
    rows_before = {r["iso3"]: r for r in every_before["rows"]}
    for iso3 in ("CAN", "MEX"):
        now = trade_shift.run(store, iso3)
        print("   %s, %s: half met, CES change for %s $%.2f bn, for others $%.2f bn; every origin at once $%.2f bn" % (
            store.name(iso3), now["coverage_heading"]["htsno"], store.name(iso3),
            before[iso3]["totals"]["ces"]["target"] / BILLION, before[iso3]["totals"]["ces"]["rest"] / BILLION,
            rows_before[iso3]["change"] / BILLION))
        origin = {w["window"]: w["origins"][iso3] for w in every["usmca_windows"]}
        for w in now["usmca_windows"]:
            print("     %s (%s)%s: claimed share %.2f%%, CES change for %s $%.2f bn, for others $%.2f bn; "
                  "every origin at once: share %.2f%%, change $%.2f bn" % (
                      w["window"], w["months"], ", used" if w["used"] else "", 100 * w["share"], store.name(iso3),
                      w["totals"]["ces"]["target"] / BILLION, w["totals"]["ces"]["rest"] / BILLION,
                      100 * origin[w["window"]]["share"], origin[w["window"]]["change"] / BILLION))
    print("   every origin at once, all US imports: half met $%.2f bn; %s" % (
        every_before["change"] / BILLION, "; ".join("%s $%.2f bn" % (w["window"], w["change"] / BILLION)
                                                     for w in every["usmca_windows"])))
    print()


def main():
    store = default_store()
    recorded_section(store)
    model_section(store)
    for size in market_refresh.SIZES:
        event_section(size)
    print()
    scenario_section(store)
    binding_section(store)
    taiwan_section(store)
    new_partners_section(store)
    diversion_claims_section(store)


if __name__ == "__main__":
    main()
