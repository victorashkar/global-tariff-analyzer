"""The SharePoint library of kept versions, run against a fake Graph transport that records every request.

Nothing here reaches Microsoft: the fake answers like Graph's documented replies, and the tests check what the code
would send. The worked example is case A of docs/WORKED_EXAMPLE_SHIPMENT.md (duty and fees owed 8,624.18) with
the code 7326.90.86 added; the typed rate wins over the code's, so every amount stays that of case A.
"""
import base64
import datetime
import hashlib
import io
import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from urllib.parse import parse_qs, quote

import openpyxl
import pptx
import pytest

import sharepoint_library
from tariffatlas import history
from tariffatlas.customs import sharepoint
from tariffatlas.paths import ROOT
from tariffatlas.web import create_app

LIBRARY = "https://contoso.sharepoint.com/sites/brokers/Kept%20shipment%20versions"
SETTINGS = sharepoint.Settings("tenant-1", "client-1", "/no/such/file.pem", LIBRARY)
ENVIRONMENT = {"SHAREPOINT_TENANT_ID": "tenant-1", "SHAREPOINT_CLIENT_ID": "client-1",
               "SHAREPOINT_CERTIFICATE_PATH": "/no/such/file.pem", "SHAREPOINT_LIBRARY_URL": LIBRARY}
UPLOAD = "https://contoso.sharepoint.com/_api/v2.0/drives/drive-1/items/upload-session-1"
GRAPH = "https://graph.microsoft.com/v1.0"
CASE_A = ("origin=CHN&price=48000&terms=CIF&freight=2400&insurance=180&assists=1500&hts=7326.90.86"
          "&rate=2.4%C2%A2%2Fkg+%2B+5%25&quantity=8000&transport=")
# The same inputs, sorted, blanks left out, then "|" and the schedule date: written out by hand.
CASE_A_CANONICAL = ("assists=1500&freight=2400&hts=7326.90.86&insurance=180&origin=CHN&price=48000&quantity=8000"
                    "&rate=2.4%C2%A2%2Fkg+%2B+5%25&terms=CIF|2026-12-09")
DEC9 = datetime.date(2026, 12, 9)


@dataclass
class Request:
    method: str
    url: str
    headers: dict
    body: bytes

    def json(self):
        return json.loads(self.body)


class FakeGraph:
    """Answers the requests the library makes as Graph documents them; `pages` are the library's list items."""

    def __init__(self, pages=()):
        self.requests, self.pages, self.made = [], list(pages), 0

    def __call__(self, method, url, headers, body):
        self.requests.append(Request(method, url, dict(headers), body))
        if url == GRAPH + "/sites/contoso.sharepoint.com:/sites/brokers":
            return self.answer({"id": "site-1"})
        if url == GRAPH + "/sites/site-1/drives?$select=id,name,webUrl":
            return self.answer({"value": [
                {"id": "drive-0", "name": "Documents", "webUrl": "https://contoso.sharepoint.com/sites/brokers/Shared%20Documents"},
                {"id": "drive-1", "name": "Kept shipment versions", "webUrl": LIBRARY}]})
        if method == "PUT" and "/content?" in url:
            return self.answer(self.item(url.split("root:/")[1].split(":")[0]), 201)
        if method == "POST" and url.endswith(":/createUploadSession"):
            return self.answer({"uploadUrl": UPLOAD, "expirationDateTime": "2026-12-12T00:00:00Z"})
        if url == UPLOAD:
            end, total = headers["Content-Range"].split("-")[1].split("/")
            if int(end) + 1 < int(total):
                return self.answer({"nextExpectedRanges": ["%d-" % (int(end) + 1)]}, 202)
            return self.answer(self.item("big.xlsx"), 201)
        if method == "PATCH" and url.endswith("/listItem/fields"):
            return self.answer(json.loads(body))
        if method == "GET" and "/list/items?" in url:
            return self.answer(self.pages.pop(0))
        return self.answer({"error": {"code": "itemNotFound"}}, 404)

    def item(self, name):
        self.made += 1
        return {"id": "item-%d" % self.made, "name": name, "webUrl": LIBRARY + "/" + name}

    @staticmethod
    def answer(payload, status=200):
        return status, {"Content-Type": "application/json"}, json.dumps(payload).encode("utf-8")

    def sent(self, method=None):
        return [r for r in self.requests if method is None or r.method == method]


class StubCredential:
    def token(self, send):
        return "test-token"


def library(graph):
    return sharepoint.Library(SETTINGS, graph, StubCredential())


def refuse(*request):
    raise AssertionError("nothing may be sent: %r" % (request,))


# Settings ---------------------------------------------------------------------------------------------------------

def test_with_no_settings_there_is_no_library_and_the_command_sends_nothing():
    assert sharepoint.Settings.from_environment({}) is None
    with pytest.raises(sharepoint.SettingsError, match="not set up"):
        sharepoint.Library(None, refuse)
    out = io.StringIO()
    assert sharepoint_library.main(["changed"], environ={}, send=refuse, out=out) == 2
    assert "stay in the shipment page's link" in out.getvalue()


