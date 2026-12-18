# Deadglaze Studios — official website

Independent game studio crafting brutal, physics-driven multiplayer action.
Live site: <https://deadglazestudios.github.io/> · Debut game: **Hockey Zombie Multiplayer** (PC, in development).

## Structure

| Path | What it is |
| --- | --- |
| `index.html`, `ru/`, `uk/` | Studio homepage in English, Russian and Ukrainian (generated) |
| `games/hockey-zombie/` | Game page, one per language (generated) |
| `privacy.html` | Privacy & legal, one per language (generated) |
| `assets/css`, `assets/js` | Hand-written stylesheet and script (no dependencies) |
| `assets/brand`, `assets/og`, `assets/img`, `favicon.ico` | Logo, icons, social preview images, key art (rendered) |
| `sitemap.xml`, `robots.txt`, `site.webmanifest`, `humans.txt` | SEO and app metadata (generated) |
| `_src/` | Build sources — not published (Jekyll skips folders starting with `_`) |

## Editing

Texts live in `_src/content/en.mjs`, `ru.mjs` and `uk.mjs`. Site settings (base URL,
founder, dates) are at the top of `_src/build.mjs`. After any change:

```sh
node _src/build.mjs          # regenerate HTML, sitemap, robots, manifest
node _src/render-assets.mjs  # only after logo/key-art changes: re-render PNG/JPG/WebP/ICO (needs Chrome or Edge)
```

Moving to a custom domain: set `SITE.base` in `_src/build.mjs`, add a `CNAME` file with
the domain, rebuild, and add the new property in Google Search Console.

© 2026 Deadglaze Studios. All rights reserved.
