<a href="https://noahymurphy-ctrl.github.io/NYC/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/readme/banner-dark.jpg">
    <img alt="New York, November 24–28, 2026" src=".github/readme/banner-light.jpg" width="100%">
  </picture>
</a>

<p align="center">
  <a href="https://noahymurphy-ctrl.github.io/NYC/"><b>Open the journal →</b></a>
  &nbsp;·&nbsp; 5 days &nbsp;·&nbsp; 34 places &nbsp;·&nbsp; 107,058 steps &nbsp;·&nbsp; 1 pocket notebook
</p>

<br>

A photo journal of Thanksgiving week in New York, rebuilt page by page from a notebook kept on the trip. It's a small, fast website that works on a phone or a Mac and can be installed to the home screen.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/readme/map-dark.jpg">
  <img alt="Black-and-white map of Manhattan and Queens with a dot for every place visited" src=".github/readme/map-light.jpg" width="100%">
</picture>

## Inside

| | |
|---|---|
| **Photo strip** | The opening photos glide past at the screen's full refresh rate. Tap one to open it. |
| **The map** | Black and white, with a dot for every stop. Zoom in for names and photos, or pick a day. |
| **Play the trip** | The map flies from stop to stop and draws each day's route as it goes. |
| **Day by day** | The notebook, transcribed, next to the best photos from each day. |
| **Time of day** | A slider in the top bar runs from dawn to midnight: the colors follow the light that week (sunset was 4:31) and the map rings the places we were at around that time. |
| **Anywhere** | Swipe-through photo viewer, HDR photos on HDR screens, works offline. |

## The days

| | | Steps |
|---|---|--:|
| Tue 24 | Arrival | 22,093 |
| Wed 25 | Split up, then regroup | 32,454 |
| Thu 26 | Thanksgiving | 12,957 |
| Fri 27 | Queens, Downtown and Brooklyn | 27,717 |
| Sat 28 | Pancakes, a walk on the water, and home | 11,837 |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/readme/photos-1-dark.jpg">
  <img alt="Train in a hurry · Grasses, autumn trees and Jersey City · Brick and rain" src=".github/readme/photos-1-light.jpg" width="100%">
</picture>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/readme/photos-2-dark.jpg">
  <img alt="Williamsburg Bridge in silhouette · Platform pigeon · The gantry and Midtown" src=".github/readme/photos-2-light.jpg" width="100%">
</picture>

<details>
<summary><b>How it's built</b></summary>
<br>

Plain HTML, CSS and JavaScript with no framework. The site is generated from the notebook data by a short Python script.

```
site/      the published website (served as-is by GitHub Pages)
data/      notebook transcription (INDEX.md, trip.json), notebook pages, trip photos, map outlines
scripts/   tools that rebuild site/ from data/
```

```sh
python3 scripts/build.py          # site/data.js, resized images, offline cache list
node scripts/make-icons.mjs       # app icons            (needs Playwright)
node scripts/make-og.mjs          # link preview card    (needs Playwright)
node scripts/make-readme.mjs      # the images on this page
python3 scripts/make-hdr.py originals.tsv   # HDR gain maps from the iPhone originals (not in the repo)
```

Pushing to `main` deploys to GitHub Pages. Photos are resized and have their location data removed. Photos shot in HDR are published as Ultra HDR JPEGs: the normal picture everywhere, with brighter highlights on HDR screens.

</details>
