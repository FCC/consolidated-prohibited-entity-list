"""
fetch_treasury_ns_cmic.py
Builds output/raw/treasury_ns_cmic.json, the Treasury Non-SDN Chinese
Military-Industrial Complex Companies List (NS-CMIC List, 31 CFR Part 586).

Primary source: the Consolidated Screening List (CSL) published at
data.trade.gov, which carries Treasury's NS-CMIC records. This is the same
download fetch_bis_entity_list.py uses.

Backup source: references/treasury_ns_cmic_snapshot.json, a reviewed copy.

Why the change: the old Treasury XML address now returns "404 Not Found", and
the old web-page fallback picked up a page heading ("Guidance for Specific
Industries") as if it were a company, producing a one-record list.

This script never writes an empty or obviously short list.
"""

from reference_snapshots import SnapshotError, load_snapshot, stop, write_output
from fetch_bis_entity_list import load_csl_data, parse_record

SNAPSHOT_FILE = "treasury_ns_cmic_snapshot.json"
OUTPUT_FILE = "treasury_ns_cmic.json"
CMIC_SOURCE = ("Non-SDN Chinese Military-Industrial Complex Companies List (CMIC) "
               "- Treasury Department")
CITE = "31 CFR Part 586; E.O. 13959, as amended by E.O. 14032"
NOTE = "Non-SDN Chinese Military-Industrial Complex Companies List (31 CFR Part 586)."
# Use the live data only if it has at least 90% as many records as the snapshot.
MIN_LIVE_SHARE = 0.9


def _key(name):
    return "".join(ch for ch in name.lower() if ch.isalnum())


def fetch_live():
    records = load_csl_data()
    if not records:
        return []
    entities = []
    for item in records:
        if item.get("source") != CMIC_SOURCE:
            continue
        e = parse_record(item, "Treasury NS-CMIC List", 2)
        if not e:
            continue
        e["federal_register_cite"] = e.get("federal_register_cite") or CITE
        e["notes"] = NOTE
        entities.append(e)
    print(f"[CMIC] {len(entities)} NS-CMIC records found in the Consolidated Screening List")
    return entities


def report_differences(live, snapshot):
    live_keys = {_key(e["entity_name"]) for e in live}
    snap_keys = {_key(e["entity_name"]) for e in snapshot}
    added = [e["entity_name"] for e in live if _key(e["entity_name"]) not in snap_keys]
    removed = [e["entity_name"] for e in snapshot if _key(e["entity_name"]) not in live_keys]
    if not added and not removed:
        print(f"[CMIC] Live data matches references/{SNAPSHOT_FILE}.")
        return
    print(f"[CMIC] NOTE: The live data differs from references/{SNAPSHOT_FILE}. "
          "Confirm the change with Treasury and update the snapshot.")
    for name in added:
        print(f"    live data only:   {name}")
    for name in removed:
        print(f"    snapshot only:    {name}")


def fetch():
    try:
        snapshot, meta = load_snapshot(SNAPSHOT_FILE)
    except SnapshotError as e:
        stop(str(e))

    live = fetch_live()
    if live and len(live) >= MIN_LIVE_SHARE * len(snapshot):
        report_differences(live, snapshot)
        entities, source_used = live, "Consolidated Screening List (data.trade.gov)"
    else:
        if live:
            print(f"[CMIC] WARNING: The live data gave only {len(live)} records "
                  f"(snapshot has {len(snapshot)}). Using the snapshot instead.")
        print(f"[CMIC] Using references/{SNAPSHOT_FILE} "
              f"(list as of {meta.get('as_of')}, verified {meta.get('verified_on')}).")
        entities, source_used = snapshot, f"references/{SNAPSHOT_FILE}"

    try:
        path = write_output(OUTPUT_FILE, entities)
    except SnapshotError as e:
        stop(str(e))
    print(f"[CMIC] {len(entities)} entities -> {path} (source: {source_used})")
    return entities


if __name__ == "__main__":
    fetch()
