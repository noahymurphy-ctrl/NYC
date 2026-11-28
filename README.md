# New York, November 2026

A photo journal of a five-day trip to New York (Nov 24–28, 2026), rebuilt from a pocket notebook.

**Live:** https://noahymurphy-ctrl.github.io/NYC/

- Opening photo strip that scrolls natively (full refresh rate on ProMotion), tap to open
- Black-and-white map of the five boroughs: a dot for every place, names and photos appear as you zoom, tap a dot for its photos, filter by day, or play the whole trip full screen
- Day by day: the notebook, transcribed, with the best photos from each day
- Photo viewer with swipe, light/dark mode, installable (Add to Home Screen) and works offline

## Layout
- `site/` — the published website (static, no build step to serve it)
- `data/` — notebook transcription (`INDEX.md`, `trip.json`), notebook page photos, all kept trip photos (resized, location stripped), map outlines
- `scripts/` — tools that regenerate `site/` from `data/`

## Updating
```
python3 scripts/build.py        # rebuild site/data.js, images and the offline cache list from data/
node scripts/make-icons.mjs     # app icons (needs Playwright)
node scripts/make-og.mjs        # link preview card (needs Playwright)
```
Pushing to `main` deploys to GitHub Pages.