@pytest.mark.parametrize("missing", sorted(ENVIRONMENT))
def test_any_one_setting_missing_is_named_and_nothing_is_sent(missing):
    partial = {name: value for name, value in ENVIRONMENT.items() if name != missing}
    with pytest.raises(sharepoint.SettingsError, match=missing):
        sharepoint.Settings.from_environment(partial)
    out = io.StringIO()
    assert sharepoint_library.main(["changed"], environ=partial, send=refuse, out=out) == 2
    assert missing in out.getvalue()


def test_all_four_settings_make_settings_and_the_library_address_must_be_https():
    assert sharepoint.Settings.from_environment(ENVIRONMENT) == SETTINGS
    with pytest.raises(sharepoint.SettingsError, match="https"):
        sharepoint.Settings.from_environment({**ENVIRONMENT, "SHAREPOINT_LIBRARY_URL": "http://x/sites/a/b"})


def test_the_library_address_splits_into_host_site_and_library():
    assert sharepoint.library_place(LIBRARY + "/Forms/AllItems.aspx") == (
        "contoso.sharepoint.com", "sites/brokers", "https://contoso.sharepoint.com/sites/brokers/Kept shipment versions")
    assert sharepoint.library_place("https://contoso.sharepoint.com/Shared%20Documents")[1] == ""
    with pytest.raises(sharepoint.SettingsError, match="no library"):
        sharepoint.library_place("https://contoso.sharepoint.com/sites/brokers")


# Uploads ----------------------------------------------------------------------------------------------------------

def test_a_file_over_4_mb_goes_up_in_an_upload_session_of_320_kib_multiples():
    """5,000,000 bytes: one piece of 10 x 327,680 = 3,276,800 bytes, then the 1,723,200 left."""
    graph = FakeGraph()
    item = library(graph).upload("big.xlsx", bytes(5_000_000))
    session, first, second = graph.requests[2:]
    assert (session.method, session.url) == ("POST", GRAPH + "/drives/drive-1/root:/big.xlsx:/createUploadSession")
    assert session.json() == {"item": {"@microsoft.graph.conflictBehavior": "replace", "name": "big.xlsx"}}
    assert session.headers["Authorization"] == "Bearer test-token"
    assert [(r.method, r.url) for r in (first, second)] == [("PUT", UPLOAD)] * 2
    assert first.headers["Content-Range"] == "bytes 0-3276799/5000000" and len(first.body) == 3_276_800
    assert second.headers["Content-Range"] == "bytes 3276800-4999999/5000000" and len(second.body) == 1_723_200
    assert first.headers["Content-Length"] == "3276800" and second.headers["Content-Length"] == "1723200"
    assert "Authorization" not in first.headers and "Authorization" not in second.headers
    assert item["name"] == "big.xlsx" and len(graph.requests) == 5


def test_a_file_of_exactly_4_mib_goes_up_in_one_put():
    graph = FakeGraph()
    library(graph).upload("edge.pptx", bytes(4 * 1024 * 1024))
    put = graph.requests[-1]
    assert (put.method, put.url) == (
        "PUT", GRAPH + "/drives/drive-1/root:/edge.pptx:/content?@microsoft.graph.conflictBehavior=replace")
    assert len(put.body) == 4_194_304 and len(graph.requests) == 3


# Publishing the worked example --------------------------------------------------------------------------------------

def test_the_worked_example_is_published_with_its_column_values(store):
    graph = FakeGraph()
    version = sharepoint.KeptVersion(CASE_A, DEC9)
    published = library(graph).publish(store, version, datetime.date(2026, 12, 14))
    version_id = hashlib.sha256(CASE_A_CANONICAL.encode()).hexdigest()[:12]
    assert version.id == version_id
    names = ["CHN-%s-worksheet.xlsx" % version_id, "CHN-%s-brief.pptx" % version_id]
    assert [name for name, _ in published] == names
    assert [(r.method, r.url.split("?")[0]) for r in graph.requests] == [
        ("GET", GRAPH + "/sites/contoso.sharepoint.com:/sites/brokers"), ("GET", GRAPH + "/sites/site-1/drives"),
        ("PUT", GRAPH + "/drives/drive-1/root:/%s:/content" % names[0]),
        ("PATCH", GRAPH + "/drives/drive-1/items/item-1/listItem/fields"),
        ("PUT", GRAPH + "/drives/drive-1/root:/%s:/content" % names[1]),
        ("PATCH", GRAPH + "/drives/drive-1/items/item-2/listItem/fields")]
    expected = {"EntryDate": "2026-12-14", "Origin": "CHN", "HTSCode": "7326.90.86", "TotalDuty": 8624.18,
                "ScheduleDate": "2026-12-09", "KeptVersionId": version_id, "KeptLink": CASE_A,
                "Document": "Excel workbook", "ChangedSinceKept": "Not changed", "ChangeNote": "", "DepositCompany": "",
                "DrawbackRule": "9903.05.31: no rule stated", "DepositRate": ""}
    workbook_columns, deck_columns = (r.json() for r in graph.sent("PATCH"))
    assert workbook_columns == expected
    assert deck_columns == {**expected, "Document": "PowerPoint brief"}
    workbook_bytes, deck_bytes = (r.body for r in graph.sent("PUT"))
    assert openpyxl.load_workbook(io.BytesIO(workbook_bytes)).sheetnames[0] == "Worksheet"
    assert "8,624.18" in "".join(shape.text_frame.text for shape in pptx.Presentation(io.BytesIO(deck_bytes)).slides[0].shapes
                                 if shape.has_text_frame)


