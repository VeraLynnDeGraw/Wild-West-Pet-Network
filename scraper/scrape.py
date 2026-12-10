#!/usr/bin/env python3
"""
Wild West Pet Network — Generalized Polite Web Scraper
=====================================================
A config-driven scraper for Vera's Wild West Pet Network directory.
Local only. Polite only. It never invents listings: every row in the
output is something a page actually returned, and anything a site
refused or that was already in the directory is reported, not hidden.

What it does
------------
Reads sites.json (a list of target sites), fetches each start page,
pulls listing cards out with the CSS selectors in the config, and writes
queue-ready JSON + CSV in the directory's exact columns:

    id, name, type, state, city, address, phone, website,
    source, sourceUrl, services, deal, acres, price

The output drops straight into the Scrape Importer or the Review Queue.

Polite rules (built in, not optional)
--------------------------------------
* A clear User-Agent identifying Wild West Pet Network, with contact email.
* robots.txt is checked for every site before its pages are fetched.
  If robots.txt disallows the page, the site is skipped and reported.
* A delay between requests (default 3 seconds, configurable).
* A per-site page limit (default 2 pages, configurable per site).
* Facebook, Instagram, and login-walled pages are REFUSED outright:
  those sites block automated scraping, and Facebook offers go in by
  hand through the Scrape Importer instead. The scraper says so and
  moves on — it does not try to sneak around the block.
* HTTP errors (403, 404, 429, timeouts) are reported per site and the
  run continues with the next site. A blocked site produces zero rows,
  never made-up rows.

Dependencies
------------
Python 3 only. Everything works with the standard library alone:
  * fetching uses `requests` when it is installed, otherwise urllib.
  * parsing uses `beautifulsoup4` when it is installed, otherwise a
    small built-in parser that understands the simple selectors used
    in sites.json (tag, .class, #id, tag.class, descendant "a b",
    and [attr] / [attr^="..."]).
If requests / beautifulsoup4 are missing, the scraper still runs and
tells you how to install them for faster, more capable parsing:
  Arch:  sudo pacman -S python-requests python-beautifulsoup4
  or:    pip install --user requests beautifulsoup4

Usage
-----
  python3 scrape.py                          # run sites.json, write to out/
  python3 scrape.py --config my-sites.json   # use a different config
  python3 scrape.py --out out                # output folder (default: out)
  python3 scrape.py --delay 5                # seconds between requests
  python3 scrape.py --check-only             # only check robots.txt and
                                             # reachability, fetch nothing
  python3 scrape.py --include-duplicates     # keep rows already in the
                                             # directory (default: skip them
                                             # and report them instead)

Adding a new site — see README.md and the examples in sites.json.
"""

import csv
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

VERSION = "1.0"
USER_AGENT = (
    "WildWestPetNetwork-Scraper/1.0 "
    "(Wild West Pet Network, nonprofit pet-resource directory; "
    "contact WyoWildWestServices@proton.me)"
)
CONTACT = "WyoWildWestServices@proton.me"
DEFAULT_DELAY = 3.0
DEFAULT_MAX_PAGES = 2

# Sites that block automated scraping. Refused before any request is made.
BLOCKED_HOSTS = (
    "facebook.com",
    "instagram.com",
    "fb.com",
    "messenger.com",
    "threads.net",
)
LOGIN_PATH_HINTS = ("login", "signin", "sign-in", "/account", "/auth")

COLUMNS = [
    "id", "name", "type", "state", "city", "address", "phone",
    "website", "source", "sourceUrl", "services", "deal", "acres", "price",
]

