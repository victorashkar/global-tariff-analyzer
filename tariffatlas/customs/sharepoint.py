"""Kept shipment versions in a SharePoint document library, through Microsoft Graph.

A kept version is what the shipment page's "Keep this version" link holds: the form's inputs and the date of the
stored data it was worked out on. `Library.publish` uploads its Excel workbook and PowerPoint brief to the library
and fills the library's columns on both files; `Library.review` reads the library back, works every kept version
out again on today's stored data and marks the files whose duty would change, or whose drawback rule or
conditions (the 'Drawback rule' column) are no longer those in data/programs.json. The 'Deposit rate' column says
which rate each AD/CVD deposit was worked out on; where that was the all-others (or country-wide) rate and the
order now gives the chosen company a rate of its own that differs, or where no stored notice gave the order a rate
and one does now, the review writes the flag in that column.

An origin check (the origin page's inputs, `OriginVersion`) can be kept in the same library: `Library.publish_origin`
uploads its origin workbook and brief with the Document column 'Origin workbook' or 'Origin brief', and for goods put up
in a set (KORUS Article 4.2.8, CAFTA-DR Article 3.25.9) the 'Set origin' column says whether every good's origin was
traced through its own rule, some were typed or all were typed, and 'Set goods' gives each good's origin and how it
was found, so a team can filter the sets whose origin rests on a typed origin. The 'Supplier costs used' column is Yes
when the check took a supplier's own figures to count production in the region toward value content (USMCA Article
4.11.3, customs/supplier_costs.py), so a team can filter the checks that rest on a supplier's statement; No otherwise.
The 'Cumulation' column (a Note) lists each material the check counted as originating by accumulation or cumulation,
with the Party and the article (USMCA Article 4.11.2, KORUS Article 6.5.1, CAFTA-DR Article 4.5.1 or Appendix 4.1-B).
The 'Tariff shift from supplier inputs' column (a Note) lists each material bought from a supplier in the region whose
own non-originating materials, listed with their codes, took the change of classification and de minimis in its place
(USMCA Article 4.11.3, tariff_shift.through_suppliers), and each way of the rule taken whole and through them; blank
when none did.
The review leaves origin files alone.

Nothing here runs unless the four settings below are all set in the environment: the app signs in as an Entra ID
app registration with a certificate (client credentials), never as a person, and no secret is ever written to a
file by this code. With no settings the versions stay in the page's link, as before. This module has been run only
against a fake transport in the tests, never against a real tenant.
"""
import base64
import datetime
import hashlib
import json
import re
import time
import uuid
from dataclasses import dataclass, field
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlsplit

from . import batch, deck, drawback, tariff_shift, versions, workbook
from .reading import ReadingError

GRAPH = "https://graph.microsoft.com/v1.0"
LOGIN = "https://login.microsoftonline.com/%s/oauth2/v2.0/token"
SCOPE = "https://graph.microsoft.com/.default"
ENVIRONMENT = {"tenant": "SHAREPOINT_TENANT_ID", "client_id": "SHAREPOINT_CLIENT_ID",
               "certificate": "SHAREPOINT_CERTIFICATE_PATH"}
LIBRARY_URL = "SHAREPOINT_LIBRARY_URL"

# Graph takes a file in one PUT up to 4 MB; a larger one needs an upload session, sent in pieces whose size is a
# multiple of 320 KiB (Graph's rule for upload sessions). Ten of them, 3,276,800 bytes, keep each request small.
SIMPLE_UPLOAD_LIMIT = 4 * 1024 * 1024
CHUNK = 10 * 320 * 1024

CHANGED, NOT_CHANGED = "Changed", "Not changed"
DOCUMENTS = {"xlsx": "Excel workbook", "pptx": "PowerPoint brief"}
ORIGIN_DOCUMENTS = {"xlsx": "Origin workbook", "pptx": "Origin brief"}
SUPPLIER_COSTS = ("Yes", "No")
SET_BASES = {"every good traced": "Every good traced", "some goods typed": "Some goods typed",
             "every good typed": "Every good typed"}
