"""
fetch_uflpa.py
Fetches the DHS UFLPA Entity List published by the Forced Labor Enforcement
Task Force.

Order of sources:
  1. The DHS UFLPA Entity List page (https://www.dhs.gov/uflpa-entity-list).
     The page has one table per sub-list, and an entity can appear in more
     than one table. Rows are combined so each entity appears once, and the
     aliases written in parentheses after a name are moved into "aka".
  2. The reviewed snapshot in references/uflpa_snapshot.json, built from the
     Federal Register appendix to the latest DHS notice. It is used when
     dhs.gov cannot be reached (it answers some automated requests with 403)
     or when the page returns far fewer entities than the snapshot.

When the live page is used, the script prints any names that differ from the
snapshot so the snapshot can be updated. A failed fetch never writes an empty
list.

Outputs: output/raw/uflpa.json
"""

import re
from datetime import datetime

import requests
from bs4 import BeautifulSoup

from reference_snapshots import SnapshotError, load_snapshot, stop, write_output

DHS_PAGE = "https://www.dhs.gov/uflpa-entity-list"
SNAPSHOT_FILE = "uflpa_snapshot.json"
OUTPUT_FILE = "uflpa.json"
SOURCE_LIST = "DHS UFLPA Entity List"

# The live page is used only if it yields at least this share of the snapshot.
MIN_LIVE_SHARE = 0.9

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

NAME_HEADERS = {"name of entity", "entity name", "name"}
DATE_HEADERS = {"effective date", "date added", "date"}
SUB_LISTS = ["2(d)(2)(B)(i)", "2(d)(2)(B)(ii)", "2(d)(2)(B)(v)"]

ALIAS_START = re.compile(
    r"\s*\((?:and \w+ alias(?:es)?:|including \w+ alias(?:es)?:|also known as|formerly known as)\s*",
    re.IGNORECASE,
)
AFFILIATE_SUFFIXES = [", and subsidiaries", " and subsidiaries",
                      " and its subordinate and affiliated entities"]
ABBREVIATION_END = re.compile(r"\b(Ltd|Co|Inc|Corp)\.$")


def _trim_period(text):
    text = text.strip()
    if text.endswith(".") and not ABBREVIATION_END.search(text):
        text = text[:-1]
    return text.strip()


def split_name(raw):
    """
    Split a DHS row such as
      'Hetian Taida Apparel Co., Ltd (and one alias: Hetian TEDA Garment)'
    into ('Hetian Taida Apparel Co., Ltd', ['Hetian TEDA Garment'], False).
    The third value is True when the listing also covers subsidiaries or
    affiliated entities.
    """
    text = " ".join(raw.replace("\xa0", " ").split())
    if text.endswith(")."):
        text = text[:-1]
    text = _trim_period(text)

    covers_affiliates = False
    for suffix in AFFILIATE_SUFFIXES:
        if text.lower().endswith(suffix):
            text = text[: -len(suffix)].strip()
            covers_affiliates = True

    aliases = []
    match = ALIAS_START.search(text)
    if match and text.endswith(")"):
        name = text[: match.start()].strip()
        inner = text[match.start():].strip()[1:-1]
        inner = re.sub(r"^(and|including) \w+ alias(es)?:\s*", "", inner, flags=re.IGNORECASE)
        parts = re.split(r";\s*|\s+and formerly known as\s+|\s+and also known as\s+", inner)
        for part in parts:
            part = re.sub(r"^(and\s+)?(also known as|formerly known as)\s+", "", part.strip(),
                          flags=re.IGNORECASE)
            part = _trim_period(re.sub(r"^and\s+", "", part))
            for piece in re.split(r"(?:(?<=Ltd\.)|(?<=Co\.))\s+and\s+", part):
                if piece.strip():
                    aliases.append(piece.strip())
    else:
        name = text
        abbreviation = re.search(r"\s*\(([A-Z]{2,6})\)$", name)
        if abbreviation:
            aliases.append(abbreviation.group(1))
            name = name[: abbreviation.start()]

    return _trim_period(name.rstrip(",")), aliases, covers_affiliates


