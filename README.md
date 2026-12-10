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

`fetch_federal_register.py` is also included as a supplemental script that queries the Federal Register API for Commerce and Defense notices citing §§ 1260H and 5949. Its output is a set of leads for manual review, not a confirmed source list.

### Scope note

These scripts compile the *named* entities on each source list. They do not perform affiliate or subsidiary screening under the 10 percent ownership and control test in § 2.902's definition of "owned by, controlled by, or subject to the direction of." Identifying affiliates and subsidiaries requires a separate screening workflow against a corporate ownership database and is outside the scope of this repository.

## Usage

Install dependencies:

```bash
pip install requests beautifulsoup4 pandas pdfplumber lxml rapidfuzz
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

Each fetcher writes a normalized JSON file to `output/raw/`. `compile_master_list.py` reads everything in `output/raw/`, deduplicates by normalized entity name and country using fuzzy matching, and writes:

- `output/prohibited_entities_YYYYMMDD.csv`
- `output/prohibited_entities_YYYYMMDD.json`
- `output/fuzzy_merges_YYYYMMDD.csv`
- `output/run_summary.txt`

Fuzzy matching merges entries whose normalized names are near-identical within the same country. A merge removes the second name from the output, so every fuzzy merge is logged to `fuzzy_merges_YYYYMMDD.csv` (kept name, merged name, country, score, and the source lists of each). Review this file after each run to confirm that no distinct entity was merged away.

If any file in `output/raw/` contains zero entities or cannot be loaded, `compile_master_list.py` lists the affected files and exits with a non-zero status without writing any output. This prevents a failed fetch from silently dropping a whole source list from the consolidated output. To compile anyway, pass `--allow-empty`:

```bash
python compile_master_list.py --allow-empty
```

The empty or unreadable sources are then recorded at the top of `output/run_summary.txt`.

### Output schema

`entity_name | aka | country | source_list | list_category | date_added | federal_register_cite | notes | compiled_date`

## Known limitations

- **FCC Covered List** is served in a way that resists reliable scraping. When the live fetch returns nothing, `fetch_covered_list.py` falls back to a hardcoded list embedded in the script. That fallback requires manual review and update whenever the FCC amends the Covered List. See the comments in `fetch_covered_list.py` for the last verification date.
- **Treasury NS-CMIC List** is fetched from an XML endpoint that appears to be retired, then scraped from the Treasury web page if the XML fetch fails. The page scrape is a heuristic and can return text that is not a company name, so check `output/raw/treasury_ns_cmic.json` before compiling. `fetch_treasury_ns_cmic.py` has no embedded fallback: if both attempts return nothing it writes an empty file, and `compile_master_list.py` will then stop unless `--allow-empty` is passed.
- **Manual patch scripts.** Two scripts write a manually maintained snapshot in place of a live fetch. Each one overwrites the corresponding file in `output/raw/`:
  - `patch_covered_list.py` writes `covered_list.json` from Covered List entries copied by hand from the FCC page.
  - `patch_treasury_ns_cmic.py` writes `treasury_ns_cmic.json` from a hardcoded list of names. Its own comments say to run it if `fetch_treasury_ns_cmic.py` returns fewer than 30 entities.

  These snapshots are maintained separately from the fetch scripts and can be out of date. Check them against the agency's own page before relying on them.
- **NDAA §§ 5949 and 1260H** are not parsed from the statutory text. `fetch_ndaa_lists.py` reads both lists from a manually curated file, `references/ndaa_fallback.json`. **That file is not included in this repository.** Without it, both NDAA files are written empty, and `compile_master_list.py` will stop unless `--allow-empty` is passed, in which case the consolidated output omits both NDAA lists.
- **Federal Register extraction** uses regex against notice text and should be treated as leads to verify, not confirmed entries. Its output is written to `output/raw/` and is therefore read by `compile_master_list.py` along with the source lists. A run that finds no candidate entries writes an empty file.

Given these limitations, users are responsible for verifying the accuracy of any output produced by these scripts against the original source list published by the responsible agency. This repository is not the authoritative FCC list. The authoritative, regularly updated consolidated list is maintained at [fcc.gov/engineering-technology/prohibited-entities-list](https://www.fcc.gov/engineering-technology/prohibited-entities-list).

## Source list references

Direct links to each source list are maintained in `references/source_urls.md`.

## Contact

As listed in the public notice, DA-26-962:

For further information, contact Erika Heeren-Moon, Fellow, Project CYPHER (Cybersecurity and Privacy Harnessing Engineering & Research), Office of Engineering and Technology, by email at erika.heeren@fcc.gov, with a copy to OET-NatSec@fcc.gov, or by phone at (202) 418-7552.