US_STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR",
    "california": "CA", "colorado": "CO", "connecticut": "CT",
    "delaware": "DE", "florida": "FL", "georgia": "GA", "hawaii": "HI",
    "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA",
    "kansas": "KS", "kentucky": "KY", "louisiana": "LA", "maine": "ME",
    "maryland": "MD", "massachusetts": "MA", "michigan": "MI",
    "minnesota": "MN", "mississippi": "MS", "missouri": "MO",
    "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM",
    "new york": "NY", "north carolina": "NC", "north dakota": "ND",
    "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
    "rhode island": "RI", "south carolina": "SC", "south dakota": "SD",
    "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT",
    "virginia": "VA", "washington": "WA", "west virginia": "WV",
    "wisconsin": "WI", "wyoming": "WY",
    "district of columbia": "DC", "nationwide": "ALL", "all states": "ALL",
}

PHONE_RE = re.compile(r"\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def log(msg):
    print(msg, flush=True)


# --------------------------------------------------------------------------
# Optional libraries (graceful fallback)
# --------------------------------------------------------------------------
try:
    import requests as _requests
except ImportError:  # pragma: no cover - environment without requests
    _requests = None

try:
    from bs4 import BeautifulSoup as _BeautifulSoup
except ImportError:  # pragma: no cover - environment without bs4
    _BeautifulSoup = None


def dependency_note():
    notes = []
    if _requests is None:
        notes.append("requests is not installed — using urllib instead. "
                     "To install: sudo pacman -S python-requests")
    if _BeautifulSoup is None:
        notes.append("beautifulsoup4 is not installed — using the built-in "
                     "simple parser instead. To install: "
                     "sudo pacman -S python-beautifulsoup4")
    return notes


# --------------------------------------------------------------------------
# Fetching (requests when available, urllib otherwise)
# --------------------------------------------------------------------------
class FetchError(Exception):
    def __init__(self, status=None, message=""):
        self.status = status
        super().__init__(message or f"HTTP {status}")


def fetch(url, timeout=20):
    """GET a URL politely. Returns (status, text). Raises FetchError."""
    headers = {"User-Agent": USER_AGENT, "Accept": "text/html,*/*"}
    if _requests is not None:
        try:
            resp = _requests.get(url, headers=headers, timeout=timeout)
        except _requests.RequestException as exc:
            raise FetchError(None, f"request failed: {exc}")
        if resp.status_code != 200:
            raise FetchError(resp.status_code, f"HTTP {resp.status_code}")
        return resp.status_code, resp.text
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        raise FetchError(exc.code, f"HTTP {exc.code}")
    except Exception as exc:
        raise FetchError(None, f"request failed: {exc}")


# --------------------------------------------------------------------------
# robots.txt
# --------------------------------------------------------------------------
def robots_allows(origin, path, delay_default):
    """Check robots.txt for one origin. Returns (allowed, crawl_delay, note).

    Only the `User-agent: *` rules are applied, with simple Disallow
    prefix matching. If robots.txt cannot be fetched, the site is still
    fetched once, slowly — and the report says robots.txt was unreachable.
    """
    robots_url = origin + "/robots.txt"
    try:
        _, text = fetch(robots_url, timeout=10)
    except FetchError as exc:
        return True, delay_default, f"robots.txt unreachable ({exc}); proceeding slowly"
    in_wildcard = False
    disallows = []
    allows = []
    crawl_delay = delay_default
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key = key.strip().lower()
        value = value.strip()
        if key == "user-agent":
            in_wildcard = value == "*"
        elif in_wildcard and key == "disallow" and value:
            disallows.append(value)
        elif in_wildcard and key == "allow" and value:
            allows.append(value)
        elif in_wildcard and key == "crawl-delay":
            try:
                crawl_delay = max(delay_default, float(value))
            except ValueError:
                pass
    for prefix in disallows:
        if path.startswith(prefix):
            if any(path.startswith(a) and len(a) > len(prefix) for a in allows):
                continue
            return False, crawl_delay, f"robots.txt disallows {prefix}"
    return True, crawl_delay, "robots.txt allows this page"


# --------------------------------------------------------------------------
# Minimal DOM + simple CSS selectors (stdlib fallback when bs4 is missing)
# --------------------------------------------------------------------------
class Node:
    __slots__ = ("tag", "attrs", "children", "text", "parent")

    def __init__(self, tag, attrs, parent=None):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []
        self.text = ""
        self.parent = parent

    def all_text(self):
        parts = [self.text]
        for child in self.children:
            parts.append(child.all_text())
        return "".join(parts)

    def descendants(self):
        out = []
        for child in self.children:
            out.append(child)
            out.extend(child.descendants())
        return out


class _TreeBuilder(HTMLParser):
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
            "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("[root]", {})
        self.current = self.root

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, parent=self.current)
        self.current.children.append(node)
        if tag not in self.VOID:
            self.current = node

    def handle_startendtag(self, tag, attrs):
        self.current.children.append(Node(tag, attrs, parent=self.current))

    def handle_endtag(self, tag):
        node = self.current
        while node is not None and node.tag != tag and node.parent is not None:
            node = node.parent
        if node is not None and node.parent is not None:
            self.current = node.parent

    def handle_data(self, data):
        if data.strip():
            self.current.text += data


