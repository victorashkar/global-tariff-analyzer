"""Kept shipment versions in a SharePoint document library, through Microsoft Graph.

A kept version is what the shipment page's "Keep this version" link holds: the form's inputs and the date of the
stored data it was worked out on. `Library.publish` uploads its Excel workbook and PowerPoint brief to the library
and fills the library's columns on both files; `Library.review` reads the library back, works every kept version
out again on today's stored data and marks the files whose duty would change, or whose drawback rule or
conditions (the 'Drawback rule' column) are no longer those in data/programs.json. The 'Deposit rate' column says
which rate each AD/CVD deposit was worked out on; where that was the all-others (or country-wide) rate and the
order now gives the chosen company a rate of its own that differs, the review writes the flag in that column. A UK
car under note 33(i)'s quota is kept with its quarter, the fill used before it (as 'Quota fill' sums it up) and that
fill's source (CBP's count typed, or the estimate from Census's months); where the fill worked out again today
differs (an estimate on Census months stored since), the review writes the flag in 'Quota fill' the same way.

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
from urllib.parse import quote, unquote, urlencode, urlsplit

from . import batch, deck, drawback, quota, versions, workbook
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
    ("QuotaQuarter", "Quota quarter", "Text"),
    ("QuotaFill", "Quota fill", "Note"),
    ("QuotaFillSource", "Quota fill source", "Text"),
)
TEXT_LIMIT = 255            # a SharePoint Text column holds at most 255 characters
CHOICES = {"Document": tuple(DOCUMENTS.values()), "ChangedSinceKept": (NOT_CHANGED, CHANGED)}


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


def column_values(version, result, entry_date, document):
    """{internal name: value} written on one file of a kept version when it is published."""
    code = result.entry.schedule.code if result.entry.schedule else ""
    split = result.quota
    return {"EntryDate": (result.entry.entry_date or entry_date).isoformat(), "Origin": result.entry.origin,
            "HTSCode": code,
            "TotalDuty": round(result.owed, 2), "ScheduleDate": version.kept_on.isoformat(),
            "KeptVersionId": version.id, "KeptLink": version.query, "Document": document,
            "ChangedSinceKept": NOT_CHANGED, "ChangeNote": "", "DepositCompany": deposit_company(result),
            "DrawbackRule": drawback.rule_summary(result, store_programs(result)),
            "DepositRate": deposit_rates_used(result), "QuotaQuarter": split.fill.label if split else "",
            "QuotaFill": quota_used(result), "QuotaFillSource": quota.SOURCES[split.fill.source] if split else ""}


def quota_used(result):
    """The fill of the UK's car quota a shipment was worked out on and its split, in one line ('2026 Q1: 24,800 used
    of the quarter's 25,000, 24,800 of the year's 100,000; 200 of 500 vehicles within, 300 beyond'); '' when the
    quota does not reach it."""
    return result.quota.summary() if result.quota is not None else ""


QUOTA_CHANGED = "; the fill changed since kept, which used "


def quota_flag(kept, result):
    """The 'Quota fill' column after a review: today's fill and split, followed by the one the version was kept on,
    where the two differ (an estimate worked out again on Census months stored since, or a quota that no longer
    reaches the shipment). None when they agree, or the column was never written or left blank (no quota when
    kept). A column the review already flagged is read back as the fill it was kept on, so the flag is written
    once."""
    if not kept:
        return None
    original = kept.split(QUOTA_CHANGED, 1)[1] if QUOTA_CHANGED in kept else kept
    today = quota_used(result)
    if today == original:
        return None
    return "%s%s%s" % (today or "no quota applied today", QUOTA_CHANGED, original)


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
    all-others rate 6.04% for Absolute Lumber Products Ltd.'. A rate typed in, or a rate per kilogram, is left out:
    no stored rate was used. '' when there is none."""
    lines = []
    for kind in ("antidumping", "countervailing"):
        pick = getattr(result.entry, kind + "_pick", None)
        if pick is None or not pick.usable or getattr(result.entry, kind + "_typed"):
            continue
        lines.append("%s %s: %s %g%% for %s" % (kind.capitalize(), pick.case_number, _basis(pick), pick.rate,
                                                pick.company))
    return "\n".join(lines)


# A line of the 'Deposit rate' column, as published or as flagged by the review.
KEPT_DEPOSIT = re.compile(r"(Antidumping|Countervailing) ([AC]-\d{3}-\d{3}): (?:worked out on the )?(.+? rate) "
                          r"(\d+(?:\.\d+)?)% for (.+?)(?:; the order now gives .*)?$")


def deposit_flag(kept, result):
    """The 'Deposit rate' column after a review: each kept line whose deposit was worked out on the all-others or
    country-wide rate, where today's stored notices give the same company a rate of its own that differs, says so
    and quotes the notice; the other lines stay as kept. None when no line is flagged, or the column was never
    written (a file published before it existed)."""
    if not kept:
        return None
    out, flagged = [], False
    for line in kept.splitlines():
        found = KEPT_DEPOSIT.match(line)
        pick = getattr(result.entry, found.group(1).lower() + "_pick", None) if found else None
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
        out.append(line)
    return "\n".join(out) if flagged else None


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
                                                    # no deposit was worked out on an all-others rate now replaced
    quota: str = None                               # the 'Quota fill' column with the review's flag; None when the
                                                    # fill is the one kept

    @property
    def drawback_changed(self):
        return (self.kept_drawback is not None and self.today_drawback is not None
                and self.kept_drawback != self.today_drawback)

    @property
    def changed(self):
        moved = self.today_total is not None and abs(self.today_total - self.kept_total) >= 0.005
        return bool(self.problem or self.changes or moved or self.drawback_changed or self.deposit or self.quota)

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
        if self.deposit:
            parts.append("A company rate now replaces the all-others rate of a deposit (see Deposit rate).")
        if self.quota:
            parts.append("The UK car quota's fill differs from the one kept (see Quota fill).")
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
        rate' and 'Quota fill' columns where the review flags them and the file does not already say so."""
        found = {}
        for item in self.items():
            values = item.get("fields", {})
            version_id = values.get("KeptVersionId")
            if not version_id:
                continue                # a file put in the library by hand, not by publish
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
                    review.quota = quota_flag(values.get("QuotaFill"), result)
            found[version_id].items.append({"id": item["id"], "name": values.get("FileLeafRef", ""),
                                            "url": item.get("webUrl", ""), "flag": values.get("ChangedSinceKept"),
                                            "note": values.get("ChangeNote") or "",
                                            "deposit": values.get("DepositRate"),
                                            "quota": values.get("QuotaFill")})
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
                    if review.quota is not None and item["quota"] != review.quota:
                        values["QuotaFill"] = review.quota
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
