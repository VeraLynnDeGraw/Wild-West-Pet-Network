# Wild West Pet Network — Generalized Polite Web Scraper

A config-driven scraper that finds new pet-resource listings for the
Wild West Pet Network directory. Local only, polite only, and it never
invents listings: every row in the output is something a page actually
returned. Anything a site refused, or that was already in the directory,
is reported — not hidden.

## What you get

| File | What it is |
|---|---|
| `scrape.py` | The scraper itself (Python 3, standard library first) |
| `sites.json` | The list of sites to scrape — edit this to add a site |
| `requirements.txt` | Optional extras (`requests`, `beautifulsoup4`) |
| `out/` | Where the output files land |

## Run it (Arch, in your terminal)

```zsh
cd ~/Wild-West-Pet-Network/scraper     # or wherever you put this folder
python3 scrape.py
```

That's it. It reads `sites.json`, scrapes each site slowly and politely,
and writes three files into `out/` with a timestamp in the name:

- `scraped-YYYYMMDD-HHMMSS.json` — the new listings, queue-ready
- `scraped-YYYYMMDD-HHMMSS.csv` — the same listings as a spreadsheet
- `report-YYYYMMDD-HHMMSS.json` — what happened per site (ok / blocked /
  refused / no listings found), duplicates skipped, and warnings

### Useful options

```zsh
python3 scrape.py --check-only
# Only check robots.txt and whether each site loads. Fetches nothing.
# Use this before adding a new site to the config.

python3 scrape.py --delay 5
# Wait 5 seconds between requests (default is 3).

python3 scrape.py --config my-sites.json
# Use a different config file.

python3 scrape.py --include-duplicates
# Keep rows that are already in the directory.
# (Default: duplicates are skipped and listed in the report instead.)
```

## Install the optional extras (recommended, not required)

The scraper works with the Python standard library alone. For faster
fetching and full CSS-selector parsing, install these:

```zsh
sudo pacman -S python-requests python-beautifulsoup4
```

Or, without sudo:

```zsh
pip install --user requests beautifulsoup4
```

If they are missing, the scraper still runs — it uses `urllib` and a
built-in simple parser instead, and tells you so at the top of its output.

## What it scrapes, and what it will not touch

**Polite rules, built in:**
- A clear User-Agent that says who it is: Wild West Pet Network,
  with Vera's contact email (`WyoWildWestServices@proton.me`).
- It checks `robots.txt` for every site first. If robots.txt says no,
  the site is skipped and the report says so.
- It waits between requests (default 3 seconds) and never fetches more
  pages per site than `max_pages` in the config.
- It stops on HTTP errors (403, 404, 429, timeouts) and reports them.

**It refuses Facebook, Instagram, and login-walled pages — on purpose.**
Those sites block automated scraping, and trying to work around the
block would risk Vera's accounts and the project. If you put one of
those URLs in the config, the scraper refuses it before making any
request and explains why. Facebook offers go in by hand through the
Scrape Importer instead (paste the post link and the offer there).

**It never invents listings.** If a page loads but has no cards matching
the selectors, you get zero rows for that site and a note saying the
page may have changed or loads its listings with JavaScript. Check the
page in your browser, fix the selectors, and run it again.

## The example sites in `sites.json`

These are four real, public pages. Three are already in the directory
(they show how the duplicate check works); the fourth is a genuinely
new find:

1. **Colorado Pet Pantry — homepage** (`coloradopetpantry.org`, CO).
   A listing page: each pet-food-bank event card becomes a listing
   (name, description, event link). The city comes from the end of
   the event name, e.g. "Sister Carmen Food Bank – Lafayette".
2. **Heart of the Valley Animal Shelter** (`heartofthevalleyshelter.org`, MT).
   A single-organization page: name from the page title, services from
   the page description, phone from the page text.
3. **AniMeals** (`animeals.com`, MT). Same single-page style.
4. **Humane Colorado** (`ddfl.org`, Denver, CO). Same single-page style,
   and the one new listing in the shipped test output. (Formerly the
   Dumb Friends League — the name on its own site now is Humane Colorado.)

**Honest note about the test runs (2026-12-10, in the VM):** the scraper
was run three times against this config, and the results are a good
lesson in what scraping is really like.
- **Colorado Pet Pantry** flipped back and forth: its homepage returned
  200 with 3 real event rows in one run (Sister Carmen Food Bank –
  Lafayette, Aurora Interfaith, Community Ministry Food Bank), and
  403 in the runs before and after. Sites that block bots do it
  inconsistently, often after a few requests. The scraper reports a
  403 and moves on — it never pretends it got the data.
- **Heart of the Valley and AniMeals** loaded fine and extracted
  correctly (names, phones 406-388-9399 and 406-721-4710, and the pages'
  own descriptions), but they are already in the directory (`mt2` and
  `mt3`), so the duplicate check skipped them — by phone number, since
  the scraped names are slightly longer than the directory's. That is
  the check working as designed.
- **Humane Colorado** (Denver, CO — formerly Dumb Friends League) is
  the one genuinely new find in the final test run: name, phone
  303.722.5800, website, and description, all taken from its own
  homepage. It is the single row in the `out/` files shipped with this
  tool. Its `robots.txt` returned 404 (the site has none), so the
  scraper noted that and proceeded slowly.
