# FCC Prohibited Entities Consolidation Scripts

This repository contains the scripts used to compile a consolidated list of entities prohibited under **47 CFR § 2.902** of the Commission's rules. The output supports the equipment authorization integrity measures adopted in the Second Report and Order in ET Docket No. 24-136 (the Second EA Integrity R&O), which directed the Office of Engineering and Technology (OET) to publish a consolidated prohibited entities list for public use.

The consolidated list itself is published at [fcc.gov/engineering-technology/prohibited-entities-list](https://www.fcc.gov/engineering-technology/prohibited-entities-list). See the public notice, [DA-26-962](https://docs.fcc.gov/public/attachments/DA-26-962A1.pdf), for background on the underlying rulemaking and the reason this list was created.

## What this does

Section 2.902 defines a "Prohibited Entity" by reference to lists housed with multiple different agencies. Per the public notice linked above, multiple commenters reported challenges identifying whether an entity is prohibited because of this. These scripts fetch each source list below, normalize them into a common schema, deduplicate overlapping entries, and compile a single dated CSV and JSON output.

### Source lists

| # | List | Authority | Script |
|---|------|-----------|--------|
| 1 | FCC Covered List | 47 CFR § 1.50002 | `fetch_covered_list.py` |
| 2 | BIS Entity List | 15 CFR Part 744, Supp. 4 | `fetch_bis_entity_list.py` |
| 3 | BIS Military End-User (MEU) List | 15 CFR Part 744, Supp. 7 | `fetch_bis_entity_list.py` |
| 4 | DHS UFLPA Entity List | 19 U.S.C. § 4681 | `fetch_uflpa.py` |
| 5 | NDAA FY2023 § 5949 | Pub. L. 117-263 | `fetch_ndaa_lists.py` |
| 6 | NDAA FY2021 § 1260H | Pub. L. 116-283 | `fetch_ndaa_lists.py` |
| 7 | Treasury NS-CMIC List | 31 CFR Part 586 | `fetch_treasury_ns_cmic.py` |
| 8 | Foreign Adversaries | 15 CFR § 791.4 | `fetch_foreign_adversaries.py` |

`fetch_federal_register.py` is also included as a supplemental script that queries the Federal Register API for Commerce and Defense notices citing §§ 1260H and 5949. Its output, `output/raw/federal_register_ndaa.json`, is a set of leads for manual review. It is not a confirmed source list, and `compile_master_list.py` never includes it in the master list.

### Scope note

These scripts compile the *named* entities on each source list. They do not perform affiliate or subsidiary screening under the 10 percent ownership and control test in § 2.902's definition of "owned by, controlled by, or subject to the direction of." Identifying affiliates and subsidiaries requires a separate screening workflow against a corporate ownership database and is outside the scope of this repository.

## Usage

Download the complete repository, including the `references` folder. Several scripts depend on the reviewed reference files in that folder.

Install dependencies:

```bash
pip install requests beautifulsoup4 lxml rapidfuzz
```

Run each fetcher, then compile the master list:

```bash
cd scripts

python fetch_covered_list.py
python fetch_bis_entity_list.py
python fetch_uflpa.py
python fetch_ndaa_lists.py
python fetch_federal_register.py
python fetch_treasury_ns_cmic.py
python fetch_foreign_adversaries.py

python compile_master_list.py
```

Each fetcher writes a normalized JSON file to `output/raw/`. `compile_master_list.py` reads the eight source files listed above, deduplicates by normalized entity name and country, and writes:

- `output/prohibited_entities_YYYYMMDD.csv`
- `output/prohibited_entities_YYYYMMDD.json`
- `output/fuzzy_merges_YYYYMMDD.csv` (every near-match merge, for review)
- `output/run_summary.txt`

### Safeguards against incomplete lists

- A fetcher never writes an empty list. If a source cannot be read and no reviewed reference file is available, the script stops with an error and leaves any earlier output file unchanged.
- `compile_master_list.py` requires all eight source files. If any is missing or empty, it stops without writing a master list. To build an incomplete list on purpose, run `python compile_master_list.py --allow-partial`. The output file names then end in `_INCOMPLETE` and the run summary lists what is missing.

### Duplicate matching

Exact duplicates (same normalized name and country) are merged first. A near-match is merged only when the two records come from different source lists, contain the same numbers, and use the same words apart from an acronym in parentheses or a small spelling difference. These checks keep distinct designations separate, such as numbered research institutes or a parent company and its regional subsidiaries. When records are merged, the other spelling is kept as an alias. Every near-match merge is listed in `output/fuzzy_merges_YYYYMMDD.csv`.

### Tests

From the top folder of the repository, run:

```bash
python -m unittest discover -s tests
```

The tests make no network requests and do not change `output/`. They confirm that a fresh download can produce the Covered List, UFLPA, NDAA, and Treasury NS-CMIC files without network access, that failures stop the run instead of producing empty lists, and that distinct designations are not merged.

### Output schema

`entity_name | aka | country | source_list | list_category | date_added | federal_register_cite | notes | compiled_date`

Country values are two-letter codes (for example, `CN`) where the source provides a country.

## Reference files

Some sources cannot be read reliably by a script, so this repository includes reviewed reference files in `references/`. Each file records the date of the list it reflects (`as_of`), the date it was checked (`verified_on`), and the expected number of records. A script stops if the record count does not match.

| File | Used by | How it is used | Current as of |
|------|---------|----------------|---------------|
| `covered_list_snapshot.json` | `fetch_covered_list.py` | Source of the Covered List. The FCC web page does not reliably respond to automated requests, so the script checks the live page only when it can be reached and reports any difference. | Covered List dated November 18, 2026 |
| `ndaa_fallback.json` | `fetch_ndaa_lists.py` | Source of both NDAA lists. § 5949 names three companies in the statute. The § 1260H list is published by the Department of Defense (DoD) in the Federal Register, not in the statute. | DoD notice of June 10, 2026 (91 FR 35189), less WuXi AppTec Co., Ltd., removed November 10, 2026 (91 FR 72536) |
| `uflpa_snapshot.json` | `fetch_uflpa.py` | Backup. The script reads dhs.gov and reports any difference from the snapshot. It uses the snapshot if the page cannot be read or returns too few records. | DHS notice of October 29, 2026 (91 FR 68159) |
| `treasury_ns_cmic_snapshot.json` | `fetch_treasury_ns_cmic.py` | Backup. The script reads the Treasury NS-CMIC records in the Consolidated Screening List (data.trade.gov) and reports any difference. It uses the snapshot if that data cannot be read or returns too few records. | NS-CMIC List last updated December 16, 2021; checked November 20, 2026 |

### Updating a reference file

1. Confirm the change against the official source listed in `references/source_urls.md`.
2. Edit the `entities` list in the reference file.
3. Update `as_of`, `verified_on`, and `expected_count` (for `ndaa_fallback.json`, update the notes and citation fields of the affected records).
4. Run the tests and the fetcher for that list.

## Known limitations

- **Reference files must be kept current.** The Covered List and NDAA lists come from reviewed reference files, so they change only when someone updates those files after the FCC or DoD amends a list. The UFLPA and Treasury NS-CMIC scripts report when the live data differs from their reference files.
- **Federal Register extraction** uses regex against notice text and should be treated as leads to verify, not confirmed entries.

Given these limitations, users are responsible for verifying the accuracy of any output produced by these scripts against the original source list published by the responsible agency. This repository is not the authoritative FCC list. The authoritative, regularly updated consolidated list is maintained at [fcc.gov/engineering-technology/prohibited-entities-list](https://www.fcc.gov/engineering-technology/prohibited-entities-list).

## Source list references

Direct links to each source list are maintained in `references/source_urls.md`.

## Contact

As listed in the public notice, DA-26-962:

For further information, contact Erika Heeren-Moon, Fellow, Project CYPHER (Cybersecurity and Privacy Harnessing Engineering & Research), Office of Engineering and Technology, by email at erika.heeren@fcc.gov, with a copy to OET-NatSec@fcc.gov, or by phone at (202) 418-7552.