LUMBER = ("origin=CAN&hts=4407.11.00.42&price=100000&terms=FOB&transport=land&antidumping_case=A-122-857"
          "&countervailing_case=C-122-858&antidumping_company=Absolute+Lumber+Products+Ltd."
          "&countervailing_company=Absolute+Lumber+Products+Ltd.")


def test_the_exporter_and_producer_chosen_is_written_so_that_versions_can_be_filtered_by_company(store):
    """Absolute Lumber Products is named in the appendix of companies not examined of both 2024 lumber reviews; the
    kept version's two files carry it once in the 11th column."""
    graph = FakeGraph()
    library(graph).publish(store, sharepoint.KeptVersion(LUMBER, DEC9), datetime.date(2026, 12, 14))
    written = [r.json() for r in graph.sent("PATCH")]
    assert [w["DepositCompany"] for w in written] == ["Absolute Lumber Products Ltd."] * 2
    assert len(written[0]) == len(sharepoint.COLUMNS) - len(ORIGIN_ONLY) == 13
    other = sharepoint.KeptVersion(LUMBER.replace("countervailing_company=Absolute+Lumber+Products+Ltd.",
                                                  "countervailing_company=Canfor+Corporation"), DEC9).assess(store)
    assert sharepoint.deposit_company(other) == "Absolute Lumber Products Ltd.; Canfor Corporation"


def test_the_version_id_ignores_the_order_and_blanks_of_the_link():
    shuffled = "quantity=8000&transport=&" + CASE_A.replace("&transport=", "")
    assert sharepoint.KeptVersion(shuffled, DEC9).id == sharepoint.KeptVersion(CASE_A, DEC9).id
    assert sharepoint.KeptVersion(CASE_A, datetime.date(2026, 12, 1)).id != sharepoint.KeptVersion(CASE_A, DEC9).id


def test_a_page_link_holding_a_kept_version_publishes_that_version():
    link = ("http://127.0.0.1:5000/shipment?origin=CHN&price=1000&rate=3%25&kept=" + quote(CASE_A, safe="")
            + "&kept_on=2026-12-01")
    assert sharepoint.kept_from_link(link, DEC9) == sharepoint.KeptVersion(CASE_A, datetime.date(2026, 12, 1))
    assert sharepoint.kept_from_link("origin=CHN&price=1000&rate=3%25", DEC9) == sharepoint.KeptVersion(
        "origin=CHN&price=1000&rate=3%25", DEC9)


def test_the_command_publishes_a_link_and_prints_where_the_files_went(store):
    out, graph = io.StringIO(), FakeGraph()
    code = sharepoint_library.main(["publish", CASE_A, "--entry-date", "2026-12-14"], environ=ENVIRONMENT,
                                   send=graph, store=store, out=out, credential=StubCredential())
    version_id = hashlib.sha256(CASE_A_CANONICAL.encode()).hexdigest()[:12]
    assert code == 0 and out.getvalue().splitlines() == [
        "Kept version %s, worked out on the schedule of 2026-12-09:" % version_id,
        "  CHN-%s-worksheet.xlsx  %s/CHN-%s-worksheet.xlsx" % (version_id, LIBRARY, version_id),
        "  CHN-%s-brief.pptx  %s/CHN-%s-brief.pptx" % (version_id, LIBRARY, version_id)]


def test_an_origin_check_resting_on_a_suppliers_figures_says_so_in_its_own_column(store):
    """The boiler part of docs/HOW_IT_WORKS.md: the shell machined in Mexico moves $3,000 out of VNM under USMCA Article
    4.11.3, so both files get 'Supplier costs used' Yes; the same shell from a supplier in China moves nothing (No),
    and so does a check with no supplier's figures at all. The fake transport records the PATCH of each file."""
    from urllib.parse import urlencode
    from tariffatlas.web.origin_pages import SHIFT_EXAMPLE, SUPPLIER_EXAMPLE, SUPPLIER_OUTSIDE_EXAMPLE
    for example, used in ((SUPPLIER_EXAMPLE, "Yes"), (SUPPLIER_OUTSIDE_EXAMPLE, "No"), (SHIFT_EXAMPLE, "No")):
        graph = FakeGraph()
        version = sharepoint.OriginVersion(urlencode(example), datetime.date(2026, 12, 19))
        published = library(graph).publish_origin(store, version, datetime.date(2026, 12, 20))
        assert [name for name, _ in published] == ["USMCA-origin-%s-workbook.xlsx" % version.id,
                                                   "USMCA-origin-%s-brief.pptx" % version.id]
        written = [r.json() for r in graph.sent("PATCH")]
        assert [w["SupplierCosts"] for w in written] == [used, used]
        assert [w["Document"] for w in written] == ["Origin workbook", "Origin brief"]
        assert written[0]["SupplierCosts"] in sharepoint.CHOICES["SupplierCosts"]


