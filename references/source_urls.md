# Source URLs: 47 CFR § 2.902 Prohibited Entities Lists

Last verified: 2026-11-20

---

## 1. FCC Covered List (§ 1.50002)
- **Page**: https://www.fcc.gov/supplychain/coveredlist
- **Format**: HTML page
- **Update cadence**: Irregular; FCC docket-driven
- **Reference file**: references/covered_list_snapshot.json (Covered List dated November 18, 2026)

## 2. BIS Entity List (15 CFR Part 744, Supp. 4)
- **Page**: https://www.bis.doc.gov/index.php/policy-guidance/lists-of-parties-of-concern/entity-list
- **Data used by the script**: Consolidated Screening List download, https://data.trade.gov/downloadable_consolidated_screening_list/v1/consolidated.json
- **Update cadence**: Weekly to monthly

## 3. BIS Military End-User (MEU) List (15 CFR Part 744, Supp. 7)
- **Page**: https://www.bis.doc.gov/index.php/policy-guidance/lists-of-parties-of-concern/military-end-user-meu-list
- **Data used by the script**: Consolidated Screening List download (same as above)
- **Update cadence**: Irregular

## 4. DHS UFLPA Entity List (19 U.S.C. § 4681)
- **Primary**: https://www.dhs.gov/uflpa-entity-list
- **Latest Federal Register notice**: 91 FR 68159 (October 29, 2026), https://www.federalregister.gov/documents/2026/10/29/2026-22094/notice-regarding-the-uyghur-forced-labor-prevention-act-entity-list
- **Update cadence**: Additions at any time, published in the Federal Register
- **Reference file**: references/uflpa_snapshot.json

## 5. NDAA FY2023 § 5949 (Pub. L. 117-263)
- **GovInfo**: https://www.govinfo.gov/content/pkg/PLAW-117publ263/pdf/PLAW-117publ263.pdf
- **Format**: Statutory text (search for "section 5949")
- **Update cadence**: Static (requires new legislation to change)
- **Reference file**: references/ndaa_fallback.json

## 6. NDAA FY2021 § 1260H (Pub. L. 116-283)
- **Statute**: https://www.govinfo.gov/content/pkg/PLAW-116publ283/pdf/PLAW-116publ283.pdf (directs DoD to publish the list; the list is not in the statute)
- **Latest DoD list**: 91 FR 35189 (June 10, 2026), https://www.federalregister.gov/documents/2026/06/10/2026-11571/notice-of-availability-of-designation-of-chinese-military-companies
- **Removal since then**: WuXi AppTec Co., Ltd., 91 FR 72536 (November 10, 2026), https://www.federalregister.gov/documents/2026/11/10/2026-22840/notice-of-removal-of-designated-chinese-military-company
- **Update cadence**: Annual list updates plus individual additions and removals
- **Reference file**: references/ndaa_fallback.json

## 7. Treasury NS-CMIC List (31 CFR Part 586)
- **Primary**: https://ofac.treasury.gov/other-ofac-sanctions-lists (NS-CMIC section; last updated December 16, 2021)
- **Official PDF**: https://www.treasury.gov/ofac/downloads/ccmc/nscmiclist.pdf
- **Data used by the script**: Consolidated Screening List download (records whose source is the NS-CMIC List)
- **Note**: The former XML address, https://www.treasury.gov/ofac/downloads/nscmic.xml, returns "404 Not Found".
- **Update cadence**: Irregular; executive order driven
- **Reference file**: references/treasury_ns_cmic_snapshot.json

## 8. Foreign Adversaries (15 CFR § 791.4)
- **eCFR**: https://www.ecfr.gov/current/title-15/subtitle-B/chapter-VII/subchapter-C/part-791/section-791.4
- **Format**: HTML (short list of countries and regimes)
- **Update cadence**: Rare; requires Commerce rulemaking

---

## Consolidated Screening List (CSL)
BIS, the Office of Foreign Assets Control (OFAC), and the State Department publish a unified CSL that overlaps with several lists above:
- **Download (used by the scripts)**: https://data.trade.gov/downloadable_consolidated_screening_list/v1/consolidated.json
- **Search tool**: https://www.trade.gov/consolidated-screening-list
