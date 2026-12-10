"""
fetch_covered_list.py
Produces the FCC Covered List (47 CFR § 1.50002) for the master list.

Source: references/covered_list_snapshot.json, a reviewed copy of
https://www.fcc.gov/supplychain/coveredlist. The snapshot has one record per
named company and one record per equipment or service category; the
entry_type field says which.

Why a snapshot: fcc.gov answers automated requests with HTTP 403, and the
Covered List describes covered equipment and services in prose rather than as
a list of entity names, so a page parse cannot reliably produce entity
records. The Covered List changes only by FCC action with public notice, so a
reviewed snapshot is both more reliable and easier to audit.

Cross-check: the script also tries to read the live page. If it can, it
compares the company names shown in bold on the page with the snapshot and
prints any differences. The live page is never used as the data source, and
a blocked request is reported but does not stop the run.

Outputs: output/raw/covered_list.json
"""

import re

import requests
from bs4 import BeautifulSoup

from reference_snapshots import SnapshotError, load_snapshot, stop, write_output

FCC_PAGE_URL = "https://www.fcc.gov/supplychain/coveredlist"
SNAPSHOT_FILE = "covered_list_snapshot.json"
OUTPUT_FILE = "covered_list.json"


def _key(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def cross_check(snapshot):
    """Compare bold company names on the live FCC page with the snapshot."""
    try:
        r = requests.get(FCC_PAGE_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
        r.raise_for_status()
    except Exception as e:
        print(f"[covered_list] Cross-check skipped: could not read {FCC_PAGE_URL} ({e}).")
        return

    soup = BeautifulSoup(r.text, "lxml")
    live_names = set()
    for table in soup.find_all("table"):
        for bold in table.find_all(["strong", "b"]):
            name = " ".join(bold.get_text(" ", strip=True).split()).rstrip(".,")
            if len(name) > 3:
                live_names.add(name)
    if not live_names:
        print("[covered_list] Cross-check skipped: no company names found on the live page.")
        return

    snap_names = {e["entity_name"] for e in snapshot if e.get("entry_type") == "named_entity"}
    snap_keys = {_key(n) for n in snap_names}
    live_keys = {_key(n) for n in live_names}
    only_live = sorted(n for n in live_names if _key(n) not in snap_keys)
    only_snap = sorted(n for n in snap_names if _key(n) not in live_keys)
    if not only_live and not only_snap:
        print("[covered_list] Cross-check: company names on fcc.gov match the snapshot.")
        return
    print("[covered_list] NOTE: fcc.gov and references/covered_list_snapshot.json differ. "
          "Review the Covered List and update the snapshot.")
    for n in only_live:
        print(f"    on fcc.gov only:    {n}")
    for n in only_snap:
        print(f"    in snapshot only:   {n}")


def fetch():
    try:
        entities, meta = load_snapshot(SNAPSHOT_FILE)
        print(f"[covered_list] {len(entities)} entries from references/{SNAPSHOT_FILE} "
              f"(Covered List as of {meta.get('as_of')}, verified {meta.get('verified_on')}).")
        cross_check(entities)
        path = write_output(OUTPUT_FILE, entities)
    except SnapshotError as e:
        stop(str(e))

    print(f"[covered_list] {len(entities)} entries -> {path}")
    return entities


if __name__ == "__main__":
    fetch()