def test_an_origin_check_counting_materials_by_cumulation_lists_them_in_its_own_column(store):
    """The trousers and the cable of docs/HOW_IT_WORKS.md: with accumulation ticked, the Honduran denim (CAFTA-DR Article
    4.5.1), the Mexican denim (Appendix 4.1-B) and the Korean connectors (KORUS Article 6.5.1) are each a line of the
    'Cumulation' column on both files; unticked, nothing is counted and the column is blank."""
    from urllib.parse import urlencode
    from tariffatlas.web.origin_pages import (HONDURAN_DENIM_CUMULATED_EXAMPLE, HONDURAN_DENIM_EXAMPLE,
                                              KOREAN_CABLE_CUMULATED_EXAMPLE, MEXICAN_DENIM_EXAMPLE)
    for example, lines in (
            (HONDURAN_DENIM_CUMULATED_EXAMPLE,
             "cotton denim woven in Honduras (5209.42.00), $6.00: originating in Honduras, CAFTA-DR Article 4.5.1"),
            (MEXICAN_DENIM_EXAMPLE, "cotton denim woven in Mexico (5209.42.00), $6.00: originating in Mexico, CAFTA-DR "
                                    "Appendix 4.1-B, paragraph 1"),
            (KOREAN_CABLE_CUMULATED_EXAMPLE, "connectors made by another producer in Korea (8536.69.40), $25.00: "
                                             "originating in Korea, KORUS Article 6.5.1"),
            (HONDURAN_DENIM_EXAMPLE, "")):
        graph = FakeGraph()
        version = sharepoint.OriginVersion(urlencode(example), datetime.date(2026, 12, 20))
        published = library(graph).publish_origin(store, version, datetime.date(2026, 12, 20))
        assert [name for name, _ in published] == ["%s-origin-%s-%s" % (example["agreement"], version.id, document)
                                                   for document in ("workbook.xlsx", "brief.pptx")]
        written = [r.json() for r in graph.sent("PATCH")]
        assert [w["Cumulation"] for w in written] == [lines, lines]
        assert [w["SupplierCosts"] for w in written] == ["No", "No"]


def test_an_origin_check_testing_a_suppliers_own_materials_lists_them_in_its_own_column(store):
    """The boiler part of docs/HOW_IT_WORKS.md whose Mexican supplier lists its Chinese plate and fittings: they take the
    change of heading in the shell's place (USMCA Article 4.11.3), so both files get the 'Tariff shift from supplier
    inputs' lines; the same shell from China, and the shell with the supplier's figure only, leave it blank."""
    from urllib.parse import urlencode
    from tariffatlas.web.origin_pages import (SUPPLIER_EXAMPLE, SUPPLIER_INPUTS_EXAMPLE,
                                              SUPPLIER_INPUTS_OUTSIDE_EXAMPLE)
    lines = ("machined boiler shell (8402.90), $4500.00, supplier in Mexico: tested through steel plate from China "
             "(7208.51) $2400.00; boiler fittings from China (8402.90) $600.00\n"
             "Way 1 of 8402.90: not met taken whole, met through the supplier's materials (Article 4.11.3)\n"
             "Way 2 of 8402.90: not met taken whole, not met through the supplier's materials (Article 4.11.3)")
    for example, expected, used in ((SUPPLIER_INPUTS_EXAMPLE, lines, "Yes"), (SUPPLIER_INPUTS_OUTSIDE_EXAMPLE, "", "No"),
                                    (SUPPLIER_EXAMPLE, "", "Yes")):
        graph = FakeGraph()
        version = sharepoint.OriginVersion(urlencode(example), datetime.date(2026, 12, 21))
        library(graph).publish_origin(store, version, datetime.date(2026, 12, 21))
        written = [r.json() for r in graph.sent("PATCH")]
        assert [w["SupplierInputShift"] for w in written] == [expected, expected]
        assert [w["SupplierCosts"] for w in written] == [used, used]


# Reading the library back -----------------------------------------------------------------------------------------

HEADINGS = """htsno,valid_from,valid_to,rate_text,rate_kind,points,countries,status,status_basis,program_id,program_name,documents,description
9903.05.30,2026-01-05,2026-02-10,+20%,additive,20.0,CHN,in force,tariff action,p,P,2026-15274,China
9903.05.30,2026-02-10,,+20%,additive,20.0,CHN,ended,tariff action,q,Q,2026-03832,China
9903.05.40,2026-01-05,2026-03-01,+25%,additive,25.0,BRA,in force,tariff action,p,P,2026-15274,Brazil
9903.05.40,2026-03-01,,+25%,additive,25.0,BRA,in force,tariff action,p,P,2026-15274,Brazil
"""
JAN, MAR = datetime.date(2026, 1, 5), datetime.date(2026, 3, 1)


