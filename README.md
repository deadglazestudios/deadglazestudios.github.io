# Deadglaze Studios — official website

Independent game studio crafting brutal, physics-driven multiplayer action.
Live site: <https://deadglazestudios.github.io/> · Debut game: **Hockey Zombie Multiplayer** (PC, in development).

## Structure

| Path | What it is |
| --- | --- |
| `index.html`, `es/`, `pt-br/`, `de/`, `fr/`, `it/`, `pl/`, `tr/`, `uk/`, `ru/` | Studio homepage in ten languages (generated) |
| `games/hockey-zombie/` | Game page, one per language (generated) |
| `privacy.html` | Privacy & legal, one per language (generated) |
| `ZombieNotes/` | Encyclopedia of zombie types: English pages are hand-written, translations are generated ([how to add an entry](ZombieNotes/README.md), in Russian) |
| `assets/css`, `assets/js` | Hand-written stylesheet and script (no dependencies) |
| `assets/brand`, `assets/og`, `assets/img`, `favicon.ico` | Logo, icons, social preview images, key art (rendered) |
| `sitemap.xml`, `sitemap.txt`, `robots.txt`, `llms.txt`, `site.webmanifest`, `humans.txt` | SEO and app metadata (generated) |
| `_src/` | Build sources — not published (Jekyll skips folders starting with `_`) |

## Editing

Studio texts live in `_src/content/<language>.mjs`, ZombieNotes translations in `_src/notes/<language>.txt`.
The list of languages and the base URL are in `_src/langs.mjs`; founder and dates are at the top of
`_src/build.mjs`. After any change:

```sh
node _src/build-notes.mjs    # ZombieNotes: translations, language menu, sitemap
node _src/build.mjs          # studio pages: regenerate HTML, sitemap, robots, manifest
node _src/render-assets.mjs  # only after logo/key-art changes: re-render PNG/JPG/WebP/ICO (needs Chrome or Edge)
```

Moving to a custom domain: set `BASE` in `_src/langs.mjs`, add a `CNAME` file with
the domain, rebuild, and add the new property in Google Search Console.

© 2026 Deadglaze Studios. All rights reserved.
