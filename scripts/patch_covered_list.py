"""
patch_covered_list.py
Kept for anyone who used it before. The Covered List data now lives in one
place, references/covered_list_snapshot.json, and this script simply runs
fetch_covered_list.py so the two can never disagree.

To change the Covered List, edit references/covered_list_snapshot.json.

Usage (from the scripts folder):
    python patch_covered_list.py
"""

import fetch_covered_list

if __name__ == "__main__":
    fetch_covered_list.fetch()
    print("Now run: python compile_master_list.py")