def _parse_simple_selector(part):
    """One selector part -> (tag, classes, id, attr_name, attr_op, attr_val)."""
    attr_name = attr_op = attr_val = None
    m = re.search(r"\[([^\]]+)\]", part)
    if m:
        part = part[:m.start()] + part[m.end():]
        inner = m.group(1)
        for op in ("^=", "$=", "*=", "="):
            if op in inner:
                attr_name, attr_val = inner.split(op, 1)
                attr_op = op
                attr_val = attr_val.strip("\"'")
                break
        else:
            attr_name = inner.strip()
    id_ = None
    if "#" in part:
        part, id_ = part.split("#", 1)
    bits = part.split(".")
    tag = bits[0] or None
    classes = [b for b in bits[1:] if b]
    return tag, classes, id_, attr_name, attr_op, attr_val


def _matches(node, part):
    tag, classes, id_, attr_name, attr_op, attr_val = _parse_simple_selector(part)
    if tag and tag != "*" and node.tag != tag:
        return False
    node_classes = node.attrs.get("class", "").split()
    if any(c not in node_classes for c in classes):
        return False
    if id_ and node.attrs.get("id") != id_:
        return False
    if attr_name:
        if attr_name not in node.attrs:
            return False
        if attr_op == "=" and node.attrs[attr_name] != attr_val:
            return False
        if attr_op == "^=" and not node.attrs[attr_name].startswith(attr_val):
            return False
        if attr_op == "$=" and not node.attrs[attr_name].endswith(attr_val):
            return False
        if attr_op == "*=" and attr_val not in node.attrs[attr_name]:
            return False
    return True


def _select(root, selector):
    """Descendant selectors only: 'a b .c' — the subset sites.json uses."""
    parts = selector.split()
    current = [root]
    for part in parts:
        nxt = []
        for node in current:
            for cand in node.descendants():
                if _matches(cand, part):
                    nxt.append(cand)
        current = nxt
        if not current:
            break
    return current


class Page:
    """One fetched page, queryable with simple CSS selectors.

    Uses BeautifulSoup when available, otherwise the built-in parser.
    """

    def __init__(self, html, base_url):
        self.base_url = base_url
        self.html = html
        if _BeautifulSoup is not None:
            self.soup = _BeautifulSoup(html, "html.parser")
            self.root = None
        else:
            builder = _TreeBuilder()
            builder.feed(html)
            self.root = builder.root
            self.soup = None

    def select(self, selector):
        if self.soup is not None:
            return [El(e) for e in self.soup.select(selector)]
        return [El(n) for n in _select(self.root, selector)]

    def text(self):
        if self.soup is not None:
            return self.soup.get_text(" ", strip=True)
        return re.sub(r"\s+", " ", self.root.all_text()).strip()


class El:
    """A matched element, same interface for both parsers."""

    def __init__(self, node):
        self.node = node

    def text(self):
        if hasattr(self.node, "get_text"):
            return self.node.get_text(" ", strip=True)
        return re.sub(r"\s+", " ", self.node.all_text()).strip()

    def attr(self, name):
        if hasattr(self.node, "get"):
            return self.node.get(name)
        return self.node.attrs.get(name)

    def select(self, selector):
        if hasattr(self.node, "select"):
            return [El(e) for e in self.node.select(selector)]
        return [El(n) for n in _select(self.node, selector)]


