"""
fetch_ndaa_lists.py
Loads the named company lists for NDAA FY2023 § 5949 (Pub. L. 117-263) and
NDAA FY2021 § 1260H (Pub. L. 116-283) from references/ndaa_fallback.json.

Neither list can be extracted from the statute itself:
  - § 5949 names three semiconductor companies (SMIC, CXMT, YMTC) in the
    statutory text.
  - § 1260H directs the Department of Defense to publish its list of
    "Chinese military companies" in the Federal Register. The list is not in
    the statute.

references/ndaa_fallback.json is therefore the source for both lists. It is a
reviewed snapshot and must be updated by hand when DoD publishes a new
§ 1260H notice or a removal notice.

Current § 1260H snapshot: DoD notice of June 10, 2026 (91 FR 35189,
FR Doc. 2026-11571), with WuXi AppTec Co., Ltd. removed per the DoD removal
notice of November 10, 2026 (91 FR 72536, FR Doc. 2026-22840).

If the reference file is missing or either list is empty, this script stops
with an error and does not overwrite the existing output files.

Outputs: output/raw/ndaa_5949.json, output/raw/ndaa_1260h.json
"""

import json
import os

from reference_snapshots import REFERENCES_DIR, SnapshotError, stop, write_output

FALLBACK_PATH = os.path.join(REFERENCES_DIR, "ndaa_fallback.json")

NDAA_SOURCES = {
    "5949": {"label": "NDAA FY2023 § 5949", "output_file": "ndaa_5949.json"},
    "1260h": {"label": "NDAA FY2021 § 1260H", "output_file": "ndaa_1260h.json"},
}


def load_reference():
    if not os.path.exists(FALLBACK_PATH):
        raise SnapshotError(
            "Required reference file is missing: references/ndaa_fallback.json. "
            "Download the complete repository, including the references folder."
        )
    try:
        with open(FALLBACK_PATH, encoding="utf-8-sig") as f:
            data = json.load(f)
    except Exception as e:
        raise SnapshotError(f"Could not read references/ndaa_fallback.json: {e}")
    if not isinstance(data, list):
        raise SnapshotError("references/ndaa_fallback.json should contain a list of entities.")
    return data


def fetch():
    try:
        all_entities = load_reference()
        results = {}
        for key, cfg in NDAA_SOURCES.items():
            entities = [e for e in all_entities if e.get("source_list") == cfg["label"]]
            print(f"[NDAA {key.upper()}] {len(entities)} entities from references/ndaa_fallback.json")
            if not entities:
                raise SnapshotError(
                    f"references/ndaa_fallback.json has no {cfg['label']} entities."
                )
            results[key] = entities

        for key, cfg in NDAA_SOURCES.items():
            path = write_output(cfg["output_file"], results[key])
            print(f"  -> {path}")
    except SnapshotError as e:
        stop(str(e))

    return results


if __name__ == "__main__":
    fetch()