@pytest.fixture()
def made_store(store, tmp_path, monkeypatch):
    """The real store with a history written by hand: heading 9903.05.30 (China) ends on 2026-02-10, and nothing
    is recorded after 2026-03-01, the last refresh (on which Brazil's 9903.05.40 is recorded again, unchanged)."""
    (tmp_path / "headings.csv").write_text(HEADINGS)
    made = history.History.load(tmp_path)
    monkeypatch.setattr(store, "history", made)
    return store


def listed(item_id, version, kept_on, total, document, flag="Not changed", note=""):
    return {"id": item_id, "webUrl": "%s/%s-%s" % (LIBRARY, item_id, document),
            "fields": {"FileLeafRef": "%s.%s" % (item_id, document), "KeptVersionId": version, "Origin": "CHN",
                       "HTSCode": "7326.90.86", "TotalDuty": total, "ScheduleDate": kept_on + "T00:00:00Z",
                       "KeptLink": CASE_A, "ChangedSinceKept": flag, "ChangeNote": note}}


def test_a_version_kept_before_a_stored_heading_change_is_flagged_changed(made_store):
    """Three versions of case A: kept on 2026-01-05, before China's heading 9903.05.30 ended (changed); kept on
    2026-03-01 with the same total as today (not changed, and its columns already say so, so nothing is written);
    kept on 2026-03-01 at 7,650.14, the first-sale total of case D (changed by 8,624.18 - 7,650.14 = 974.04). A
    file put in by hand, without a version id, is left alone. The items come in two pages."""
    pages = [{"value": [listed("item-1", "jan", "2026-01-05", 8624.18, "xlsx"),
                        listed("item-2", "jan", "2026-01-05", 8624.18, "pptx"),
                        listed("item-3", "mar", "2026-03-01", 8624.18, "xlsx")],
              "@odata.nextLink": GRAPH + "/drives/drive-1/list/items?$skiptoken=2"},
             {"value": [listed("item-4", "low", "2026-03-01", 7650.14, "xlsx"),
                        {"id": "item-5", "webUrl": LIBRARY + "/notes.docx", "fields": {"FileLeafRef": "notes.docx"}}]}]
    graph = FakeGraph(pages)
    reviews = library(graph).review(made_store)
    found = {r.version_id: r for r in reviews}
    assert [r.version_id for r in reviews] == ["jan", "low", "mar"]
    assert found["jan"].changed and [(c.htsno, c.change) for c in found["jan"].changes] == [("9903.05.30", "new status")]
    assert found["jan"].today_total == 8624.18 and found["jan"].note == "Recorded since 2026-01-05: 9903.05.30 new status."
    assert found["low"].changed and found["low"].changes == []
    assert found["low"].note == "Total 7650.14 when kept, 8624.18 on today's stored data (+974.04)."
    assert not found["mar"].changed and found["mar"].note == ""
    lists = [r for r in graph.requests if "/list/items" in r.url]
    assert [r.url for r in lists] == [
        GRAPH + "/drives/drive-1/list/items?$expand=fields($select=EntryDate,Origin,HTSCode,TotalDuty,ScheduleDate,"
        "KeptVersionId,KeptLink,Document,ChangedSinceKept,ChangeNote,DepositCompany,DrawbackRule,DepositRate,"
        "SetOrigin,SetGoods,SupplierCosts,Cumulation,SupplierInputShift,FileLeafRef)&$top=200",
        GRAPH + "/drives/drive-1/list/items?$skiptoken=2"]
    assert [(r.url.split("/items/")[1].split("/")[0], r.json()) for r in graph.sent("PATCH")] == [
        ("item-1", {"ChangedSinceKept": "Changed", "ChangeNote": "Recorded since 2026-01-05: 9903.05.30 new status."}),
        ("item-2", {"ChangedSinceKept": "Changed", "ChangeNote": "Recorded since 2026-01-05: 9903.05.30 new status."}),
        ("item-4", {"ChangedSinceKept": "Changed",
                    "ChangeNote": "Total 7650.14 when kept, 8624.18 on today's stored data (+974.04)."})]


def test_kept_inputs_that_no_longer_read_are_flagged_with_the_reason(made_store):
    item = listed("item-1", "bad", "2026-03-01", 100.0, "xlsx")
    item["fields"]["KeptLink"] = "origin=CHN&rate=3%25"
    graph = FakeGraph([{"value": [item]}])
    review, = library(graph).review(made_store, write=False)
    assert review.changed and review.problem.startswith("The kept inputs cannot be assessed any more:")
    assert "price" in review.problem.lower() and graph.sent("PATCH") == []