# --------------------------------------------------------------------------
# Field extraction
# --------------------------------------------------------------------------
def clean(text):
    return re.sub(r"\s+", " ", (text or "")).strip()


def extract_field(scope, spec, page_text):
    """One field from a card/page scope.

    spec forms:
      "h3 a"                text of the first match
      "h3 a@href"           an attribute of the first match
      "meta[name=description]@content"
      "literal:Some Name"   a fixed value (use when the page has no
                            clean element for the name)
      "regex:phone"         first US phone number in the scope's text
      "regex:email"         first email address in the scope's text
    """
    if spec is None:
        return ""
    spec = str(spec).strip()
    if not spec:
        return ""
    if spec.startswith("literal:"):
        return spec[len("literal:"):].strip()
    if spec.startswith("regex:"):
        kind = spec[len("regex:"):]
        text = scope.text() if hasattr(scope, "text") else page_text
        if kind == "phone":
            m = PHONE_RE.search(text or "")
            return m.group(0) if m else ""
        if kind == "email":
            m = EMAIL_RE.search(text or "")
            return m.group(0) if m else ""
        return ""
    if "@" in spec:
        selector, _, attr = spec.rpartition("@")
        matches = scope.select(selector) if selector else [scope]
        if matches:
            value = matches[0].attr(attr)
            return clean(value) if value else ""
        return ""
    matches = scope.select(spec)
    if matches:
        return clean(matches[0].text())
    return ""


def normalize_state(value):
    value = clean(value)
    if not value:
        return ""
    if len(value) == 2 and value.isalpha():
        return value.upper()
    return US_STATES.get(value.lower(), value)


def slugify(text):
    text = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return text or "listing"


def make_id(row):
    base = slugify(f"{row.get('name','')} {row.get('state','')}")
    return f"scraped-{base}"[:80]


# --------------------------------------------------------------------------
# Duplicate check against the directory
# --------------------------------------------------------------------------
def load_directory(path):
    if not path or not Path(path).exists():
        return [], f"directory file not found: {path} (duplicate check skipped)"
    try:
        rows, _ = load_file_rows(Path(path))
        return rows, None
    except Exception as exc:
        return [], f"could not read directory file: {exc}"


def load_file_rows(path):
    if path.suffix.lower() == ".json":
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            for key in ("listings", "approved", "rows", "data"):
                if isinstance(data.get(key), list):
                    return data[key], None
            return [], None
        return data, None
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh)), None


def norm_key(row):
    return (re.sub(r"\s+", " ", str(row.get("name", "")).strip().lower()),
            normalize_state(row.get("state", "")))


def norm_host(url):
    try:
        host = urllib.parse.urlparse(str(url or "")).netloc.lower()
    except Exception:
        return ""
    return host.removeprefix("www.") if host.startswith("www.") else host


def norm_phone(value):
    digits = re.sub(r"\D", "", str(value or ""))
    # Drop a leading US country code so (406) 388-9399 matches 406-388-9399.
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return digits if len(digits) == 10 else ""


# Words too generic to prove two names are the same organization.
_GENERIC_NAME_WORDS = {
    "animal", "animals", "shelter", "shelters", "food", "bank", "pantry",
    "pantries", "rescue", "humane", "society", "center", "centre", "pet",
    "pets", "county", "valley", "community", "services", "ministry",
    "interfaith", "adoption", "welfare",
}


def _name_words(name):
    return {w for w in re.findall(r"[a-z]+", str(name or "").lower())
            if len(w) >= 4 and w not in _GENERIC_NAME_WORDS}