- **Facebook and Instagram were tested too** (with a throwaway config,
  not in `sites.json`): both were refused before any request was made,
  with 0 rows and a clear explanation.
- Two other directory sources were tried while building this and are
  **not** in the config, because they refused the scraper outright:
  No Kill Network (`nokillnetwork.org`, 403 from Cloudflare) and
  Petfinder (`petfinder.com`, 403). The Colorado Pet Pantry's own
  sub-pages also returned 403 — only its homepage worked, and only
  sometimes.
- `beautifulsoup4` was **not** installed in the test VM, so every test
  above ran on the built-in standard-library parser — that fallback
  path is the one that was actually exercised.

## Adding a new site

1. Open the site in your browser first. Is it a public page with a list
   of organizations on it (a directory, a pantry list, a shelter list)?
   If it needs a login, or it is Facebook/Instagram, do not add it.
2. Run a check first:
   ```zsh
   python3 scrape.py --check-only
   ```
   (Add the site to the config first — see step 3 — then check-only
   tells you whether robots.txt allows it and whether it loads.)
3. Copy one entry in `sites.json` and change these fields:

```json
{
  "name": "What to call this site in the report",
  "kind": "listing",
  "enabled": true,
  "start_url": "https://example.org/pet-resources",
  "state": "WY",
  "type": "org",
  "source": "example.org",
  "card_selector": ".listing-card",
  "fields": {
    "name": "h2 a",
    "services": ".description",
    "phone": "regex:phone",
    "website": "h2 a@href"
  },
  "max_pages": 1,
  "delay_seconds": 3
}
```

- `kind`: `"listing"` for a page with repeated cards, `"single"` for a
  page about one organization (then the whole page is the card).
- `state`: the two-letter code (`WY`, `TX` …), or a full name
  (`"Wyoming"`) — the scraper normalizes it. Use `"ALL"` for nationwide.
- `type`: `"org"` for organizations, `"land"` for land parcels.
- `card_selector`: a simple CSS selector for one listing card, e.g.
  `.listing-card`, `article.org`, `div.result`.
- `fields`: one line per column you want. The value is a selector, and
  the scraper takes the text of the first match. Add `@href` (or any
  attribute) to take an attribute instead, e.g. `"h2 a@href"` takes the
  link. Special values:
  - `"literal:Some Name"` — a fixed value, for when the page has no
    clean element for that field (often the name on a single-org page).
  - `"regex:phone"` — the first US phone number in the card/page text.
  - `"regex:email"` — the first email address in the card/page text.
- `city_from_name_split` (optional): if the city is only in the name,
  e.g. `"Sister Carmen Food Bank – Lafayette"`, set this to `" – "` and
  the scraper takes the last part as the city.
- `name_strip_after` (optional): if the name comes from a `<title>` like
  `"Heart of the Valley Animal Shelter - Serving …"`, set this to
  `" - "` and the scraper keeps only the part before it.
- `next_page_selector` (optional): a selector for a "next page" link,
  e.g. `"a.next"`. The scraper follows it up to `max_pages`.
- `max_pages`: how many pages to fetch from this site (default 2).
- `enabled`: set to `false` to skip a site without deleting it.

4. Run it, read the report, and check the output file before you use it.
   If a site gives zero rows, open the page in your browser and compare
   the selectors — sites change their layout, and the selectors are the
   part that goes stale first.

## Taking the output into the Review Queue

1. Open the **Wild West Scrape Importer** (the web page Vera already has).
2. Drop the `scraped-….json` or `scraped-….csv` file in, or paste its contents.
3. Check each find on its card, Keep or Skip it, then download the kept
   listings as review-queue JSON/CSV.
4. Import that file into the **Wild West Review Queue**, approve what
   should go live, and use the queue's "ready to put on the website"
   panel to get the paste-ready code — or run the **terminal menu board**
   (`wild-west-menu.py`) for the same code from your terminal.

The output columns are exactly the directory's columns:

```
id, name, type, state, city, address, phone, website,
source, sourceUrl, services, deal, acres, price
```

`id` is generated as `scraped-<name>-<state>` so it never collides with
the directory's own ids. `source` is the site from the config, and
`sourceUrl` is the page the listing was found on. `deal`, `acres`, and
`price` are left blank by the scraper (land parcels are not scraped —
they come from the land listings Vera already has).

## Troubleshooting

- **"No cards matched …"** — the page changed its layout, or it loads
  listings with JavaScript. Open the page, view source, and update
  `card_selector` and the field selectors.
- **"blocked by robots.txt" / HTTP 403** — the site does not want bots.
  Respect it. Do not add tricks to get around it; use the site's own
  directory or contact the organization instead.
- **"REFUSED — facebook.com …"** — expected. Add the offer by hand in
  the Scrape Importer.
- **Duplicates skipped** — the listing is already in the directory.
  That is the check working, not an error.
- **Rows with missing phone/city** — the page did not show them. The
  Importer and the Review Queue flag those as "needs a fix" — fill them
  in by hand from the source page before approving.