# (internal name, title, SharePoint field type): the library's columns, the same as sharepoint/provisioning.xml.
COLUMNS = (
    ("EntryDate", "Entry date", "DateTime"),
    ("Origin", "Origin", "Text"),
    ("HTSCode", "HTS code", "Text"),
    ("TotalDuty", "Total duty and fees (USD)", "Currency"),
    ("ScheduleDate", "Schedule date", "DateTime"),
    ("KeptVersionId", "Kept version id", "Text"),
    ("KeptLink", "Kept inputs", "Note"),
    ("Document", "Document", "Choice"),
    ("ChangedSinceKept", "Changed since kept", "Choice"),
    ("ChangeNote", "What changed", "Note"),
    ("DepositCompany", "Exporter and producer", "Text"),
    ("DrawbackRule", "Drawback rule", "Note"),
    ("DepositRate", "Deposit rate", "Note"),
    ("SetOrigin", "Set origin", "Choice"),
    ("SetGoods", "Set goods", "Note"),
    ("SupplierCosts", "Supplier costs used", "Choice"),
    ("Cumulation", "Cumulation", "Note"),
    ("SupplierInputShift", "Tariff shift from supplier inputs", "Note"),
)
TEXT_LIMIT = 255            # a SharePoint Text column holds at most 255 characters
CHOICES = {"Document": tuple(DOCUMENTS.values()) + tuple(ORIGIN_DOCUMENTS.values()),
           "ChangedSinceKept": (NOT_CHANGED, CHANGED), "SetOrigin": tuple(SET_BASES.values()),
           "SupplierCosts": SUPPLIER_COSTS}


class SettingsError(ValueError):
    """Some settings are set and others missing; the message names the missing ones."""


class GraphError(RuntimeError):
    """Graph or the sign-in answered with an error status."""

    def __init__(self, method, url, status, body):
        super().__init__("%s %s answered %s: %s" % (method, url, status, body[:300]))
        self.status = status


@dataclass(frozen=True)
class Settings:
    tenant: str
    client_id: str
    certificate: str        # path of a PEM file holding the certificate and its private key
    library_url: str

    @classmethod
    def from_environment(cls, environ):
        """Settings, or None when none of the three credentials is set (the versions then stay in the link).
        Raises SettingsError when only some are set, or when the library's address is missing or not https."""
        values = {key: (environ.get(name) or "").strip() for key, name in ENVIRONMENT.items()}
        if not any(values.values()):
            return None
        missing = [ENVIRONMENT[key] for key, value in values.items() if not value]
        library = (environ.get(LIBRARY_URL) or "").strip()
        if not library:
            missing.append(LIBRARY_URL)
        if missing:
            raise SettingsError("SharePoint is set up only in part; also set %s." % ", ".join(missing))
        if not library.startswith("https://"):
            raise SettingsError("%s must be the library's https address." % LIBRARY_URL)
        return cls(values["tenant"], values["client_id"], values["certificate"], library)


def library_link(environ):
    """The library's address for the shipment page, or None when it is not set."""
    link = (environ.get(LIBRARY_URL) or "").strip()
    return link if link.startswith("https://") else None


def library_place(url):
    """(host, site path, library address) of a library URL, which may end in /Forms/AllItems.aspx. The site is
    /sites/<name> or /teams/<name>, or the root site when the path starts with neither."""
    parts = urlsplit(url)
    segments = [unquote(s) for s in parts.path.split("/") if s]
    if "Forms" in segments:
        segments = segments[:segments.index("Forms")]
    site = segments[:2] if segments[:1] in (["sites"], ["teams"]) else []
    if len(segments) <= len(site):
        raise SettingsError("%s names a site but no library in it: %s" % (LIBRARY_URL, url))
    library = "https://%s/%s" % (parts.netloc, "/".join(segments))
    return parts.netloc, "/".join(site), library


def _same_address(a, b):
    return unquote(a).rstrip("/").lower() == unquote(b).rstrip("/").lower()


def _b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