def names_similar(a, b):
    """Are two organization names plausibly the same org?

    True when one name contains the other ("Heart of the Valley" inside
    "Heart of the Valley Animal Shelter"), or when they share at least
    two distinctive words. Deliberately strict: two pantry sites run by
    one parent org ("Sister Carmen Food Bank – Lafayette" vs
    "Colorado Pet Pantry") must NOT count as the same listing.
    """
    na = re.sub(r"\s+", " ", str(a or "").strip().lower())
    nb = re.sub(r"\s+", " ", str(b or "").strip().lower())
    if not na or not nb:
        return False
    if na in nb or nb in na:
        return True
    return len(_name_words(a) & _name_words(b)) >= 2


def duplicate_check(row, directory_keys, directory_by_host, directory_phones):
    """Check one scraped row against the directory.

    Returns (is_duplicate, reason_or_warning):
      * same name + state, or same phone number -> duplicate, skip it.
      * same website AND a similar name -> duplicate, skip it.
      * same website but a different name -> NOT a duplicate (it may be
        another location run by the same parent org), but warn Vera to
        check it in the Review Queue. The row is kept.
    """
    if norm_key(row) in directory_keys:
        return True, "same name and state as a directory listing"
    phone = norm_phone(row.get("phone"))
    if phone and phone in directory_phones:
        return True, f"same phone ({row.get('phone')}) as a directory listing"
    host = norm_host(row.get("website") or row.get("sourceUrl"))
    if host and host in directory_by_host:
        existing = directory_by_host[host]
        if names_similar(row.get("name"), existing.get("name")):
            return True, (f"same website ({host}) and a matching name "
                          f"('{existing.get('name')}') as a directory listing")
        return False, (f"same website ({host}) as '{existing.get('name')}' "
                       "in the directory, but a different name — check in "
                       "the Review Queue that it is a different location, "
                       "not the same org twice")
    return False, ""


# --------------------------------------------------------------------------
# Scraping one site
# --------------------------------------------------------------------------
def refuse_reason(url):
    parsed = urllib.parse.urlparse(url)
    host = (parsed.netloc or "").lower().removeprefix("www.")
    for blocked in BLOCKED_HOSTS:
        if host == blocked or host.endswith("." + blocked):
            return (f"REFUSED — {host} blocks automated scraping. "
                    "Facebook/Instagram offers go in by hand through the "
                    "Scrape Importer instead; the scraper will not try to "
                    "work around the block.")
    if any(hint in parsed.path.lower() for hint in LOGIN_PATH_HINTS):
        return ("REFUSED — this looks like a login-walled page. "
                "The scraper only reads public pages.")
    return None