def test_the_command_prints_the_changed_versions_and_their_files(made_store):
    graph = FakeGraph([{"value": [listed("item-1", "jan", "2026-01-05", 8624.18, "xlsx"),
                                  listed("item-3", "mar", "2026-03-01", 8624.18, "xlsx")]}])
    out = io.StringIO()
    assert sharepoint_library.main(["changed", "--no-write"], environ=ENVIRONMENT, send=graph, store=made_store,
                                   out=out, credential=StubCredential()) == 0
    assert out.getvalue().splitlines() == [
        "2 kept versions, 1 changed since kept.",
        "jan  CHN 7326.90.86  kept on 2026-01-05: Recorded since 2026-01-05: 9903.05.30 new status.",
        "    %s/item-1-xlsx" % LIBRARY]
    assert graph.sent("PATCH") == []


DRONES = "origin=GBR&hts=8806.22.00.00&price=23456&terms=FOB&transport=air&product_lists=9903.08.23"
DRONES_RULE = "9903.08.23: manufacturing only (2026-16979 (8)) if (8)(a), (8)(b), (8)(c); 9903.05.81: no rule stated"


def test_a_kept_drawback_claim_is_published_with_its_rule_column_and_the_brief_names_the_condition(store):
    """The drones of tests/test_customs_drawback.py kept with 60% used to make exports and condition (8)(c) ticked:
    both files carry the drawback rule and conditions in the 12th column; the workbook refunds 2,786.58 through its
    formulas, and the brief's drawback slide lists (8)(c) as met, its notes quoting the sentence."""
    from formula_evaluator import Evaluator
    query = DRONES + "&exported=60&drawback=manufacturing&drawback_met=" + quote("2026-16979 (8)(c)")
    graph = FakeGraph()
    library(graph).publish(store, sharepoint.KeptVersion(query, DEC9), datetime.date(2026, 12, 14))
    assert [r.json()["DrawbackRule"] for r in graph.sent("PATCH")] == [DRONES_RULE] * 2
    workbook_bytes, deck_bytes = (r.body for r in graph.sent("PUT"))
    assert Evaluator(openpyxl.load_workbook(io.BytesIO(workbook_bytes))).name("Refunded") == pytest.approx(2786.58)
    slide = [s for s in pptx.Presentation(io.BytesIO(deck_bytes)).slides
             if s.shapes.title.text == "Drawback on the share exported"][0]
    assert "At least 85 percent of the content" in slide.notes_slide.notes_text_frame.text


def test_a_version_kept_under_another_drawback_rule_is_flagged_changed(made_store):
    """A version of the drones kept when the rule of 2026-16979 was read without its conditions: its 'Drawback rule'
    column says so, today's data sets (8)(a)-(c), so the version is flagged even though its total is the same. A file
    published before the column existed (no value) is not flagged for it."""
    old = "9903.08.23: manufacturing only (2026-16979 (8)); 9903.05.81: no rule stated"
    kept = listed("item-1", "old", "2026-03-01", 4772.45, "xlsx")
    kept["fields"].update(KeptLink=DRONES, Origin="GBR", HTSCode="8806.22.00.00", DrawbackRule=old)
    before = listed("item-2", "pre", "2026-03-01", 4772.45, "xlsx")
    before["fields"].update(KeptLink=DRONES, Origin="GBR", HTSCode="8806.22.00.00")
    graph = FakeGraph([{"value": [kept, before]}])
    found = {r.version_id: r for r in library(graph).review(made_store)}
    assert found["old"].changed and found["old"].today_total == 4772.45 and found["old"].changes == []
    assert found["old"].note == "Drawback rule when kept: %s; now: %s." % (old, DRONES_RULE)
    assert not found["pre"].changed
    assert [r.json() for r in graph.sent("PATCH")] == [{"ChangedSinceKept": "Changed", "ChangeNote": found["old"].note}]


CEMENT = ("origin=JPN&hts=2523.29.00.00&price=100000&terms=FOB&transport=ocean&antidumping_case=A-588-815"
          "&antidumping_company=Onoda")
KEPT_ON_ALL_OTHERS = "Antidumping A-588-815: all-others rate 70.23% for Onoda"


def cement_item(item_id, version, document, deposit, total, flag="Not changed", note=""):
    fields = {"FileLeafRef": "%s.%s" % (item_id, document), "KeptVersionId": version, "Origin": "JPN",
              "HTSCode": "2523.29.00.00", "TotalDuty": total, "ScheduleDate": "2026-12-09T00:00:00Z",
              "KeptLink": CEMENT, "ChangedSinceKept": flag, "ChangeNote": note}
    if deposit is not None:
        fields["DepositRate"] = deposit
    return {"id": item_id, "webUrl": "%s/%s-%s" % (LIBRARY, item_id, document), "fields": fields}


def test_the_deposit_rate_column_says_which_rate_each_deposit_was_worked_out_on(store):
    """$100,000 of cement from Onoda (A-588-815): the 1995 review states its rate in words, 24.27%."""
    graph = FakeGraph()
    library(graph).publish(store, sharepoint.KeptVersion(CEMENT, DEC9), datetime.date(2026, 12, 14))
    assert [r.json()["DepositRate"] for r in graph.sent("PATCH")] == [
        "Antidumping A-588-815: company rate 24.27% for Onoda"] * 2
    typed = sharepoint.KeptVersion(CEMENT.replace("&antidumping_company=Onoda", "&antidumping=30"), DEC9)
    assert sharepoint.deposit_rates_used(typed.assess(store)) == ""     # a rate typed in is not a stored rate