class CertificateCredential:
    """An app-only access token for Graph from a certificate, by the OAuth client-credentials grant with a signed
    client assertion (RFC 7523): the certificate's private key signs a short JWT that names the app and the
    tenant's token address, and the token endpoint answers with a bearer token for an hour."""

    def __init__(self, settings, clock=time.time):
        self.settings, self.clock = settings, clock
        self._token, self._expires = None, 0.0

    def _keys(self):
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        pem = open(self.settings.certificate, "rb").read()
        key = serialization.load_pem_private_key(pem, password=None)
        certificate = x509.load_pem_x509_certificate(pem)
        return key, certificate.fingerprint(hashes.SHA1())

    def assertion(self):
        """The signed JWT, RS256 with the certificate's SHA-1 thumbprint as x5t, valid for ten minutes."""
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding
        key, thumbprint = self._keys()
        now = int(self.clock())
        header = {"alg": "RS256", "typ": "JWT", "x5t": _b64(thumbprint)}
        claims = {"aud": LOGIN % self.settings.tenant, "iss": self.settings.client_id,
                  "sub": self.settings.client_id, "jti": str(uuid.uuid4()), "nbf": now, "exp": now + 600}
        signing = "%s.%s" % (_b64(json.dumps(header).encode()), _b64(json.dumps(claims).encode()))
        signature = key.sign(signing.encode("ascii"), padding.PKCS1v15(), hashes.SHA256())
        return "%s.%s" % (signing, _b64(signature))

    def token(self, send):
        """A bearer token, asked for again five minutes before the last one runs out."""
        if self._token and self.clock() < self._expires - 300:
            return self._token
        url = LOGIN % self.settings.tenant
        body = urlencode({"client_id": self.settings.client_id, "scope": SCOPE, "grant_type": "client_credentials",
                          "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
                          "client_assertion": self.assertion()}).encode("ascii")
        status, _, answer = send("POST", url, {"Content-Type": "application/x-www-form-urlencoded"}, body)
        if status != 200:
            raise GraphError("POST", url, status, answer.decode("utf-8", "replace"))
        found = json.loads(answer)
        self._token, self._expires = found["access_token"], self.clock() + float(found.get("expires_in", 3599))
        return self._token


def urllib_send(method, url, headers, body):
    """The real transport: (status, headers, body bytes). Used only when the settings are all set."""
    import urllib.error
    import urllib.request
    request = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=60) as answer:
            return answer.status, dict(answer.headers), answer.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


@dataclass(frozen=True)
class KeptVersion:
    """The inputs of a kept version (its link's query) and the date of the stored data it was worked out on."""
    query: str
    kept_on: datetime.date

    @property
    def id(self):
        return versions.kept_id(self.query, self.kept_on)

    def assess(self, store):
        """The Assessment of the kept inputs on today's stored data; ReadingError when they no longer read."""
        return batch.assess_text(store, versions.kept_fields(self.query))

    def claim(self):
        """The drawback.Claim the kept link holds (share exported, kind, conditions ticked), or None."""
        from urllib.parse import parse_qsl
        from werkzeug.datastructures import MultiDict
        try:
            return drawback.read_claim(MultiDict(parse_qsl(self.query)))
        except drawback.DrawbackError:
            return None


@dataclass(frozen=True)
class OriginVersion:
    """The inputs of an origin check (the origin page's link query) and the date of the stored data it was worked
    out on."""
    query: str
    kept_on: datetime.date

    @property
    def fields(self):
        return dict(parse_qsl(self.query or "", keep_blank_values=True))

    @property
    def id(self):
        pairs = sorted((k, v.strip()) for k, v in parse_qsl(self.query or "", keep_blank_values=True) if v.strip())
        return hashlib.sha256(("origin|%s|%s" % (urlencode(pairs), self.kept_on)).encode("utf-8")).hexdigest()[:12]

    def assess(self, store):
        """web.origin_pages.assess of the kept inputs; ValueError carrying the page's message when they do not read."""
        from ..web import origin_pages
        result = origin_pages.assess(self.fields, store)
        if result["problem"]:
            raise ValueError(result["problem"])
        return result


