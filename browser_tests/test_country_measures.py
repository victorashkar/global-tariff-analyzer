"""The notified-against-enacted section of a country page (issue 186), driven as a reader drives it: a CN code and a
date typed into its form, and the label that says whether the answer is the enacted rate or the notified one.

The expected sentences are those of the stored acts read on 19 December 2026: soya beans, CN 1201 90 00, are in
Annex V of Implementing Regulation (EU) 2025/1564 at 25% from 1 December 2025, suspended from 6 August 2025 by
2025/1727 and since by 2026/295 and 2026/1893; CN 0510 00 00 (ambergris and other animal matter) is on the EU's
notice G/L/1574 but on no annex.
"""
from playwright.sync_api import expect


def look_up(page, app_url, iso3, code, day):
    page.goto(app_url + "/country/" + iso3)
    section = page.locator("#enacted")
    section.locator("input[name=measure_code]").fill(code)
    section.locator("input[name=measures_on]").fill(day)
    section.get_by_role("button", name="Look up").click()
    expect(page).to_have_url(app_url + "/country/%s?measures_on=%s&measure_code=%s#enacted"
                             % (iso3, day, code.replace(" ", "+")))
    return page.locator("#measure-answer")


def test_an_enacted_line_is_labelled_enacted_rate_with_its_act_and_date(page, app_url):
    answer = look_up(page, app_url, "DEU", "1201 90 00", "2025-12-01")
    expect(answer.locator(".measure-label")).to_have_text("Enacted rate")
    expect(answer).to_contain_text("CN 1201 90 00, 25% under Implementing Regulation (EU) 2025/1564, Annex V, from "
                                   "2025-12-01; on 2025-12-01 pending (suspended by 2025/1727); notified at 25% in "
                                   "G/L/1237/Suppl.2.")


def test_a_line_only_notified_is_labelled_notified_rate(page, app_url):
    answer = look_up(page, app_url, "FRA", "0510 00 00", "2026-12-19")
    expect(answer.locator(".measure-label")).to_have_text("Notified rate")
    expect(answer).to_contain_text("a rate not named in G/L/1574; no enacted line on 2026-12-19.")