def _key(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _iso_date(text):
    try:
        return datetime.strptime(text.strip(), "%B %d, %Y").date().isoformat()
    except ValueError:
        return text.strip() or None


def parse_uflpa_tables(soup):
    """Return one record per entity from the tables on the DHS page."""
    tables = soup.find_all("table")
    print(f"[UFLPA] Found {len(tables)} table(s) on the page")
    combined = {}

    for table_index, table in enumerate(tables):
        rows = table.find_all("tr")
        if not rows:
            continue
        header = [c.get_text(" ", strip=True).lower() for c in rows[0].find_all(["th", "td"])]
        name_col = next((i for i, h in enumerate(header) if h in NAME_HEADERS), 0)
        date_col = next((i for i, h in enumerate(header) if h in DATE_HEADERS), None)
        sub_list = SUB_LISTS[table_index] if len(tables) == len(SUB_LISTS) else None

        for row in rows[1:]:
            cells = [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]
            if len(cells) <= name_col or len(cells[name_col].strip()) < 3:
                continue
            if cells[name_col].strip().lower() in NAME_HEADERS:
                continue
            name, aliases, covers_affiliates = split_name(cells[name_col])
            date = _iso_date(cells[date_col]) if date_col is not None and len(cells) > date_col else None

            record = combined.setdefault(_key(name), {
                "name": name, "aka": [], "dates": set(), "sub_lists": [], "affiliates": False,
            })
            for alias in aliases:
                if alias not in record["aka"] and _key(alias) != _key(name):
                    record["aka"].append(alias)
            if date:
                record["dates"].add(date)
            if sub_list and sub_list not in record["sub_lists"]:
                record["sub_lists"].append(sub_list)
            record["affiliates"] |= covers_affiliates

    entities = []
    for record in combined.values():
        dates = sorted(record["dates"])
        notes = []
        if record["sub_lists"]:
            notes.append("UFLPA Entity List, " + ", ".join(
                "section " + s for s in record["sub_lists"]) + ".")
        if record["affiliates"]:
            notes.append("The listing also covers the entity's subsidiaries or subordinate "
                         "and affiliated entities.")
        if len(dates) > 1:
            notes.append("Effective dates by sub-list: " + ", ".join(dates) + ".")
        notes.append(f"Read from {DHS_PAGE}.")
        entities.append({
            "entity_name": record["name"],
            "aka": record["aka"],
            "country": "CN",
            "source_list": SOURCE_LIST,
            "list_category": 2,
            "date_added": dates[0] if dates else None,
            "federal_register_cite": None,
            "notes": " ".join(notes),
        })
    return entities


def fetch_live():
    print(f"[UFLPA] Fetching {DHS_PAGE}")
    try:
        r = requests.get(DHS_PAGE, headers=HEADERS, timeout=60)
        r.raise_for_status()
    except Exception as e:
        print(f"[UFLPA] Could not fetch the DHS page: {e}")
        return []
    return parse_uflpa_tables(BeautifulSoup(r.text, "lxml"))


def report_differences(live, snapshot):
    live_keys = {_key(e["entity_name"]) for e in live}
    snap_keys = {_key(e["entity_name"]) for e in snapshot}
    added = [e["entity_name"] for e in live if _key(e["entity_name"]) not in snap_keys]
    removed = [e["entity_name"] for e in snapshot if _key(e["entity_name"]) not in live_keys]
    if not added and not removed:
        print("[UFLPA] Live page matches references/uflpa_snapshot.json.")
        return
    print("[UFLPA] NOTE: The live page differs from references/uflpa_snapshot.json. "
          "Check the latest DHS notice and update the snapshot.")
    for name in added:
        print(f"    on dhs.gov only:    {name}")
    for name in removed:
        print(f"    in snapshot only:   {name}")


def fetch():
    try:
        snapshot, meta = load_snapshot(SNAPSHOT_FILE)
    except SnapshotError as e:
        stop(str(e))

    live = fetch_live()
    if live and len(live) >= MIN_LIVE_SHARE * len(snapshot):
        report_differences(live, snapshot)
        entities, source_used = live, "dhs.gov"
    else:
        if live:
            print(f"[UFLPA] WARNING: The DHS page gave only {len(live)} entities "
                  f"(snapshot has {len(snapshot)}). Using the snapshot instead.")
        print(f"[UFLPA] Using references/{SNAPSHOT_FILE} "
              f"(list as of {meta.get('as_of')}, verified {meta.get('verified_on')}).")
        entities, source_used = snapshot, f"references/{SNAPSHOT_FILE}"

    try:
        path = write_output(OUTPUT_FILE, entities)
    except SnapshotError as e:
        stop(str(e))
    print(f"[UFLPA] {len(entities)} entities -> {path} (source: {source_used})")
    return entities


if __name__ == "__main__":
    fetch()