def set_columns(kit):
    """{'SetOrigin': ..., 'SetGoods': ...} of a set's result: whether each good's origin was traced through its own
    rule, and one line per good with its origin and how it was found, then the set's verdict. Blank for no set."""
    if kit is None:
        return {"SetOrigin": None, "SetGoods": ""}
    lines = ["%s, $%.2f: %s, %s (%s)" % (g.label, g.value, g.origin_words, g.basis, g.why) for g in kit.goods]
    lines.append("%s: %s" % (kit.article, kit.lines[-1]))
    return {"SetOrigin": SET_BASES[kit.basis], "SetGoods": "\n".join(lines)}


def origin_column_values(version, result, entry_date, document):
    """{internal name: value} written on one file of a kept origin check when it is published."""
    shift = result["shift"]
    code = shift.good if shift is not None else "".join(c for c in version.fields.get("hts", "") if c.isdigit())
    values = {"EntryDate": entry_date.isoformat(), "HTSCode": code, "ScheduleDate": version.kept_on.isoformat(),
              "KeptVersionId": version.id, "KeptLink": version.query, "Document": document,
              "ChangedSinceKept": NOT_CHANGED, "ChangeNote": ""}
    values.update(set_columns(result.get("set")))
    values["SupplierCosts"] = supplier_costs_used(result)
    values["Cumulation"] = cumulation_lines(result)
    values["SupplierInputShift"] = supplier_input_lines(result)
    return values


def supplier_input_lines(result):
    """One line per material bought from a supplier in the region whose own non-originating materials took the change
    of classification in its place (USMCA Article 4.11.3, tariff_shift.through_suppliers), then each way of the rule
    taken whole and through them; '' when no material was tested that way."""
    shift = result.get("shift")
    if shift is None or result.get("shift_before_4_11_3") is None:
        return ""
    lines = ["%s, $%.2f, supplier in %s: tested through %s" % (
        m.label, m.value, tariff_shift.PARTIES[m.supplier], "; ".join("%s $%.2f" % (i.label, i.value) for i in m.inputs))
        for m in shift.swapped]
    lines += ["Way %d of %s: %s taken whole, %s through the supplier's materials (Article 4.11.3)" % (
        way, rule, STATUS_WORDS[before], STATUS_WORDS[after]) for rule, way, before, after in result["ways_before_after"]]
    return "\n".join(lines)


STATUS_WORDS = {"meets": "met", "fails": "not met", "unchecked": "met, if the condition holds", "unread": "read by hand"}


def cumulation_lines(result):
    """One line per material the check counted as originating by accumulation or cumulation: its label and value, the
    Party it originates in and the article that counts it; '' when none was."""
    return "\n".join("%s, $%.2f: originating in %s, %s %s" % (c["material"].label, c["material"].value, c["country"],
                                                              result["code"], c["cumulation"].article)
                     for c in result.get("cumulated") or ())


def supplier_costs_used(result):
    """'Yes' when a supplier's figures moved production in the region out of VNM (USMCA Article 4.11.3), else 'No'."""
    return "Yes" if any(w.moved for w in result.get("supplier_work") or ()) else "No"


def origin_file_names(version, result):
    stem = "%s-origin-%s" % (result["code"], version.id)
    return {"xlsx": stem + "-workbook.xlsx", "pptx": stem + "-brief.pptx"}


def column_values(version, result, entry_date, document):
    """{internal name: value} written on one file of a kept version when it is published."""
    code = result.entry.schedule.code if result.entry.schedule else ""
    return {"EntryDate": entry_date.isoformat(), "Origin": result.entry.origin, "HTSCode": code,
            "TotalDuty": round(result.owed, 2), "ScheduleDate": version.kept_on.isoformat(),
            "KeptVersionId": version.id, "KeptLink": version.query, "Document": document,
            "ChangedSinceKept": NOT_CHANGED, "ChangeNote": "", "DepositCompany": deposit_company(result),
            "DrawbackRule": drawback.rule_summary(result, store_programs(result)),
            "DepositRate": deposit_rates_used(result)}


def store_programs(result):
    """The programs the assessment's headings carry, each with its drawback rule as data/programs.json states it."""
    return [s.layer.heading["program"] for s in result.steps if s.part == "chapter 99"]


