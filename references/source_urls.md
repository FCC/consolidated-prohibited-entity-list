# Source list URLs

These are the URLs the scripts in `scripts/` fetch from, plus the two FCC references cited in the README. Every URL here is taken from the scripts or the README; none has been added from another source. Always verify output against the list published by the responsible agency.

| # | List | URL | Used by |
|---|------|-----|---------|
| 1 | FCC Covered List | https://www.fcc.gov/supplychain/coveredlist | `fetch_covered_list.py` |
| 2, 3 | BIS Entity List and Military End-User List (via the Consolidated Screening List bulk download) | https://data.trade.gov/downloadable_consolidated_screening_list/v1/consolidated.json | `fetch_bis_entity_list.py` |
| 4 | DHS UFLPA Entity List | https://www.dhs.gov/uflpa-entity-list | `fetch_uflpa.py` |
| 5 | NDAA FY2023 § 5949 (Pub. L. 117-263, statutory text) | https://www.govinfo.gov/content/pkg/PLAW-117publ263/pdf/PLAW-117publ263.pdf <br> https://www.congress.gov/117/plaws/publ263/PLAW-117publ263.pdf | `fetch_ndaa_lists.py` |
| 6 | NDAA FY2021 § 1260H (Pub. L. 116-283, statutory text) | https://www.govinfo.gov/content/pkg/PLAW-116publ283/pdf/PLAW-116publ283.pdf <br> https://www.congress.gov/116/plaws/publ283/PLAW-116publ283.pdf | `fetch_ndaa_lists.py` |
| 7 | Treasury NS-CMIC List | https://www.treasury.gov/ofac/downloads/nscmic.xml <br> https://home.treasury.gov/policy-issues/financial-sanctions/consolidated-sanctions-list/non-sdn-chinese-military-industrial-complex-companies-list-ns-cmic-list | `fetch_treasury_ns_cmic.py` |
| 8 | Foreign Adversaries (15 CFR § 791.4) | https://www.ecfr.gov/current/title-15/subtitle-B/chapter-VII/subchapter-C/part-791/section-791.4 | `fetch_foreign_adversaries.py` |
| - | Federal Register API (supplemental leads) | https://www.federalregister.gov/api/v1/documents.json | `fetch_federal_register.py` |

## Notes

- **NDAA §§ 5949 and 1260H:** the URLs above are the statutory text only. `fetch_ndaa_lists.py` does not parse them; it reads company names from `references/ndaa_fallback.json`, which is not included in this repository. The § 1260H list of Chinese military companies is published separately by the Department of Defense, and the scripts contain no URL for it.
- **Treasury NS-CMIC:** the XML address is the one the script tries first, and it appears to be retired. The second address is the Treasury web page the script then scrapes.

## FCC references

- Consolidated prohibited entities list (authoritative): https://www.fcc.gov/engineering-technology/prohibited-entities-list
- Public notice DA-26-962: https://docs.fcc.gov/public/attachments/DA-26-962A1.pdf
