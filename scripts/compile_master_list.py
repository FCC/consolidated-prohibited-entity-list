"""
compile_master_list.py
Reads all output/raw/*.json files, deduplicates (with fuzzy matching), and compiles
the master prohibited entities list as both CSV and JSON.

Outputs:
  output/prohibited_entities_YYYYMMDD.csv
  output/prohibited_entities_YYYYMMDD.json
  output/run_summary.txt
  output/changes_YYYYMMDD.csv  (only when --diff is passed)

Every source in REQUIRED_SOURCES must be present and non-empty, or the script
stops without writing a master list. federal_register_ndaa.json (leads for
manual review) is never included.

Usage:
  python compile_master_list.py                  # standard compile
  python compile_master_list.py --diff           # compile + diff against last snapshot
  python compile_master_list.py --allow-partial  # build anyway; files are marked _INCOMPLETE
"""

import csv
import json
import os
import re
import sys
from datetime import date
from glob import glob

try:
    from rapidfuzz import fuzz
    FUZZY_AVAILABLE = True
except ImportError:
    FUZZY_AVAILABLE = False
    print("WARNING: rapidfuzz not installed. Falling back to exact dedup.")
    print("Install with: pip install rapidfuzz --break-system-packages")

SCRIPT_DIR = os.path.dirname(__file__)
RAW_DIR = os.path.join(SCRIPT_DIR, "..", "output", "raw")
OUT_DIR = os.path.join(SCRIPT_DIR, "..", "output")

FUZZY_THRESHOLD = 92  # minimum similarity score (0-100) to consider two names
# Two names that pass the threshold are merged only if they also pass the
# safety checks in is_same_entity() below. Without those checks, distinct
# designations such as "CSSC 701st Research Institute" and "CSSC 702nd
# Research Institute", or "SMIC (Beijing)" and "SMIC (Tianjin)", were merged
# and one name disappeared from the list.

# Country names used by some sources, mapped to the 2-letter codes used by the
# others, so the same company is compared under one country.
COUNTRY_CODES = {
    "china": "CN", "people's republic of china": "CN", "prc": "CN",
    "hong kong": "HK", "macau": "MO", "macao": "MO",
    "russia": "RU", "russian federation": "RU",
    "iran": "IR", "north korea": "KP", "cuba": "CU", "venezuela": "VE",
}

FIELDS = [
    "entity_name",
    "aka",
    "country",
    "source_list",
    "list_category",
    "date_added",
    "federal_register_cite",
    "notes",
    "compiled_date",
]

CATEGORY_LABELS = {
    1: "FCC Covered List (§ 1.50002)",
    2: "Statutory Source List (§ 2.902(2))",
    3: "Foreign Adversary (§ 2.902(3))",
}

DIFF_FIELDS = ["entity_name", "country", "source_list", "change_type", "compiled_date"]