def deposit_company(result):
    """The exporter and producer chosen for the deposits of a kept version, as the worksheet names them ('Exporter'
    or 'Exporter | Producer'), each once, antidumping first: a Text column, so that a team can filter the kept
    versions by company. '' when none was chosen (no order, or a rate typed with no company)."""
    chosen = []
    for kind in ("antidumping", "countervailing"):
        pick = getattr(result.entry, kind + "_pick", None)
        if pick is not None and pick.company and pick.company not in chosen:
            chosen.append(pick.company)
    text = "; ".join(chosen)
    return text if len(text) <= TEXT_LIMIT else text[:TEXT_LIMIT - 3] + "..."


def _basis(pick):
    """'company rate', 'all-others rate' or 'China-wide entity rate': what a deposit was worked out on."""
    if not pick.fallback:
        return "company rate"
    return "%s rate" % pick.found_as if "wide" in pick.found_as else "all-others rate"


def deposit_rates_used(result):
    """One line per kind of order whose deposit came from a company chosen on the page: 'Antidumping A-122-857:
    all-others rate 6.04% for Absolute Lumber Products Ltd.', or, when no stored notice of the order gives a rate,
    'Countervailing C-560-831: no stored rate for All others' (no deposit was counted). A rate typed in, or a rate
    per kilogram, is left out: no stored rate in percent was used. '' when there is none."""
    lines = []
    for kind in ("antidumping", "countervailing"):
        pick = getattr(result.entry, kind + "_pick", None)
        if pick is None or getattr(result.entry, kind + "_typed"):
            continue
        if pick.rate is None:
            lines.append("%s %s: no stored rate for %s" % (kind.capitalize(), pick.case_number, pick.company))
        elif pick.usable:
            lines.append("%s %s: %s %g%% for %s" % (kind.capitalize(), pick.case_number, _basis(pick), pick.rate,
                                                    pick.company))
    return "\n".join(lines)


# A line of the 'Deposit rate' column, as published or as flagged by the review.
KEPT_DEPOSIT = re.compile(r"(Antidumping|Countervailing) ([AC]-\d{3}-\d{3}): (?:worked out on the )?(.+? rate) "
                          r"(\d+(?:\.\d+)?)% for (.+?)(?:; the order now gives .*)?$")


# A line written when the order had no stored rate, as published or as flagged by the review.
KEPT_NO_RATE = re.compile(r"(Antidumping|Countervailing) ([AC]-\d{3}-\d{3}): (?:worked out with )?no stored rate "
                          r"for (.+?)(?:; the order now gives .*)?$")


def _now_gives(pick):
    """'the order now gives All others a rate, 38.95% (the all-others rate), in notice 2017-28480 of 2018-01-04,
    printed under "..." as "..."': today's rate of a pick and where it is printed."""
    line = "the order now gives %s %s, %g%%%s, in notice %s of %s" % (
        pick.company if pick.fallback else pick.found_as, "a rate" if pick.fallback else "its own rate", pick.rate,
        " (the %s)" % _basis(pick) if pick.fallback else "", pick.document_number, pick.document_date)
    if pick.quote:
        line += ", printed %s\u201c%s\u201d" % ("under \u201c%s\u201d as " % pick.paragraph if pick.paragraph else "",
                                                pick.quote)
    return line


