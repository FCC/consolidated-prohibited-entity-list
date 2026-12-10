"""
patch_treasury_ns_cmic.py
Kept for anyone who used it before. The NS-CMIC backup data now lives in one
place, references/treasury_ns_cmic_snapshot.json, and this script simply runs
fetch_treasury_ns_cmic.py, which uses the live Consolidated Screening List
when available and the snapshot otherwise.

Usage (from the scripts folder):
    python patch_treasury_ns_cmic.py
"""

import fetch_treasury_ns_cmic

if __name__ == "__main__":
    fetch_treasury_ns_cmic.fetch()
    print("Now run: python compile_master_list.py")
