#!/usr/bin/env python3
"""
Wild West Pet Network — Terminal Menu Board
===========================================
A local, terminal-only menu board for Vera. No internet, no scraping,
nothing leaves your machine.

What it does:
  Reads your approved listings (JSON or CSV, in the directory's columns —
  the exact shape the Review Queue and the Scrape Importer export),
  checks them against the 72 listings already in the directory,
  and gives you the code, in order, to implement them into your webpage.

Files it uses (all in this same folder):
  listings.json          the 72 listings already in the directory
  approved.json          your approved listings (from the Review Queue /
                         Scrape Importer export) — create it by saving an
                         export here under this name, or point the menu
                         at another file when it asks
  approved-example.json  two example rows (already in the directory, so
                         they show you the duplicate warning on purpose)

Run it:
  python3 wild-west-menu.py
  — or, on Arch, just:  ./wild-west-menu.py   (after: chmod +x wild-west-menu.py)

Menu:
  1  List approved listings ready to implement
  2  Show website code (paste-ready, grouped, in order)
  3  Save website code to website-code.txt
  4  Show Firebase-ready JSON
  5  Save Firebase JSON to firebase-approved.json
  6  Check duplicates against the directory
  7  Show directory counts
  0  Exit
"""

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIRECTORY_FILE = HERE / "listings.json"
APPROVED_FILE = HERE / "approved.json"
EXAMPLE_FILE = HERE / "approved-example.json"

# Which list each row belongs in on the website, by its `type` field.
# The Review Queue / Importer use the same grouping.
GROUP_LABELS = {
    "org": "ORIGINAL_ORGS",
    "land": "LAND_PARCELS",
}
GROUP_ORDER = ["org", "land"]


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        # tolerate {"listings": [...]} style exports too
        for key in ("listings", "approved", "rows", "data"):
            if isinstance(data.get(key), list):
                return data[key]
        return []
    return data if isinstance(data, list) else []


def load_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_file(path):
    path = Path(path)
    if not path.exists():
        return None, f"File not found: {path}"
    try:
        if path.suffix.lower() == ".json":
            return load_json(path), None
        if path.suffix.lower() == ".csv":
            return load_csv(path), None
        return None, "That file is not .json or .csv — please use one of those."
    except Exception as exc:  # keep the menu alive on a bad file
        return None, f"Could not read {path}: {exc}"


def norm(value):
    return " ".join(str(value or "").strip().lower().split())


def is_duplicate(row, directory):
    name, state = norm(row.get("name")), norm(row.get("state"))
    if not name:
        return False
    for existing in directory:
        if norm(existing.get("name")) == name and (
            not state or norm(existing.get("state")) == state
        ):
            return True
    return False


def missing_fields(row):
    missing = []
    for field in ("name", "state", "city", "phone", "sourceUrl"):
        if not str(row.get(field) or "").strip():
            missing.append(field)
    return missing


def js_value(value):
    """One value as JavaScript: numbers stay numbers, the rest are quoted."""
    if value is None or value == "":
        return "''"
    text = str(value).strip()
    if text.replace(".", "", 1).lstrip("-").isdigit():
        return text
    escaped = text.replace("\\", "\\\\").replace("'", "\\'")
    return f"'{escaped}'"


def website_code(rows):
    """Paste-ready rows, grouped by list, in order — ORIGINAL_ORGS first."""
    lines = []
    grouped = {key: [] for key in GROUP_ORDER}
    for row in rows:
        grouped.setdefault(str(row.get("type") or "org"), []).append(row)
    for key in GROUP_ORDER:
        group = grouped.get(key, [])
        if not group:
            continue
        lines.append(f"// --- {GROUP_LABELS.get(key, key)} : {len(group)} new "
                     f"listing(s) — paste inside this array in your webpage ---")
        for row in group:
            fields = [
                "id", "name", "state", "city", "address", "phone",
                "website", "source", "sourceUrl", "services", "deal",
                "acres", "price",
            ]
            parts = []
            for field in fields:
                value = row.get(field)
                if value is None or str(value).strip() == "":
                    continue
                parts.append(f"{field}:{js_value(value)}")
            lines.append("  { " + ", ".join(parts) + " },")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def show_menu():
    print()
    print("  ===============================================")
    print("   WILD WEST PET NETWORK — Terminal Menu Board")
    print("   Local only. Nothing leaves your machine.")
    print("  ===============================================")
    print("   1  List approved listings ready to implement")
    print("   2  Show website code (paste-ready, in order)")
    print("   3  Save website code to website-code.txt")
    print("   4  Show Firebase-ready JSON")
    print("   5  Save Firebase JSON to firebase-approved.json")
    print("   6  Check duplicates against the directory")
    print("   7  Show directory counts")
    print("   0  Exit")
    print("  -----------------------------------------------")