def deposit_flag(kept, result):
    """The 'Deposit rate' column after a review, or None when no line is flagged or the column was never written (a
    file published before it existed). Flagged, with today's notice quoted:

    - a line whose deposit was worked out on the all-others or country-wide rate, where today's stored notices give
      the same company a rate of its own that differs;
    - a line that says no stored rate was found for the order ('no stored rate for All others'), where today's
      stored notices give one;
    - an order the kept inputs chose a company under, with no rate typed, that has no line at all: the column
      writes a line for every stored rate in percent it used, so the deposit was worked out with none (a file
      published before the 'no stored rate' line was written). The flag is added as a line of its own.

    The other lines stay as kept."""
    if kept is None:
        return None
    out, flagged, named = [], False, set()
    for line in kept.splitlines():
        found = KEPT_DEPOSIT.match(line)
        none = KEPT_NO_RATE.match(line) if not found else None
        if found or none:
            named.add((found or none).group(2))
        pick = getattr(result.entry, (found or none).group(1).lower() + "_pick", None) if found or none else None
        typed = getattr(result.entry, (found or none).group(1).lower() + "_typed", False) if found or none else True
        if (found and found.group(3) != "company rate" and pick is not None and not pick.fallback
                and pick.case_number == found.group(2) and pick.unit == "percent"
                and abs(pick.rate - float(found.group(4))) >= 0.005):
            flagged = True
            line = ("%s %s: worked out on the %s %s%% for %s; the order now gives %s its own rate, %g%%, in notice "
                    "%s of %s" % (found.group(1), found.group(2), found.group(3), found.group(4), found.group(5),
                                  pick.found_as, pick.rate, pick.document_number, pick.document_date))
            if pick.quote:
                line += ", printed %s\u201c%s\u201d" % ("under \u201c%s\u201d as " % pick.paragraph
                                                        if pick.paragraph else "", pick.quote)
        elif none and pick is not None and pick.usable and not typed and pick.case_number == none.group(2):
            flagged = True
            line = "%s %s: worked out with no stored rate for %s; %s" % (none.group(1), none.group(2), none.group(3),
                                                                        _now_gives(pick))
        out.append(line)
    for kind in ("antidumping", "countervailing"):
        pick = getattr(result.entry, kind + "_pick", None)
        if (pick is not None and pick.usable and not getattr(result.entry, kind + "_typed")
                and pick.case_number not in named):
            flagged = True
            out.append("%s %s: worked out with no stored rate for %s (the column has no line for this order); %s"
                       % (kind.capitalize(), pick.case_number, pick.company, _now_gives(pick)))
    return "\n".join(line for line in out if line) if flagged else None


def file_names(version, result):
    stem = "%s-%s" % (result.entry.origin, version.id)
    return {"xlsx": stem + "-worksheet.xlsx", "pptx": stem + "-brief.pptx"}


@dataclass
class Review:
    """One kept version read back from the library and worked out again on today's stored data."""
    version_id: str
    origin: str
    hts: str
    kept_on: datetime.date
    kept_total: float
    today_total: float = None
    changes: list = field(default_factory=list)     # [history.Change] since kept_on that can move the duty
    problem: str = ""
    items: list = field(default_factory=list)       # [{"id", "name", "url", "flag", "note"}]
    kept_drawback: str = None                       # the 'Drawback rule' column; None on files published before it
    today_drawback: str = None
    deposit: str = None                             # the 'Deposit rate' column with the review's flag; None when
                                                    # no deposit was worked out on an all-others rate now replaced,
                                                    # or with no stored rate where one is stored now

    @property
    def drawback_changed(self):
        return (self.kept_drawback is not None and self.today_drawback is not None
                and self.kept_drawback != self.today_drawback)

    @property
    def changed(self):
        moved = self.today_total is not None and abs(self.today_total - self.kept_total) >= 0.005
        return bool(self.problem or self.changes or moved or self.drawback_changed or self.deposit)

    @property
    def note(self):
        """What changed, in one line for the library's 'What changed' column."""
        parts = []
        if self.problem:
            parts.append(self.problem)
        if self.today_total is not None and abs(self.today_total - self.kept_total) >= 0.005:
            parts.append("Total %.2f when kept, %.2f on today's stored data (%+.2f)." % (
                self.kept_total, self.today_total, self.today_total - self.kept_total))
        if self.changes:
            parts.append("Recorded since %s: %s." % (self.kept_on, "; ".join(
                "%s %s" % (c.htsno, c.change) for c in self.changes)))
        if self.drawback_changed:
            parts.append("Drawback rule when kept: %s; now: %s." % (self.kept_drawback or "none",
                                                                     self.today_drawback or "none"))
        if self.deposit and any(": worked out on the " in line for line in self.deposit.splitlines()):
            parts.append("A company rate now replaces the all-others rate of a deposit (see Deposit rate).")
        if self.deposit and any("worked out with no stored rate" in line for line in self.deposit.splitlines()):
            parts.append("A stored rate now exists for a deposit worked out with none (see Deposit rate).")
        return " ".join(parts)


