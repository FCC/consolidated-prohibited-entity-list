"""
fetch_covered_list.py
Fetches the FCC Covered List (47 CFR § 1.50002) from fcc.gov.

The FCC Covered List page is rendered client-side via JavaScript, so a plain
requests + BeautifulSoup HTML fetch returns a near-empty shell with no entities.

Fetch strategy (tried in order):
  1. FCC JSON/API endpoint — the FCC site fetches the list data from an internal
     endpoint; we attempt to hit it directly.
  2. Static HTML parse with a longer wait + pre-rendered page heuristics.
  3. HARDCODED FALLBACK — the Covered List is short (17 rows as of 2026-12) and
     changes by FCC public notice. The hardcoded list should be manually updated
     whenever the FCC adds, removes, or rewords an entry. The comment above the
     list records the date it was last checked against the primary source.

IMPORTANT — Two sections on the FCC page:
  1. The Covered List  — prohibited under § 2.902  ← OUTPUT this
  2. Conditional Approvals — entities EXEMPTED from the Covered List ← EXCLUDE these

Outputs: output/raw/covered_list.json
"""

import json
import os
import re
import requests
from bs4 import BeautifulSoup

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "output", "raw")
FCC_PAGE_URL = "https://www.fcc.gov/supplychain/coveredlist"

# Known API endpoints the FCC SPA may call for the covered list data.
# These were identified by inspecting network requests on the FCC supply chain page.
FCC_API_CANDIDATES = [
    "https://www.fcc.gov/supplychain/coveredlist/json",
    "https://www.fcc.gov/supplychain/covered-list.json",
    "https://www.fcc.gov/sites/default/files/supplychain/coveredlist.json",
]