def test_a_version_worked_out_on_the_all_others_rate_is_flagged_where_the_company_now_has_its_own(store):
    """Four kept versions of the same cement on 9 December 2026, as the library would hold them:

    'old' was published when Onoda's rate, stated only in the words of the 1995 review, was not read: its deposit
    was worked out on the all-others rate, 70.23%, so its total was 45,960.00 higher (70.23% - 24.27% = 45.96% of
    $100,000). Today Onoda has its own 24.27%: both of its files get the flag in 'Deposit rate', and 'Changed'.
    'new' was published with the company rate: nothing is written. 'seen' was flagged by an earlier review and says
    so already: nothing is written. 'pre' was published before the column existed: it gets no flag (nothing says
    which rate it used), though its total is flagged as before."""
    today = round(sharepoint.KeptVersion(CEMENT, DEC9).assess(store).owed, 2)
    kept = round(today + 45960.00, 2)
    flagged = ("Antidumping A-588-815: worked out on the all-others rate 70.23% for Onoda; the order now gives Onoda "
               "its own rate, 24.27%, in notice 95-20929 of 1995-08-23, printed under \u201cFinal Results of "
               "Review\u201d as \u201c(1) The cash deposit rate for Onoda will be 24.27\u201d")
    note = ("Total %.2f when kept, %.2f on today's stored data (-45960.00). A company rate now replaces the "
            "all-others rate of a deposit (see Deposit rate)." % (kept, today))
    graph = FakeGraph([{"value": [
        cement_item("item-1", "old", "xlsx", KEPT_ON_ALL_OTHERS, kept),
        cement_item("item-2", "old", "pptx", KEPT_ON_ALL_OTHERS, kept),
        cement_item("item-3", "new", "xlsx", "Antidumping A-588-815: company rate 24.27% for Onoda", today),
        cement_item("item-4", "seen", "xlsx", flagged, kept, "Changed", note),
        cement_item("item-5", "pre", "xlsx", None, kept)]}])
    found = {r.version_id: r for r in library(graph).review(store)}
    assert found["old"].deposit == found["seen"].deposit == flagged and found["old"].note == note
    assert found["new"].deposit is None and not found["new"].changed
    assert found["pre"].deposit is None and found["pre"].changed
    assert [(r.url.split("/items/")[1].split("/")[0], r.json()) for r in graph.sent("PATCH")] == [
        ("item-1", {"ChangedSinceKept": "Changed", "ChangeNote": note, "DepositRate": flagged}),
        ("item-2", {"ChangedSinceKept": "Changed", "ChangeNote": note, "DepositRate": flagged}),
        ("item-5", {"ChangedSinceKept": "Changed", "ChangeNote": "Total %.2f when kept, %.2f on today's stored data "
                                                                "(-45960.00)." % (kept, today)})]
    out = io.StringIO()
    graph = FakeGraph([{"value": [cement_item("item-1", "old", "xlsx", KEPT_ON_ALL_OTHERS, kept)]}])
    assert sharepoint_library.main(["changed", "--no-write"], environ=ENVIRONMENT, send=graph, store=store, out=out,
                                   credential=StubCredential()) == 0
    assert out.getvalue().splitlines()[2] == "    Deposit rate: " + flagged
    assert graph.sent("PATCH") == []
    lines = sharepoint.deposit_flag(KEPT_ON_ALL_OTHERS + "\nCountervailing C-588-999: all-others rate 5% for Onoda",
                                    sharepoint.KeptVersion(CEMENT, DEC9).assess(store)).splitlines()
    assert lines == [flagged, "Countervailing C-588-999: all-others rate 5% for Onoda"]   # other lines stay as kept


# The library's template and column formatting ---------------------------------------------------------------------

PNP = "{http://schemas.dev.office.com/PnP/2022/09/ProvisioningSchema}"
ORIGIN_ONLY = {"SetOrigin", "SetGoods", "SupplierCosts", "Cumulation", "SupplierInputShift"}
TEMPLATE = ROOT / "sharepoint" / "provisioning.xml"
FORMAT = ROOT / "sharepoint" / "changed-since-kept.column-format.json"