class Library:
    """One SharePoint document library, reached through Graph with `send(method, url, headers, body)`."""

    def __init__(self, settings, send=urllib_send, credential=None):
        if not isinstance(settings, Settings):
            raise SettingsError("SharePoint is not set up: set %s and %s." % (
                ", ".join(ENVIRONMENT.values()), LIBRARY_URL))
        self.settings, self.send = settings, send
        self.credential = credential or CertificateCredential(settings)
        self._drive = None

    def call(self, method, url, payload=None, raw=None, headers=None, signed=True):
        """The JSON answer (or {}) of one request; GraphError on any status over 299."""
        url = url if url.startswith("https://") else GRAPH + url
        sent = dict(headers or {})
        body = raw
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            sent["Content-Type"] = "application/json"
        if signed:
            sent["Authorization"] = "Bearer " + self.credential.token(self.send)
        status, _, answer = self.send(method, url, sent, body)
        if status > 299:
            raise GraphError(method, url, status, answer.decode("utf-8", "replace"))
        return json.loads(answer) if answer else {}

    def drive(self):
        """The id of the library's drive: the site found by its path, then the drive whose address is the
        library's."""
        if self._drive is None:
            host, site_path, address = library_place(self.settings.library_url)
            site = self.call("GET", "/sites/%s:/%s" % (host, quote(site_path)) if site_path else "/sites/%s" % host)
            drives = self.call("GET", "/sites/%s/drives?$select=id,name,webUrl" % site["id"])["value"]
            found = [d["id"] for d in drives if _same_address(d.get("webUrl", ""), address)]
            if not found:
                raise SettingsError("No document library at %s on that site." % address)
            self._drive = found[0]
        return self._drive

    def upload(self, name, content):
        """The driveItem of `content` saved at the library's top as `name`, replacing a file of that name."""
        place = "/drives/%s/root:/%s:" % (self.drive(), quote(name))
        if len(content) <= SIMPLE_UPLOAD_LIMIT:
            return self.call("PUT", place + "/content?@microsoft.graph.conflictBehavior=replace", raw=content,
                             headers={"Content-Type": "application/octet-stream"})
        session = self.call("POST", place + "/createUploadSession",
                            {"item": {"@microsoft.graph.conflictBehavior": "replace", "name": name}})
        item = {}
        for start in range(0, len(content), CHUNK):
            piece = content[start:start + CHUNK]
            # The session's address carries its own authorisation; Graph asks that no bearer token be sent with it.
            item = self.call("PUT", session["uploadUrl"], raw=piece, signed=False, headers={
                "Content-Length": str(len(piece)),
                "Content-Range": "bytes %d-%d/%d" % (start, start + len(piece) - 1, len(content))})
        return item

    def set_columns(self, item_id, values):
        return self.call("PATCH", "/drives/%s/items/%s/listItem/fields" % (self.drive(), item_id), values)

    def publish(self, store, version, entry_date):
        """[(name, driveItem)] of the workbook and the brief of a kept version, each with the library's columns
        set. Raises ReadingError when the kept inputs cannot be assessed."""
        result = version.assess(store)
        code = result.entry.schedule.code if result.entry.schedule else ""
        orders = store.orders_for(code, result.entry.origin)
        claim = version.claim()
        files = {"xlsx": workbook.shipment_workbook(store, result, claim, orders),
                 "pptx": deck.shipment_deck(store, result, orders, claim=claim)}
        out = []
        for kind, name in file_names(version, result).items():
            item = self.upload(name, files[kind])
            self.set_columns(item["id"], column_values(version, result, entry_date, DOCUMENTS[kind]))
            out.append((name, item))
        return out

    def publish_origin(self, store, version, entry_date):
        """[(name, driveItem)] of the origin workbook and brief of a kept origin check, each with the library's columns
        set (for a set, whether its goods were traced). Raises ValueError when the inputs cannot be assessed."""
        from . import origin_deck, origin_workbook
        result = version.assess(store)
        if result["shift"] is None and result["set"] is None:
            raise ValueError("The origin workbook is for a good with its HTS code: enter the good's code.")
        files = {"xlsx": origin_workbook.origin_workbook(store, result), "pptx": origin_deck.origin_deck(store, result)}
        out = []
        for kind, name in origin_file_names(version, result).items():
            item = self.upload(name, files[kind])
            self.set_columns(item["id"], origin_column_values(version, result, entry_date, ORIGIN_DOCUMENTS[kind]))
            out.append((name, item))
        return out

    def items(self):
        """Every file of the library with its columns, page after page."""
        select = ",".join(name for name, _, _ in COLUMNS) + ",FileLeafRef"
        url = "/drives/%s/list/items?$expand=fields($select=%s)&$top=200" % (self.drive(), select)
        out = []
        while url:
            page = self.call("GET", url)
            out += page.get("value", [])
            url = page.get("@odata.nextLink")
        return out

    def review(self, store, write=True):
        """[Review] of every kept version in the library, by version id. With write, the 'Changed since kept' and
        'What changed' columns of each file are set where they differ from what is found now, and the 'Deposit
        rate' column where the review flags it and the file does not already say so."""
        found = {}
        for item in self.items():
            values = item.get("fields", {})
            version_id = values.get("KeptVersionId")
            if not version_id or values.get("Document") in ORIGIN_DOCUMENTS.values():
                continue                # a file put in the library by hand, or an origin check: no duty to review
            if version_id not in found:
                kept_on = datetime.date.fromisoformat(values["ScheduleDate"][:10])
                review = found[version_id] = Review(version_id, values.get("Origin", ""), values.get("HTSCode", ""),
                                                    kept_on, float(values.get("TotalDuty") or 0),
                                                    kept_drawback=values.get("DrawbackRule"))
                version = KeptVersion(values.get("KeptLink", ""), kept_on)
                try:
                    result = version.assess(store)
                except ReadingError as exc:
                    review.problem = "The kept inputs cannot be assessed any more: %s" % " ".join(exc.problems)
                else:
                    review.today_total = round(result.owed, 2)
                    review.changes = versions.schedule_changes(store.history, kept_on, result)
                    review.today_drawback = drawback.rule_summary(result, store.programs)
                    review.deposit = deposit_flag(values.get("DepositRate"), result)
            found[version_id].items.append({"id": item["id"], "name": values.get("FileLeafRef", ""),
                                            "url": item.get("webUrl", ""), "flag": values.get("ChangedSinceKept"),
                                            "note": values.get("ChangeNote") or "",
                                            "deposit": values.get("DepositRate")})
        reviews = sorted(found.values(), key=lambda r: (not r.changed, r.kept_on, r.version_id))
        if write:
            for review in reviews:
                flag = CHANGED if review.changed else NOT_CHANGED
                for item in review.items:
                    values = {}
                    if (item["flag"], item["note"]) != (flag, review.note):
                        values.update(ChangedSinceKept=flag, ChangeNote=review.note)
                    if review.deposit is not None and item["deposit"] != review.deposit:
                        values["DepositRate"] = review.deposit
                    if values:
                        self.call("PATCH", "/drives/%s/items/%s/listItem/fields" % (self.drive(), item["id"]), values)
        return reviews


def kept_from_link(link, latest):
    """KeptVersion of a shipment page link (or its query). A link that holds a kept version gives that one;
    otherwise the link's own inputs, on the date it says it was kept or else the latest stored data date."""
    from urllib.parse import parse_qsl
    query = urlsplit(link).query if "?" in link or link.startswith("http") else link
    pairs = parse_qsl(query, keep_blank_values=True)
    values = dict(pairs)
    kept_on = values.get("kept_on")
    day = datetime.date.fromisoformat(kept_on) if kept_on else latest
    if day is None:
        raise ValueError("No date for the data: give kept_on in the link, or refresh the stored history.")
    if values.get("kept"):
        return KeptVersion(values["kept"], day)
    return KeptVersion(urlencode([(k, v) for k, v in pairs if k not in ("kept", "kept_on")]), day)