# ---------------------------------------------------------------------------
# HARDCODED FALLBACK — update this list whenever the FCC amends the Covered List.
# Source: the "Covered List" tab of https://www.fcc.gov/supplychain/coveredlist
# Last manually verified: 2026-12-09 against that page (page dated December 2, 2026).
#
# - entity_name is the producer or provider named in each row, or the equipment
#   category where the row names none. "notes" carries the row's text from the
#   page, without footnote marks, so the scope of each entry is preserved.
# - Pacific Networks Corp and ComNet (USA) LLC share one row on the page and are
#   recorded here as two entities.
# - date_added is the page's "Date of Inclusion on Covered List".
# - federal_register_cite is None throughout: that tab shows no cites.
# - country: the page states no country for any row. "China" is retained only
#   where this fallback already recorded it; rows added since are left blank.
# - The page says listed producers and providers include their subsidiaries and
#   affiliates, and that Conditional Approvals affect the scope of the list.
# ---------------------------------------------------------------------------
HARDCODED_COVERED_LIST = [
    {
        "entity_name": "Huawei Technologies Company",
        "aka": [],
        "country": "China",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2021-03-12",
        "federal_register_cite": None,
        "notes": "Telecommunications equipment produced by Huawei Technologies Company, including telecommunications or video surveillance services provided by such entity or using such equipment. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "ZTE Corporation",
        "aka": [],
        "country": "China",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2021-03-12",
        "federal_register_cite": None,
        "notes": "Telecommunications equipment produced by ZTE Corporation, including telecommunications or video surveillance services provided by such entity or using such equipment. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "Hytera Communications Corporation",
        "aka": [],
        "country": "China",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2021-03-12",
        "federal_register_cite": None,
        "notes": "Video surveillance and telecommunications equipment produced by Hytera Communications Corporation, to the extent it is used for the purpose of public safety, security of government facilities, physical security surveillance of critical infrastructure, and other national security purposes, including telecommunications or video surveillance services provided by such entity or using such equipment. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "Hangzhou Hikvision Digital Technology Company",
        "aka": [],
        "country": "China",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2021-03-12",
        "federal_register_cite": None,
        "notes": "Video surveillance and telecommunications equipment produced by Hangzhou Hikvision Digital Technology Company, to the extent it is used for the purpose of public safety, security of government facilities, physical security surveillance of critical infrastructure, and other national security purposes, including telecommunications or video surveillance services provided by such entity or using such equipment. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "Dahua Technology Company",
        "aka": [],
        "country": "China",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2021-03-12",
        "federal_register_cite": None,
        "notes": "Video surveillance and telecommunications equipment produced by Dahua Technology Company, to the extent it is used for the purpose of public safety, security of government facilities, physical security surveillance of critical infrastructure, and other national security purposes, including telecommunications or video surveillance services provided by such entity or using such equipment. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "AO Kaspersky Lab",
        "aka": [],
        "country": "",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2022-03-25",
        "federal_register_cite": None,
        "notes": "Information security products, solutions, and services supplied, directly or indirectly, by AO Kaspersky Lab or any of its predecessors, successors, parents, subsidiaries, or affiliates. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "China Mobile International USA Inc.",
        "aka": [],
        "country": "",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2022-03-25",
        "federal_register_cite": None,
        "notes": "International telecommunications services provided by China Mobile International USA Inc. subject to section 214 of the Communications Act of 1934. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "China Telecom (Americas) Corp.",
        "aka": [],
        "country": "",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2022-03-25",
        "federal_register_cite": None,
        "notes": "Telecommunications services provided by China Telecom (Americas) Corp. subject to section 214 of the Communications Act of 1934. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "Pacific Networks Corp",
        "aka": [],
        "country": "China",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2022-09-20",
        "federal_register_cite": None,
        "notes": "International telecommunications services provided by Pacific Networks Corp and its wholly-owned subsidiary ComNet (USA) LLC subject to section 214 of the Communications Act of 1934. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "ComNet (USA) LLC",
        "aka": [],
        "country": "",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2022-09-20",
        "federal_register_cite": None,
        "notes": "International telecommunications services provided by Pacific Networks Corp and its wholly-owned subsidiary ComNet (USA) LLC subject to section 214 of the Communications Act of 1934. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "China Unicom (Americas) Operations Limited",
        "aka": [],
        "country": "",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2022-09-20",
        "federal_register_cite": None,
        "notes": "International telecommunications services provided by China Unicom (Americas) Operations Limited subject to section 214 of the Communications Act of 1934. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "Kaspersky Lab, Inc.",
        "aka": [],
        "country": "",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2024-07-23",
        "federal_register_cite": None,
        "notes": "Cybersecurity and anti-virus software produced or provided by Kaspersky Lab, Inc. or any of its successors and assignees. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "Uncrewed aircraft systems (UAS) and UAS critical components produced in a foreign country",
        "aka": [],
        "country": "",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2025-12-22",
        "federal_register_cite": None,
        "notes": "Uncrewed aircraft systems (UAS) and UAS critical components produced in a foreign country, except: (a) UAS and UAS critical components included on the Defense Contract Management Agency's (DCMA's) Blue UAS Cleared List, until January 1, 2028; (b) UAS and UAS critical components that qualify as \"domestic end products\" under the Buy American Standard, 48 CFR 25.101(a), until January 1, 2028; (c) devices which have been granted a Conditional Approval by DoW or DHS; and (d) foreign-produced \"Toy Drones,\" as defined in the National Security Determination, and \"Toy Drones that contain foreign-produced components.\" All communications and video surveillance equipment and services listed in Section 1709(a)(1) of the FY25 National Defense Authorization Act (Pub. L. 118-159). [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "Routers produced in a foreign country",
        "aka": [],
        "country": "",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2026-03-23",
        "federal_register_cite": None,
        "notes": "Routers produced in a foreign country, except routers which have been granted a Conditional Approval by DoW or DHS. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "Digitalsystem Technology Inc.",
        "aka": [],
        "country": "",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2026-07-07",
        "federal_register_cite": None,
        "notes": "International telecommunications services provided by Digitalsystem Technology Inc., subject to section 214 of the Communications Act of 1934. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "Foreign-produced advanced robotic devices",
        "aka": [],
        "country": "",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2026-07-28",
        "federal_register_cite": None,
        "notes": "Foreign-produced advanced robotic devices, except advanced robotic devices which have been granted a Conditional Approval by DoW. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "Foreign-produced power inverters",
        "aka": [],
        "country": "",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2026-07-28",
        "federal_register_cite": None,
        "notes": "Foreign-produced power inverters, except power inverters which have been granted a Conditional Approval by DoW or DHS. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
    {
        "entity_name": "RETN US LLC",
        "aka": [],
        "country": "",
        "source_list": "FCC Covered List",
        "list_category": 1,
        "date_added": "2026-12-02",
        "federal_register_cite": None,
        "notes": "Certain communications services provided by RETN US LLC, specifically: (a) internet connectivity services using long- and short-haul network infrastructure, including internet protocol (IP) transit, peering, remote internet exchange (IX) access, and border gateway protocol (BGP) routing services; (b) private network services involving hardware and software integral to core networking systems, including point-to-point connectivity and ethernet private networking service (c) cloud-based, distributed computing, or data center interconnection services, including colocation; and (d) Distributed Denial of Service mitigation services, including network and IP traffic filtering and monitoring services. [FCC Covered List — hardcoded fallback; verify at fcc.gov/supplychain/coveredlist]",
        "conditional_approval": False,
    },
]

CONDITIONAL_APPROVAL_MARKERS = [
    "conditional approval",
    "conditional-approval",
    "conditionally approved",
    "exempted from the covered list",
    "exempt from the covered list",
    "granted a conditional approval",
]


def try_api_endpoints(session):
    """Try known FCC API endpoints that may return structured JSON."""
    for url in FCC_API_CANDIDATES:
        try:
            r = session.get(url, timeout=30)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("application/json"):
                data = r.json()
                # Expect a list of dicts or a wrapper with an entities/items key
                if isinstance(data, list):
                    return data
                for key in ("entities", "items", "data", "results"):
                    if key in data and isinstance(data[key], list):
                        return data[key]
        except Exception:
            pass
    return None


def parse_html_page(html):
    """
    Attempt table/list parse from the FCC page HTML.
    Returns (entities, found_conditional_section).
    This works if the page is server-rendered; returns empty list if JS-rendered.
    """
    soup = BeautifulSoup(html, "lxml")
    entities = []
    in_conditional_section = False

    for tag in soup.find_all(True):
        if tag.name in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "div"):
            tag_id = (tag.get("id") or "").lower()
            tag_text = tag.get_text(" ", strip=True).lower()
            if any(m in tag_id or m in tag_text for m in CONDITIONAL_APPROVAL_MARKERS):
                in_conditional_section = True
                break

        if not in_conditional_section and tag.name == "table":
            rows = tag.find_all("tr")
            for row in rows[1:]:
                cells = [c.get_text(strip=True) for c in row.find_all(["td", "th"])]
                if not cells or not cells[0]:
                    continue
                entities.append({
                    "entity_name": cells[0].strip(),
                    "aka": [],
                    "country": cells[1].strip() if len(cells) > 1 else "",
                    "source_list": "FCC Covered List",
                    "list_category": 1,
                    "date_added": cells[2].strip() if len(cells) > 2 else None,
                    "federal_register_cite": cells[3].strip() if len(cells) > 3 else None,
                    "notes": cells[4].strip() if len(cells) > 4 else "",
                    "conditional_approval": False,
                })

    return entities, in_conditional_section


