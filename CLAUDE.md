# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Personal portfolio website for Piyush Maiti (computational biomedical imaging researcher, Machine Learning/AI Engineer at Whissle.ai, amateur photographer). Static HTML/CSS/JS — no build tools, no frameworks, no dependencies. Hosted on GitHub Pages with the custom domain `piyushkmaiti.com` (set in `CNAME`).

The site is four standalone pages: `index.html` (home/split landing), `research.html` (publications + research), `portfolio.html` (photography gallery), and `athletics.html` (race milestones and favourite trail runs). Each page is fully self-contained: CSS lives in a `<style>` block and JS in a `<script>` block within the same file. There is no shared stylesheet or JS module — visual consistency (fonts, color tokens, layout patterns) is maintained by hand across files.

## Local development

```bash
python -m http.server 8000   # then open http://localhost:8000
```

Deployment is automatic: pushing to `main` publishes via GitHub Pages. There is no build step. `.nojekyll` is required so GitHub Pages serves files whose names begin with an underscore (e.g. `images/landscape/_DSC4162.jpg`) — do not delete it.

## Photography gallery (portfolio.html)

The gallery is driven by **hardcoded manifests inside `portfolio.html`**, not by directory listing — a static host cannot enumerate a folder. To add or change photos you must edit the JS, not just drop files:

- `IMAGE_FILES` — per-category arrays of filenames that define what appears and in what order.
- `IMAGE_FOLDERS` — maps each category to its `images/<category>/` path.
- `CAPTIONS` — filename → caption text (optional; missing captions fall back to a default).

Categories: `portfolio`, `street`, `landscape`, `cityscape`, `random`, `old`. The gallery preloads adjacent images and shows a loading spinner during fetch. So the full "add a photo" workflow is: drop the file in the right `images/<category>/` folder → add its filename to `IMAGE_FILES[category]` (and a `CAPTIONS` entry) → run `optimize_images.py` → commit.

## Athletics page (athletics.html)

Two sections of hand-written cards: milestones (races, the century ride) and favourite trail runs. Each card has a static route map (two images, `.map-night` / `.map-day`, switched by the theme), an activity-type badge (Run / Ride / Trail run icon), distance and pace, an optional hover photo, and a "View on Strava" link — only that link goes to Strava, the card itself is not a link. Headings use condensed Noto Sans (`--fh`, `font-stretch: 75%`); the nav logo stays Playfair like the other pages.

Images live in `images/athletics/`, named `<event>-<year>`: hover photos in `photos/` (`profile.jpg` is the home-page deck card), maps in `maps/<slug>-night.jpg` and `maps/<slug>-day.jpg`.

To add a run:
1. Get its route from Strava (the location stream, or the activity's encoded polyline) and add an entry to `tools/routes.json` with a `slug`. If it starts or ends at home, set `privacy_zone_m` (1000 is used elsewhere) — and never commit untrimmed points for such a route; store them pre-trimmed as the century ride is.
2. Run `python tools/render_route_maps.py <slug>` (needs Pillow; caches OSM tiles in `~/.cache/route-map-tiles`). It writes the two map images.
3. Copy an existing `<article class="ms reveal">` card, update the map paths, badge, date, title, stats and Strava link, and add `<img class="ms-photo" ...>` after the map images if there is a photo (a second one with `ms-photo ms-photo-alt` alternates on hover). Check new photos for GPS EXIF before committing.
4. Update `athletics.html`'s `<lastmod>` in `sitemap.xml`.

The maps use OpenStreetMap tiles; keep the "Maps © OpenStreetMap contributors" credit in the page note.

## Image optimization

`optimize_images.py` (requires `pip install Pillow`) compresses source photos in-place for web delivery. It resizes the longest edge to 2000px and re-saves at JPEG quality 82, but **only for files larger than 1.5 MB** — smaller files are skipped, so it is idempotent and safe to re-run. Run it after adding new photos and before committing.

## Day / night theme

Every page has a day/night pill. A tiny inline script at the top of each `<head>` sets `data-theme="night"|"day"` on `<html>` from `localStorage['pm-theme']` before first paint (default: night); the pill's click handler at the end of each page's `<script>` flips it and saves the choice, so it carries across pages. Each page's `:root` holds the night tokens and `:root[data-theme="day"]` overrides them. When adding CSS, use the tokens — for translucent accents use `rgba(var(--blue-rgb), a)` / `--gold-rgb` (etc.) rather than literal colours, or the colour won't switch. Exceptions on purpose: text/overlays that sit on photos stay dark in both themes, and `portfolio.html` re-applies night tokens on `.viewer` so photos are always shown on black.

## Other files to keep in sync

- `sitemap.xml` lists pages with hand-written `<lastmod>` dates — update them when a page's content changes, and add an entry if you add a new page. `robots.txt` just points at it.
- `document/piyush_maiti_cv.pdf` is linked from `index.html`. Keep this filename when updating the CV (overwrite the file) so the link never breaks.
- Each page carries its own SEO/meta tags (title, description, Open Graph) in `<head>` — edit them per page when role or bio text changes (e.g. the job title appears in `index.html` and `research.html`).
