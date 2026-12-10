# Wild West Pet Network — Terminal Menu Board

A local, terminal-only menu board. No internet, no scraping, nothing
leaves your machine. In the spirit of the CURIOS terminal menu: pick a
number, get what you need.

## Run it (on your Arch machine, in your terminal)

```zsh
cd ~/Downloads/wild-west-menu
python3 wild-west-menu.py
```

Or make it executable once and run it directly:

```zsh
chmod +x wild-west-menu.py
./wild-west-menu.py
```

You need Python 3 — Arch has it already. No extra packages to install.

## How to use it

1. Export your approved listings from the Review Queue or the Scrape
   Importer as JSON or CSV, and save that file in this same folder as
   `approved.json` (or type its path when the menu asks).
2. Run the menu and pick a number:
   - `1` — list the approved listings, with duplicate and missing-info warnings
   - `2` — show the website code, paste-ready, grouped in order
             (ORIGINAL_ORGS first, then LAND_PARCELS)
   - `3` — save that code to `website-code.txt`
   - `4` — show the Firebase-ready JSON
   - `5` — save it to `firebase-approved.json`
   - `6` — check duplicates against the 72 listings already in the directory
   - `7` — show directory counts by state
   - `0` — exit
3. Paste the rows from `website-code.txt` into the matching array in your
   webpage, in the order shown. Or use `firebase-approved.json` for Firebase.

## Files in this folder

- `wild-west-menu.py` — the menu board itself
- `listings.json` — the 72 listings already in the directory (used only
  for the duplicate check)
- `approved-example.json` — two example rows, already in the directory on
  purpose, so you can see the duplicate warning work. Delete it or replace
  it with your own `approved.json` when you have real approvals.
- `README.md` — this file

## Putting it in your GitHub repo (optional)

```zsh
git clone https://github.com/VeraLynnDeGraw/Wild-West-Pet-Network.git
cd Wild-West-Pet-Network
cp -r ~/Downloads/wild-west-menu ./wild-west-menu
git add wild-west-menu
git commit -m "Add terminal menu board"
git push
```