def fetch():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, "covered_list.json")
    entities = []
    source_used = None

    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0"})

    # 1. Try known JSON API endpoints
    print("[covered_list] Trying FCC JSON API endpoints...")
    api_data = try_api_endpoints(session)
    if api_data:
        # Normalise whatever structure came back into our schema
        for item in api_data:
            if isinstance(item, dict) and item.get("entity_name"):
                item.setdefault("source_list", "FCC Covered List")
                item.setdefault("list_category", 1)
                item.setdefault("conditional_approval", False)
                entities.append(item)
        if entities:
            source_used = "FCC JSON API"
            print(f"[covered_list] {len(entities)} entities from API")

    # 2. HTML parse
    if not entities:
        print(f"[covered_list] Fetching HTML page: {FCC_PAGE_URL}")
        try:
            r = session.get(FCC_PAGE_URL, timeout=60)
            r.raise_for_status()
            entities, found_conditional = parse_html_page(r.text)
            if entities:
                source_used = "FCC HTML page"
                print(f"[covered_list] {len(entities)} entities from HTML parse")
                if not found_conditional:
                    print("[covered_list] WARNING: Conditional Approvals section not detected — "
                          "page may be JS-rendered or structure changed. Using hardcoded fallback.")
                    entities = []
        except Exception as e:
            print(f"[covered_list] HTML fetch error: {e}")

    # 3. Hardcoded fallback
    if not entities:
        print("[covered_list] Using hardcoded fallback list (FCC page is JS-rendered or unreachable).")
        print("[covered_list] IMPORTANT: Manually verify this list against "
              "https://www.fcc.gov/supplychain/coveredlist before relying on it.")
        entities = HARDCODED_COVERED_LIST
        source_used = "hardcoded fallback"

    with open(out_path, "w") as f:
        json.dump(entities, f, indent=2)

    print(f"[covered_list] {len(entities)} prohibited entities → {out_path} (source: {source_used})")
    return entities


if __name__ == "__main__":
    fetch()