def pick_approved_file(directory):
    """Find the approved file, or ask Vera where it is."""
    for candidate in (APPROVED_FILE, EXAMPLE_FILE):
        if candidate.exists():
            rows, err = load_file(candidate)
            if err:
                print(f"  !! {err}")
                continue
            print(f"  Loaded {len(rows)} listing(s) from {candidate.name}")
            return rows
    print("  No approved.json found in this folder yet.")
    print("  Save a Review Queue / Importer export here as approved.json,")
    print("  or type the path to a .json or .csv file (or press Enter to go back).")
    choice = input("  File path: ").strip()
    if not choice:
        return None
    rows, err = load_file(Path(choice).expanduser())
    if err:
        print(f"  !! {err}")
        return None
    print(f"  Loaded {len(rows)} listing(s) from {choice}")
    return rows


def main():
    directory, err = load_file(DIRECTORY_FILE)
    if err or directory is None:
        print(f"Could not load the directory ({DIRECTORY_FILE}): {err}")
        print("The menu needs listings.json in this same folder.")
        sys.exit(1)
    print(f"\n  Directory loaded: {len(directory)} listings already on the website.")

    approved = None
    while True:
        show_menu()
        choice = input("  Choose a number: ").strip()
        if choice == "0":
            print("  Bye — see you out on the range. :)")
            break
        if choice == "7":
            from collections import Counter
            print(f"\n  Directory: {len(directory)} listings")
            for state, count in sorted(Counter(r.get("state", "?") for r in directory).items()):
                print(f"    {state}: {count}")
            continue
        if choice in ("1", "2", "3", "4", "5", "6"):
            if approved is None:
                approved = pick_approved_file(directory)
                if approved is None:
                    continue
            if choice == "1":
                print(f"\n  Approved listings ({len(approved)}):")
                for row in approved:
                    dup = " [DUPLICATE — already in directory]" if is_duplicate(row, directory) else ""
                    miss = missing_fields(row)
                    warn = f" [missing: {', '.join(miss)}]" if miss else ""
                    print(f"    - {row.get('name','(no name)')} — "
                          f"{row.get('city','')}, {row.get('state','')}{dup}{warn}")
            elif choice == "2":
                print()
                print(website_code(approved))
            elif choice == "3":
                out = HERE / "website-code.txt"
                out.write_text(website_code(approved), encoding="utf-8")
                print(f"\n  Saved website code to {out.name} ({out.stat().st_size} bytes).")
                print("  Paste those rows into the matching array in your webpage,")
                print("  in the order shown — ORIGINAL_ORGS first, then LAND_PARCELS.")
            elif choice == "4":
                print()
                print(json.dumps(approved, indent=2))
            elif choice == "5":
                out = HERE / "firebase-approved.json"
                out.write_text(json.dumps(approved, indent=2), encoding="utf-8")
                print(f"\n  Saved Firebase JSON to {out.name} ({out.stat().st_size} bytes).")
            elif choice == "6":
                print("\n  Duplicate check against the directory:")
                found = False
                for row in approved:
                    if is_duplicate(row, directory):
                        print(f"    DUPLICATE: {row.get('name')} — {row.get('state')}")
                        found = True
                if not found:
                    print("    No duplicates — every approved listing is new.")
            continue
        print("  That's not on the menu — try a number from 0 to 7.")


if __name__ == "__main__":
    main()