def test_the_provisioning_template_has_exactly_the_columns_the_code_writes(store):
    """Eighteen columns, the last five written only for an origin check (the set's two, whether a supplier's figures
    were used under USMCA Article 4.11.3, the materials counted by cumulation, and the materials whose supplier's own
    materials took the tariff shift): the exporter and producer chosen (a Text column of at most 255 characters, so that a view
    can filter on it), the drawback rule and conditions and the deposit rates used (Note columns), each in both
    views."""
    template = ET.parse(TEMPLATE).getroot()
    fields = template.find(".//%sSiteFields" % PNP).findall("Field")
    assert [(f.get("Name"), f.get("DisplayName"), f.get("Type")) for f in fields] == list(sharepoint.COLUMNS)
    assert all(f.get("StaticName") == f.get("Name") for f in fields)
    choices = {f.get("Name"): tuple(c.text for c in f.iter("CHOICE")) for f in fields if f.get("Type") == "Choice"}
    assert choices == sharepoint.CHOICES
    refs = template.find(".//%sListInstance" % PNP).find("%sFieldRefs" % PNP)
    assert [(r.get("ID"), r.get("Name")) for r in refs] == [(f.get("ID").strip("{}"), f.get("Name")) for f in fields]
    names = {f.get("Name") for f in fields}
    result = sharepoint.KeptVersion(CASE_A, DEC9).assess(store)
    written = sharepoint.column_values(sharepoint.KeptVersion(CASE_A, DEC9), result, DEC9, "Excel workbook")
    assert set(written) == names - ORIGIN_ONLY
    assert {"ChangedSinceKept", "ChangeNote"} <= names        # what review writes back
    for view in template.iter("View"):
        assert {r.get("Name") for r in view.find("ViewFields")} - {"DocIcon", "LinkFilename"} <= names
        assert {"DepositCompany", "DrawbackRule", "DepositRate"} <= {r.get("Name") for r in view.find("ViewFields")}
    company = [f for f in fields if f.get("Name") == "DepositCompany"][0]
    assert (len(fields), company.get("MaxLength")) == (18, str(sharepoint.TEXT_LIMIT))
    rule = [f for f in fields if f.get("Name") == "DrawbackRule"][0]
    assert rule.get("UnlimitedLengthInDocumentLibrary") == "TRUE" and "DrawbackRule" in written


def test_the_column_formatting_colours_the_two_flags_and_is_the_one_in_the_template():
    rules = json.loads(FORMAT.read_text())
    assert rules["$schema"].endswith("/sp/v2/column-formatting.schema.json")
    assert "@currentField == '%s', 'sp-field-severity--severeWarning'" % sharepoint.CHANGED in rules["attributes"]["class"]
    assert "@currentField == '%s', 'sp-field-severity--good'" % sharepoint.NOT_CHANGED in rules["attributes"]["class"]
    assert rules["attributes"]["title"] == "[$ChangeNote]"
    flag = [f for f in ET.parse(TEMPLATE).getroot().iter("Field") if f.get("Name") == "ChangedSinceKept"][0]
    assert json.loads(flag.get("CustomFormatter")) == rules


# Signing in with the certificate (the token request goes to the fake, never to Microsoft) ------------------------

def _unpad(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def test_the_client_assertion_is_signed_by_the_certificate_and_the_token_is_asked_for_once(tmp_path):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    from cryptography.x509.oid import NameOID
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "tariff-atlas-test")])
    certificate = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
                   .serial_number(1).not_valid_before(datetime.datetime(2026, 1, 1))
                   .not_valid_after(datetime.datetime(2027, 1, 1)).sign(key, hashes.SHA256()))
    pem = tmp_path / "app.pem"
    pem.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()) + certificate.public_bytes(serialization.Encoding.PEM))
    sent = []

    def token_endpoint(method, url, headers, body):
        sent.append((method, url, headers, body))
        return 200, {}, json.dumps({"access_token": "abc", "expires_in": 3599}).encode()

    credential = sharepoint.CertificateCredential(
        sharepoint.Settings("tenant-1", "client-1", str(pem), LIBRARY), clock=lambda: 1_800_000_000)
    assert credential.token(token_endpoint) == "abc" and credential.token(token_endpoint) == "abc"
    (method, url, headers, body), = sent
    assert (method, url) == ("POST", "https://login.microsoftonline.com/tenant-1/oauth2/v2.0/token")
    form = {k: v[0] for k, v in parse_qs(body.decode()).items()}
    assert form["grant_type"] == "client_credentials" and form["scope"] == "https://graph.microsoft.com/.default"
    assert form["client_assertion_type"] == "urn:ietf:params:oauth:client-assertion-type:jwt-bearer"
    head, claims, signature = form["client_assertion"].split(".")
    header = json.loads(_unpad(head))
    assert header["alg"] == "RS256" and _unpad(header["x5t"]) == certificate.fingerprint(hashes.SHA1())
    claims = json.loads(_unpad(claims))
    assert (claims["aud"], claims["iss"], claims["sub"]) == (url, "client-1", "client-1")
    assert (claims["nbf"], claims["exp"]) == (1_800_000_000, 1_800_000_600)
    key.public_key().verify(_unpad(signature), ("%s.%s" % (head, form["client_assertion"].split(".")[1])).encode(),
                            padding.PKCS1v15(), hashes.SHA256())


# The shipment page --------------------------------------------------------------------------------------------------

def test_the_shipment_page_shows_the_library_only_when_its_address_is_set(browser):
    app = create_app(environ={"SHAREPOINT_LIBRARY_URL": LIBRARY})
    app.testing = True
    html = app.test_client().get("/shipment").get_data(as_text=True)
    assert '<a href="%s" rel="noopener">SharePoint library</a>' % LIBRARY in html
    assert "SharePoint library" not in browser.text("/shipment")