def normalize_name(name):
    """Normalize entity name for comparison."""
    name = name.lower().strip()
    name = re.sub(r"[,\.;:()\-]", " ", name)
    name = re.sub(r"\b(co|corp|inc|ltd|llc|the|and|of|a)\b", "", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


def normalize_country(value):
    """Return a 2-letter country code where possible ("China" -> "CN")."""
    value = (value or "").strip()
    if not value:
        return ""
    return COUNTRY_CODES.get(value.lower(), value.upper() if len(value) == 2 else value)


# The source files that must all be present, and non-empty, for a complete build.
REQUIRED_SOURCES = [
    ("covered_list.json", "fetch_covered_list.py"),
    ("bis_entity_list.json", "fetch_bis_entity_list.py"),
    ("bis_meu_list.json", "fetch_bis_entity_list.py"),
    ("uflpa.json", "fetch_uflpa.py"),
    ("ndaa_5949.json", "fetch_ndaa_lists.py"),
    ("ndaa_1260h.json", "fetch_ndaa_lists.py"),
    ("treasury_ns_cmic.json", "fetch_treasury_ns_cmic.py"),
    ("foreign_adversaries.json", "fetch_foreign_adversaries.py"),
]

# Files that are written to output/raw/ but are NOT part of the master list.
# federal_register_ndaa.json holds regex leads for manual review, not confirmed entries.
EXCLUDED_FILES = {"federal_register_ndaa.json"}


def load_all_raw(allow_partial=False):
    """
    Load the required source files from output/raw/.
    Stops with an error if any required file is missing, unreadable, or empty,
    unless allow_partial is True. Returns (entities, source_counts, problems).
    """
    all_entities = []
    source_counts = {}
    problems = []
    expected_dir = os.path.realpath(RAW_DIR)

    for fname, script in REQUIRED_SOURCES:
        path = os.path.join(RAW_DIR, fname)
        resolved = os.path.realpath(path)
        # CWE-73: Validate path is inside expected RAW_DIR before opening
        if not resolved.startswith(expected_dir + os.sep):
            problems.append(f"{fname}: path outside expected directory")
            continue
        if not os.path.exists(resolved):
            problems.append(f"{fname} is missing (run {script})")
            print(f"  MISSING          {fname}  (run {script})")
            continue
        try:
            with open(resolved, encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            problems.append(f"{fname} could not be read: {e}")
            print(f"  UNREADABLE       {fname}: {e}")
            continue
        if not isinstance(data, list) or not data:
            problems.append(f"{fname} has 0 entities (re-run {script})")
            print(f"  Loaded     0 entities from {fname} *** EMPTY ***")
            source_counts[fname] = 0
            continue
        print(f"  Loaded {len(data):>5} entities from {fname}")
        for e in data:
            e["country"] = normalize_country(e.get("country"))
        all_entities.extend(data)
        src = data[0].get("source_list", fname)
        source_counts[src] = source_counts.get(src, 0) + len(data)

    for path in sorted(glob(os.path.join(RAW_DIR, "*.json"))):
        if os.path.basename(path) in EXCLUDED_FILES:
            print(f"  Skipped          {os.path.basename(path)} (leads for manual review, "
                  "not part of the master list)")

    if problems and not allow_partial:
        print("\nERROR: The master list was NOT compiled because these sources are "
              "missing or empty:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        print("\nFix the source(s) above and run again. To build an incomplete list on "
              "purpose, run: python compile_master_list.py --allow-partial", file=sys.stderr)
        sys.exit(1)

    return all_entities, source_counts, problems


def merge_into(existing, new_entity):
    """Merge a duplicate entity's metadata into the existing record."""
    new_source = new_entity.get("source_list", "")
    existing_sources = [x.strip() for x in existing["source_list"].split(";")]
    for src in (x.strip() for x in new_source.split(";")):
        if src and src not in existing_sources:
            existing_sources.append(src)
    existing["source_list"] = "; ".join(existing_sources)

    # Keep every name. If the merged record used a different spelling, keep it
    # as an alias so a search for either name still finds the entity.
    names = set(existing.get("aka") or []) | set(new_entity.get("aka") or [])
    other_name = new_entity.get("entity_name", "")
    if other_name and other_name != existing.get("entity_name"):
        names.add(other_name)
    existing["aka"] = sorted(names)

    # Fill in a date_added if the existing record has none
    if new_entity.get("date_added") and not existing.get("date_added"):
        existing["date_added"] = new_entity["date_added"]


def deduplicate_exact(entities):
    """Fast exact dedup by normalized name + country."""
    seen = {}
    deduped = []

    for entity in entities:
        name = entity.get("entity_name", "").strip()
        country = entity.get("country", "").strip()
        key = (normalize_name(name), country.lower())

        if key in seen:
            merge_into(deduped[seen[key]], entity)
        else:
            seen[key] = len(deduped)
            deduped.append(dict(entity))

    return deduped


# An acronym of 4 or more capital letters in parentheses, such as (CASC) or
# (SMIC). Shorter ones such as (UK) or (USA) usually name a place, which makes
# the record a different company, so they are not ignored.
ACRONYM_IN_PARENS = re.compile(r"\(\s*[A-Z][A-Z0-9&\-]{3,15}\s*\)")


def _sources(entity):
    return {x.strip() for x in entity.get("source_list", "").split(";") if x.strip()}


def _numbers(name):
    return re.findall(r"\d+", name)


def _words(name):
    """Normalized words of a name, ignoring an acronym in parentheses, e.g. (CASC)."""
    return set(normalize_name(ACRONYM_IN_PARENS.sub(" ", name)).split())


def is_same_entity(a, b):
    """
    Safety checks applied after the fuzzy score passes FUZZY_THRESHOLD.
      1. The two records come from different source lists. Each government
         list already names each designation once, so two similar names on
         the same list are two different designations.
      2. Any numbers in the names are identical (701st vs 702nd Research
         Institute, 32 vs 720 Repair Plant).
      3. The names have the same words, apart from an acronym in parentheses
         and small spelling differences (for example "Technologies" vs
         "Technology"). An extra word such as a city ("Beijing") or a country
         ("UK") means a different company.
    """
    if _sources(a) & _sources(b):
        return False
    name_a, name_b = a.get("entity_name", ""), b.get("entity_name", "")
    if _numbers(name_a) != _numbers(name_b):
        return False
    words_a, words_b = _words(name_a), _words(name_b)
    if words_a == words_b:
        return True
    if len(words_a) != len(words_b):
        return False
    only_a, only_b = sorted(words_a - words_b), sorted(words_b - words_a)
    return all(fuzz.ratio(x, y) >= 90 for x, y in zip(only_a, only_b))


def deduplicate_fuzzy(entities, merge_log=None):
    """
    Two-pass dedup:
      Pass 1: exact key match (fast)
      Pass 2: rapidfuzz near-match within the same country, then the safety
              checks in is_same_entity()
    Every fuzzy merge is listed in output/fuzzy_merges.csv for review.
    """
    # Pass 1
    deduped = deduplicate_exact(entities)
    print(f"  After exact dedup: {len(deduped)}")

    # Pass 2: fuzzy within country groups
    by_country = {}
    for i, e in enumerate(deduped):
        c = e.get("country", "").lower()
        by_country.setdefault(c, []).append(i)

    merged = set()
    fuzzy_merge_count = 0

    for country, indices in by_country.items():
        if len(indices) < 2:
            continue
        names = [(i, normalize_name(deduped[i].get("entity_name", ""))) for i in indices]

        for j, (i, norm_name) in enumerate(names):
            if i in merged:
                continue
            for i2, norm_name2 in names[j+1:]:
                if i2 in merged:
                    continue
                score = fuzz.token_sort_ratio(norm_name, norm_name2)
                if score >= FUZZY_THRESHOLD and is_same_entity(deduped[i], deduped[i2]):
                    if merge_log is not None:
                        merge_log.append({
                            "kept_name": deduped[i].get("entity_name", ""),
                            "kept_source": deduped[i].get("source_list", ""),
                            "merged_name": deduped[i2].get("entity_name", ""),
                            "merged_source": deduped[i2].get("source_list", ""),
                            "country": deduped[i].get("country", ""),
                            "score": round(score, 1),
                        })
                    merge_into(deduped[i], deduped[i2])
                    merged.add(i2)
                    fuzzy_merge_count += 1

    result = [e for i, e in enumerate(deduped) if i not in merged]
    print(f"  After fuzzy dedup (threshold={FUZZY_THRESHOLD}): {len(result)} ({fuzzy_merge_count} fuzzy merges)")
    return result


def deduplicate(entities, merge_log=None):
    if FUZZY_AVAILABLE:
        return deduplicate_fuzzy(entities, merge_log)
    else:
        result = deduplicate_exact(entities)
        print(f"  After exact dedup: {len(result)}")
        return result


def find_last_snapshot():
    """Find the most recent prior output JSON to diff against."""
    today = date.today().strftime("%Y%m%d")
    snapshots = sorted(glob(os.path.join(OUT_DIR, "prohibited_entities_????????.json")))
    prior = [s for s in snapshots if f"prohibited_entities_{today}.json" not in s]
    return prior[-1] if prior else None


def compute_diff(current_entities, prior_path, compiled_date):
    """Compare current list against prior snapshot."""
    # CWE-73: Validate prior_path is inside expected OUT_DIR before opening
    resolved_prior = os.path.realpath(prior_path)
    expected_out = os.path.realpath(OUT_DIR)
    if not resolved_prior.startswith(expected_out + os.sep):
        print("  WARNING: Prior snapshot path outside expected directory -- skipping diff")
        return []
    try:
        with open(resolved_prior) as f:
            prior = json.load(f)
    except Exception as e:
        print(f"  WARNING: Could not load prior snapshot: {e}")
        return []

    prior_keys = {
        (normalize_name(e.get("entity_name", "")), e.get("country", "").lower()): e
        for e in prior
    }
    current_keys = {
        (normalize_name(e.get("entity_name", "")), e.get("country", "").lower()): e
        for e in current_entities
    }

    changes = []
    for key, e in current_keys.items():
        if key not in prior_keys:
            changes.append({
                "entity_name": e.get("entity_name", ""),
                "country": e.get("country", ""),
                "source_list": e.get("source_list", ""),
                "change_type": "ADDED",
                "compiled_date": compiled_date,
            })

    for key, e in prior_keys.items():
        if key not in current_keys:
            changes.append({
                "entity_name": e.get("entity_name", ""),
                "country": e.get("country", ""),
                "source_list": e.get("source_list", ""),
                "change_type": "REMOVED",
                "compiled_date": compiled_date,
            })

    return changes


def compile_master_list(run_diff=False, allow_partial=False):
    os.makedirs(OUT_DIR, exist_ok=True)
    today = date.today().strftime("%Y%m%d")
    compiled_date = date.today().isoformat()

    print("\n=== Loading raw source files ===")
    all_entities, source_counts, problems = load_all_raw(allow_partial)
    if problems:
        # Mark incomplete builds in the file names so they cannot be mistaken for complete ones.
        today = f"{today}_INCOMPLETE"
    print(f"\nTotal before dedup: {len(all_entities)}")

    print("\n=== Deduplicating ===")
    merge_log = []
    deduped = deduplicate(all_entities, merge_log)
    print(f"Final total:        {len(deduped)}")

    # List every fuzzy merge so a person can check it
    merges_path = os.path.join(OUT_DIR, f"fuzzy_merges_{today}.csv")
    with open(merges_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["kept_name", "kept_source", "merged_name",
                                               "merged_source", "country", "score"])
        writer.writeheader()
        writer.writerows(merge_log)
    print(f"  Fuzzy merges listed in: {merges_path}")

    # Add compiled_date, normalize aka for CSV, add category label
    for e in deduped:
        e["compiled_date"] = compiled_date
        if isinstance(e.get("aka"), list):
            e["aka"] = "; ".join(e["aka"])
        e["list_category_label"] = CATEGORY_LABELS.get(e.get("list_category"), "")

    # Sort: by category, then country, then name
    deduped.sort(key=lambda e: (
        e.get("list_category", 9),
        e.get("country", ""),
        e.get("entity_name", "").lower(),
    ))

    # Write CSV
    csv_path = os.path.join(OUT_DIR, f"prohibited_entities_{today}.csv")
    csv_fields = FIELDS + ["list_category_label"]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=csv_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(deduped)
    print(f"\n→ CSV:  {csv_path}")

    # Write JSON
    json_path = os.path.join(OUT_DIR, f"prohibited_entities_{today}.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(deduped, f, indent=2, ensure_ascii=False)
    print(f"→ JSON: {json_path}")

    # Build summary
    summary_lines = [
        "FCC § 2.902 Prohibited Entities Master List",
        f"Compiled: {compiled_date}",
        f"Fuzzy dedup: {'enabled (rapidfuzz)' if FUZZY_AVAILABLE else 'disabled — install rapidfuzz'}",
        "",
        f"Total entities (deduplicated): {len(deduped)}",
        f"Fuzzy merges: {len(merge_log)} (listed in fuzzy_merges_{today}.csv)",
        "",
        "By source (raw counts before dedup):",
    ]
    if problems:
        summary_lines[4:4] = ["*** INCOMPLETE BUILD (--allow-partial). Missing or empty sources: ***"] + \
            [f"    - {p}" for p in problems] + [""]
    for src, count in sorted(source_counts.items()):
        flag = " *** 0 ENTITIES — FETCH MAY HAVE FAILED ***" if count == 0 else ""
        summary_lines.append(f"  {src}: {count}{flag}")

    # Diff
    diff_path = None
    if run_diff:
        print("\n=== Computing diff against last snapshot ===")
        prior_path = find_last_snapshot()
        if prior_path:
            print(f"  Comparing against: {os.path.basename(prior_path)}")
            changes = compute_diff(deduped, prior_path, compiled_date)
            added = [c for c in changes if c["change_type"] == "ADDED"]
            removed = [c for c in changes if c["change_type"] == "REMOVED"]
            print(f"  Added:   {len(added)}")
            print(f"  Removed: {len(removed)}")

            diff_path = os.path.join(OUT_DIR, f"changes_{today}.csv")
            with open(diff_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=DIFF_FIELDS)
                writer.writeheader()
                writer.writerows(sorted(changes, key=lambda c: (c["change_type"], c["entity_name"])))
            print(f"→ Diff: {diff_path}")

            summary_lines += [
                "",
                f"Changes vs {os.path.basename(prior_path)}:",
                f"  Added:   {len(added)}",
                f"  Removed: {len(removed)}",
                f"  Diff file: changes_{today}.csv",
            ]
        else:
            print("  No prior snapshot found — skipping diff")
            summary_lines.append("\nDiff requested but no prior snapshot found.")

    # Write summary
    summary_path = os.path.join(OUT_DIR, "run_summary.txt")
    with open(summary_path, "w") as f:
        f.write("\n".join(summary_lines))

    print(f"\n=== Run Summary ===")
    print("\n".join(summary_lines))

    return csv_path, json_path, diff_path


if __name__ == "__main__":
    run_diff = "--diff" in sys.argv
    allow_partial = "--allow-partial" in sys.argv
    compile_master_list(run_diff=run_diff, allow_partial=allow_partial)
