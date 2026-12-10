"""
reference_snapshots.py
Shared helpers for the reviewed reference snapshots in references/.

Three source lists cannot be fetched reliably by a script:
  - FCC Covered List: fcc.gov answers automated requests with HTTP 403.
  - DHS UFLPA Entity List: dhs.gov sometimes answers automated requests with 403.
  - NDAA §§ 1260H and 5949: no machine-readable list exists.

For these, the repository ships a reviewed snapshot in references/. Each
snapshot records its source, the date it was verified, and the number of
records it should contain. The fetch scripts use these helpers so that:
  - a snapshot that is missing, unreadable, or the wrong size stops the run
    with a clear error instead of producing an empty list, and
  - a failed fetch never overwrites a good output file with [].
"""

import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REFERENCES_DIR = os.path.join(SCRIPT_DIR, "..", "references")
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "..", "output", "raw")


class SnapshotError(Exception):
    """Raised when a reference snapshot is missing, unreadable, or incomplete."""


def load_snapshot(file_name):
    """
    Load a snapshot file of the form
        {"list": ..., "as_of": ..., "verified_on": ..., "expected_count": N,
         "entities": [ ... ]}
    and confirm it holds exactly expected_count records.
    Returns (entities, metadata).
    """
    path = os.path.join(REFERENCES_DIR, file_name)
    if not os.path.exists(path):
        raise SnapshotError(
            f"Required reference file is missing: references/{file_name}. "
            "Download the complete repository, including the references folder."
        )
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except Exception as e:
        raise SnapshotError(f"Could not read references/{file_name}: {e}")

    entities = data.get("entities") if isinstance(data, dict) else None
    if not isinstance(entities, list) or not entities:
        raise SnapshotError(f"references/{file_name} contains no entities.")

    expected = data.get("expected_count")
    if expected is not None and len(entities) != expected:
        raise SnapshotError(
            f"references/{file_name} has {len(entities)} entities but says it "
            f"should have {expected}. The file may be damaged or partly edited."
        )

    meta = {k: v for k, v in data.items() if k != "entities"}
    return entities, meta


def write_output(file_name, entities):
    """
    Write a source list to output/raw/. Refuses to write an empty list, so a
    failed fetch can never replace good data with nothing.
    """
    if not entities:
        raise SnapshotError(
            f"Refusing to write an empty output/raw/{file_name}. "
            "The previous file, if any, has been left unchanged."
        )
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, file_name)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(entities, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)
    return path


def stop(message):
    """Print an error and stop the script with a non-zero exit code."""
    print(f"\nERROR: {message}", file=sys.stderr)
    sys.exit(1)
