# Wild West Pet Network

![Wild West Pet Network — official logo](logo-512.png)

**Free help for pets across all 50 states — food, vet care, shelter, farm & hay, stores & grooming, plus land for animals.**

Wild West Pet Network is a free pet-resource directory, built as a nonprofit by Vera Lynn DeGraw. Find no-kill and open-admission shelters, pet food pantries, low-cost vet care, farm sanctuaries, feed stores, groomers, and corporate pet stores with deals — then select what you need, print your list, and contact them directly.

> Message our Facebook to have your pet or services posted! We don't discriminate.

- **Email:** WyoWildWestServices@proton.me
- **Facebook:** https://www.facebook.com/profile.php?id=61597259516644
- **Live site:** deploy this repo to Firebase Hosting (see below)

## What's on the site

- **Search & filters** — search by organization, city, county, or deal; filter by state, help type, and store type
- **Select states** — look through one state, or several at once, with nationwide resources always included
- **Shelters, clearly labeled** — No-Kill Shelter and Open-Admission Shelter, with a gentle note that open-admission shelters accept every animal and some may euthanize when space or resources run out, so please ask about their policy first
- **Food Help, Medical Help, Shelter Help** — pantries, low-cost clinics, and shelters
- **Online Food Deals — Shipped to You** — Chewy, Petco, PetSmart, Tractor Supply, Walmart, and Amazon autoship and shipping offers (confirm current terms before ordering)
- **Corporate Pet Stores, Feed Stores & Groomers** — with deals inside the cards
- **Farm & Hay, and Land for Sale** — sanctuaries, hay, and farm/ranch/horse property
- **Select-to-print list** — check cards to build a list, then print it with source links
- **Offer Services** — add your organization or services for review

## In this repo

```
index.html          the whole website (open it in a browser to try it)
firebase.json       Firebase Hosting config (serves this folder)
logo-512.png        official logo — wood slice, bark edge, paw print,
                    two red Indian paintbrush flowers (transparent)
logo-400.png        official logo, 400px version
wild-west-menu/     terminal menu board (see below)
README.md           this file
```

## Run it locally

Just open `index.html` in a browser — no build step, no server needed.

Or serve it from this folder:

```zsh
python3 -m http.server 8000
```

then open http://localhost:8000

## Deploy to Firebase Hosting

```zsh
firebase login
firebase init hosting
```

Pick **Use an existing project**, public directory **`.`**, single-page app **No**, and don't overwrite `index.html`. Then:

```zsh
firebase deploy --only hosting
```

## Terminal menu board

`wild-west-menu/` is a local, terminal-only menu board (Python 3, no extra packages, nothing leaves your machine). It reads approved listings and gives you the code, in order, to put into the webpage.

```zsh
cd wild-west-menu
python3 wild-west-menu.py
```

```
1  List approved listings ready to implement
2  Show website code (paste-ready, in order)
3  Save website code to website-code.txt
4  Show Firebase-ready JSON
5  Save Firebase JSON to firebase-approved.json
6  Check duplicates against the directory
7  Show directory counts
0  Exit
```

Save a Review Queue / Scrape Importer export in that folder as `approved.json` first, and the menu will check it against the directory, warn about duplicates and missing details, and hand you the code grouped by list (ORIGINAL_ORGS first, then LAND_PARCELS).

## How new listings get in

New listings are **never added straight to the website**. They go through the Review Queue first — scraped listings and Facebook offers land in Pending, get checked against their source, and only approved ones are implemented, with a "ready to put on the website" panel that gives you the exact code. Facebook offers come in by hand (Facebook blocks automated scraping), through the Scrape Importer.

## Offer Services / add your organization

Use the **Offer Services** form on the site, or message the Facebook page. Every submission is reviewed before it goes live.

---

© Wild West Pet Network — Created by Vera Lynn DeGraw — WyoWildWestServices@proton.me