def scrape_site(site, delay, check_only=False):
    """Scrape one configured site. Returns (rows, report dict)."""
    name = site.get("name", site.get("start_url", "unnamed site"))
    report = {"site": name, "status": "", "pages_fetched": 0,
              "rows_found": 0, "rows_kept": 0, "notes": []}
    start_url = site.get("start_url", "")
    if not start_url:
        report["status"] = "skipped"
        report["notes"].append("No start_url in the config for this site.")
        return [], report

    reason = refuse_reason(start_url)
    if reason:
        report["status"] = "refused"
        report["notes"].append(reason)
        return [], report

    parsed = urllib.parse.urlparse(start_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    allowed, crawl_delay, robots_note = robots_allows(origin, parsed.path or "/", delay)
    report["notes"].append(robots_note)
    if not allowed:
        report["status"] = "blocked by robots.txt"
        return [], report
    wait = max(delay, float(site.get("delay_seconds", delay)), crawl_delay)
    if check_only:
        try:
            status, _ = fetch(start_url)
            report["status"] = f"reachable (HTTP {status})"
        except FetchError as exc:
            report["status"] = f"unreachable ({exc})"
        return [], report

    kind = site.get("kind", "listing")
    max_pages = int(site.get("max_pages", DEFAULT_MAX_PAGES))
    rows = []
    url = start_url
    seen_urls = set()
    for page_no in range(1, max_pages + 1):
        if url in seen_urls:
            break
        seen_urls.add(url)
        try:
            _, html = fetch(url)
        except FetchError as exc:
            report["notes"].append(f"Page {page_no} ({url}) failed: {exc}")
            report["status"] = report["status"] or "failed"
            break
        report["pages_fetched"] += 1
        page = Page(html, url)
        page_text = page.text()
        if kind == "single":
            scopes = [page]
        else:
            card_selector = site.get("card_selector", "")
            if not card_selector:
                report["notes"].append("No card_selector in the config for this listing site.")
                break
            scopes = page.select(card_selector)
            if not scopes:
                report["notes"].append(
                    f"No cards matched '{card_selector}' on {url} — "
                    "the page may have changed, or it may load its listings "
                    "with JavaScript. No rows invented.")
        fields = site.get("fields", {})
        for scope in scopes:
            row = {col: "" for col in COLUMNS}
            row["type"] = site.get("type", "org")
            row["state"] = normalize_state(site.get("state", ""))
            row["source"] = site.get("source", urllib.parse.urlparse(url).netloc)
            row["sourceUrl"] = url
            for field, spec in fields.items():
                if field in COLUMNS:
                    row[field] = extract_field(scope, spec, page_text)
            # A listing's own link is its website when the config says so.
            if not row["website"] and fields.get("website"):
                row["website"] = extract_field(scope, fields["website"], page_text)
            if not row["website"]:
                row["website"] = url
            # Optional: take the city from the last part of the name,
            # e.g. "Sister Carmen Food Bank – Lafayette" -> Lafayette.
            split_on = site.get("city_from_name_split")
            if split_on and not row["city"] and split_on in (row["name"] or ""):
                row["city"] = row["name"].rsplit(split_on, 1)[-1].strip()
            # Optional: clean a name taken from a <title>.
            strip_after = site.get("name_strip_after")
            if strip_after and strip_after in (row["name"] or ""):
                row["name"] = row["name"].split(strip_after, 1)[0].strip()
            if not row["name"]:
                continue
            row["id"] = make_id(row)
            rows.append(row)
        report["rows_found"] += len(rows)
        # Pagination: follow the "next page" link if the config gives one.
        next_selector = site.get("next_page_selector")
        if not next_selector or page_no >= max_pages:
            break
        nxt = page.select(next_selector)
        if not nxt:
            break
        href = nxt[0].attr("href")
        if not href:
            break
        url = urllib.parse.urljoin(url, href)
        time.sleep(wait)
    if report["pages_fetched"] and not report["status"]:
        report["status"] = "ok" if rows else "ok — no listings found"
    elif not report["status"]:
        report["status"] = "failed"
    report["rows_found"] = len(rows)
    return rows, report


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(
        description="Wild West Pet Network — generalized polite web scraper")
    parser.add_argument("--config", default="sites.json",
                        help="config file (default: sites.json)")
    parser.add_argument("--out", default="out",
                        help="output folder (default: out)")
    parser.add_argument("--directory", default="../listings.json",
                        help="directory file for the duplicate check "
                             "(default: ../listings.json)")
    parser.add_argument("--delay", type=float, default=DEFAULT_DELAY,
                        help=f"seconds between requests (default: {DEFAULT_DELAY})")
    parser.add_argument("--check-only", action="store_true",
                        help="only check robots.txt and reachability")
    parser.add_argument("--include-duplicates", action="store_true",
                        help="keep rows already in the directory")
    args = parser.parse_args(argv)

    for note in dependency_note():
        log("Note: " + note)
    log(f"Wild West Pet Network scraper v{VERSION} — polite mode, "
        f"delay {args.delay}s, User-Agent identifies the project.")

    config_path = Path(args.config)
    if not config_path.exists():
        log(f"Config file not found: {config_path}")
        log("Copy sites.json and edit it — see README.md for the format.")
        return 2
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except Exception as exc:
        log(f"Could not read config {config_path}: {exc}")
        return 2
    sites = config.get("sites", []) if isinstance(config, dict) else config
    if not sites:
        log("No sites in the config — nothing to scrape.")
        return 0

    directory, dir_note = load_directory(args.directory)
    directory_keys = {norm_key(r) for r in directory}
    directory_by_host = {}
    for r in directory:
        host = norm_host(r.get("website") or r.get("sourceUrl"))
        if host:
            directory_by_host.setdefault(host, r)
    directory_phones = {norm_phone(r.get("phone")) for r in directory} - {""}
    if dir_note:
        log("Note: " + dir_note)
    else:
        log(f"Directory loaded for duplicate check: {len(directory)} listings.")

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")

    all_rows, reports = [], []
    for site in sites:
        if not site.get("enabled", True):
            reports.append({"site": site.get("name", "?"), "status": "disabled",
                            "pages_fetched": 0, "rows_found": 0, "rows_kept": 0,
                            "notes": ["Disabled in the config — skipped."]})
            continue
        log(f"\n-- {site.get('name', site.get('start_url'))} --")
        rows, report = scrape_site(site, delay=args.delay,
                                   check_only=args.check_only)
        log(f"   {report['status']} — {report['pages_fetched']} page(s), "
            f"{report['rows_found']} row(s) found")
        for note in report["notes"]:
            log(f"   {note}")
        # Duplicate check + kill-shelter wording flag.
        kept = []
        for row in rows:
            is_dup, message = duplicate_check(row, directory_keys,
                                              directory_by_host,
                                              directory_phones)
            if is_dup:
                report.setdefault("duplicates_skipped", []).append(
                    f"{row.get('name')} ({row.get('state')}) — already in the "
                    f"directory: {message}")
                continue
            if message:
                report.setdefault("warnings", []).append(
                    f"{row.get('name')}: {message}")
            text = f"{row.get('name','')} {row.get('services','')}".lower()
            if "kill shelter" in text:
                report.setdefault("warnings", []).append(
                    f"{row.get('name')}: mentions 'kill shelter' — check it in "
                    "the Review Queue, which renames it Open-Admission Shelter.")
            kept.append(row)
        report["rows_kept"] = len(kept)
        if not args.include_duplicates:
            rows = kept
        all_rows.extend(rows)
        reports.append(report)
        if site is not sites[-1]:
            time.sleep(args.delay)

    # De-duplicate within this run itself (same listing from two sites).
    seen, unique_rows = set(), []
    for row in all_rows:
        key = norm_key(row)
        if key in seen:
            continue
        seen.add(key)
        unique_rows.append(row)

    summary = {
        "scraper": f"Wild West Pet Network scraper v{VERSION}",
        "run_at_utc": stamp,
        "config": str(config_path),
        "sites": reports,
        "rows_found": sum(r["rows_found"] for r in reports),
        "rows_kept": len(unique_rows),
        "directory_listings": len(directory),
    }
    if args.check_only:
        log("\nCheck-only run — nothing was scraped and no output files were written.")
    else:
        json_path = out_dir / f"scraped-{stamp}.json"
        csv_path = out_dir / f"scraped-{stamp}.csv"
        json_path.write_text(json.dumps(unique_rows, indent=2), encoding="utf-8")
        with open(csv_path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(unique_rows)
        report_path = out_dir / f"report-{stamp}.json"
        report_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        log(f"\nWrote {json_path} ({len(unique_rows)} row(s))")
        log(f"Wrote {csv_path} ({len(unique_rows)} row(s))")
        log(f"Wrote {report_path}")
        log("Next step: open the Scrape Importer, import the .json or .csv, "
            "check each find, and approve what goes to the Review Queue.")

    log("\n--- Run summary ---")
    for r in reports:
        log(f"  {r['site']}: {r['status']} — found {r['rows_found']}, kept {r['rows_kept']}")
        for d in r.get("duplicates_skipped", []):
            log(f"    duplicate skipped: {d}")
        for w in r.get("warnings", []):
            log(f"    warning: {w}")
    log(f"  Total kept: {len(unique_rows)} new listing(s). "
        "Nothing was invented — every row came from a page that loaded.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
