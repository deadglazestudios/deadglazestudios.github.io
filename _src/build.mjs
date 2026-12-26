// Static site generator for deadglaze studios (served by GitHub Pages).
// Usage: node _src/build.mjs
// Edit texts in _src/content/*.mjs, then rebuild. Generated HTML is committed.
// Run _src/build-notes.mjs first when ZombieNotes changed: this script links to its pages.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { LANGS as LANG_LIST, BASE } from './langs.mjs';
import { wordmarkSvg, emblemFile, faviconFile, lockupFile } from './brand.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

// ---------------------------------------------------------------------------
// Site configuration. To move to a custom domain, change BASE in _src/langs.mjs, add
// a CNAME file with the domain, rebuild and update the Search Console property.
// ---------------------------------------------------------------------------
const SITE = {
  name: 'Deadglaze Studios',
  shortName: 'Deadglaze',
  base: BASE,
  updated: '2026-12-26',
  foundingDate: '2025',
  founder: { name: 'MAKSSMART', url: 'https://github.com/MAKSSMART' },
  contactUrl: 'https://github.com/MAKSSMART',
  googleVerification: 'VF6XMZrwy6AhMK0q1wyKyUwlzG-ASBN-I_6LHaWsWwU',
  themeColor: '#0c0b09',
  themeColorLight: '#f3efe7',
};

const GAME = {
  name: 'Hockey Zombie Multiplayer',
  slug: 'games/hockey-zombie/',
  keyart: {
    jpg: '/assets/img/hockey-zombie-keyart-1024.jpg',
    webp1024: '/assets/img/hockey-zombie-keyart-1024.webp',
    webp640: '/assets/img/hockey-zombie-keyart-640.webp',
    w: 1024,
    h: 1024,
  },
};

// One content file per language: _src/content/<code>.mjs. The list itself is in _src/langs.mjs.
const LANGS = await Promise.all(
  LANG_LIST.map(async (l) => ({ ...l, prefix: l.dir ? '/' + l.dir : '', t: (await import(`./content/${l.code}.mjs`)).default }))
);
const DEFAULT_LANG = LANGS[0];
const en = DEFAULT_LANG.t;

const PAGES = {
  home: { path: '/', priority: '1.0', changefreq: 'weekly', og: '/assets/og/og-studio.jpg' },
  game: { path: '/' + GAME.slug, priority: '0.9', changefreq: 'weekly', og: '/assets/og/og-hockey-zombie.jpg' },
  privacy: { path: '/privacy.html', priority: '0.3', changefreq: 'yearly', og: '/assets/og/og-studio.jpg' },
};

// ZombieNotes is a separate site in /ZombieNotes/ (built by _src/build-notes.mjs, not here).
// Names and descriptions in the links come from its pages, so new entries appear by themselves.
const ZOMBIE_NOTES = '/ZombieNotes/';
const GUIDES = ['guides/types-of-zombies.html', 'guides/are-zombies-real.html'];
const ENTRIES = ['cordyceps-infected', 'feeding-dead', 'drain-hosts', 'radiation-walkers'];
const notesUrl = (lang, page = '') => `${ZOMBIE_NOTES}${lang.dir ? lang.dir + '/' : ''}${page}`;
async function notesPages(lang) {
  const dir = path.join(ROOT, 'ZombieNotes', lang.dir, 'zombies');
  const rank = (n) => { const i = ENTRIES.indexOf(n); return i < 0 ? 99 : i; };
  const names = (await fs.readdir(dir)).filter((n) => n.endsWith('.html') && !n.startsWith('_')).map((n) => n.slice(0, -5));
  names.sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
  return Promise.all(
    [...names.map((n) => `zombies/${n}.html`), ...GUIDES].map(async (page) => {
      const html = await fs.readFile(path.join(ROOT, 'ZombieNotes', lang.dir, page), 'utf8');
      const name = /<h1[^>]*>([\s\S]*?)<\/h1>/.exec(html)[1].replace(/<[^>]+>/g, '').trim();
      return { url: notesUrl(lang, page), name, text: /property="og:description" content="([^"]*)"/.exec(html)[1] };
    })
  );
}

const OG_ALT = {
  '/assets/og/og-studio.jpg': 'Deadglaze Studios — fractured ice skull emblem and logo on black ice',
  '/assets/og/og-hockey-zombie.jpg': 'Hockey Zombie Multiplayer by Deadglaze Studios — undead hockey player on a zombie-filled rink',
};

const urlFor = (lang, page) => lang.prefix + PAGES[page].path;
const abs = (p) => SITE.base + p;
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const strip = (s) => String(s).replace(/<br\s*\/?>/g, ' ').replace(/<[^>]+>/g, '');

let ASSET_VERSION = {};

// ---------------------------------------------------------------------------
// Icons (24px line icons, currentColor)
// ---------------------------------------------------------------------------
const ICON = {
  duel: '<path d="M5 3l9 14h5M19 3l-9 14H5"/><circle cx="12" cy="20.5" r="1.2"/>',
  puck: '<circle cx="14.5" cy="12" r="6.5"/><path d="M12.5 11h.01M16.5 11h.01M12.5 14.5h4M1.5 9h4M1 12h4.5M1.5 15h4"/>',
  horde: '<circle cx="6" cy="8.5" r="2.5"/><circle cx="12" cy="6.5" r="2.5"/><circle cx="18" cy="8.5" r="2.5"/><path d="M1.5 20c0-3 2-5.5 4.5-5.5S10.5 17 10.5 20M7.5 20c0-4.2 2-7 4.5-7s4.5 2.8 4.5 7M13.5 20c0-3 2-5.5 4.5-5.5s4.5 2.5 4.5 5.5"/>',
  bot: '<rect x="4.5" y="8" width="15" height="11.5" rx="2"/><path d="M12 4.5V8M9 13h.01M15 13h.01M9 16.2h6M2 12.5v3M22 12.5v3"/><circle cx="12" cy="3.5" r="1"/>',
  impact: '<path d="M12 2.5v4M12 17.5v4M2.5 12h4M17.5 12h4M5.3 5.3l2.8 2.8M15.9 15.9l2.8 2.8M5.3 18.7l2.8-2.8M15.9 8.1l2.8-2.8"/><circle cx="12" cy="12" r="2.2"/>',
  voice: '<rect x="9" y="2.5" width="6" height="11.5" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3.5M8.5 21.5h7"/>',
  arrow: '<path d="M4 12h15M13 6l6 6-6 6"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/>',
  moon: '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
  auto: '<circle cx="12" cy="12" r="8.5"/><path fill="currentColor" stroke="none" d="M12 3.5a8.5 8.5 0 0 1 0 17z"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  github:
    '<path fill="currentColor" stroke="none" d="M12 1.5C6.2 1.5 1.5 6.2 1.5 12c0 4.6 3 8.6 7.2 10 .5.1.7-.2.7-.5v-1.8c-2.9.6-3.6-1.4-3.6-1.4-.5-1.2-1.2-1.6-1.2-1.6-1-.7.1-.6.1-.6 1 .1 1.6 1.1 1.6 1.1.9 1.6 2.5 1.2 3.1.9.1-.7.4-1.2.7-1.4-2.3-.3-4.8-1.2-4.8-5.2 0-1.1.4-2.1 1.1-2.8-.1-.3-.5-1.4.1-2.8 0 0 .9-.3 2.9 1.1a10 10 0 0 1 5.2 0c2-1.4 2.9-1.1 2.9-1.1.6 1.4.2 2.5.1 2.8.7.8 1.1 1.7 1.1 2.8 0 4-2.5 4.9-4.8 5.2.4.3.7 1 .7 2v2.9c0 .3.2.6.7.5 4.2-1.4 7.2-5.4 7.2-10C22.5 6.2 17.8 1.5 12 1.5z"/>',
};
const icon = (name, cls = 'icon') =>
  `<svg class="${cls}" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${ICON[name]}</svg>`;

// ---------------------------------------------------------------------------
// Structured data
// ---------------------------------------------------------------------------
const ORG_ID = SITE.base + '/#organization';
const SITE_ID = SITE.base + '/#website';
const FOUNDER_ID = SITE.base + '/#founder';
const GAME_ID = SITE.base + '/' + GAME.slug + '#game';

function orgNode(t) {
  return {
    '@type': 'Organization',
    '@id': ORG_ID,
    name: SITE.name,
    alternateName: SITE.shortName,
    url: SITE.base + '/',
    logo: { '@type': 'ImageObject', '@id': SITE.base + '/#logo', url: abs('/assets/brand/icon-512.png'), width: 512, height: 512, caption: SITE.name },
    image: { '@id': SITE.base + '/#logo' },
    description: en.meta.home.description,
    foundingDate: SITE.foundingDate,
    founder: { '@id': FOUNDER_ID },
    knowsAbout: ['Video game development', 'Multiplayer games', 'Unity', 'Game networking', 'Physics-based gameplay'],
  };
}
function founderNode() {
  return {
    '@type': 'Person',
    '@id': FOUNDER_ID,
    name: SITE.founder.name,
    url: SITE.founder.url,
    sameAs: [SITE.founder.url],
    jobTitle: 'Founder & lead developer',
    worksFor: { '@id': ORG_ID },
  };
}
function websiteNode() {
  return {
    '@type': 'WebSite',
    '@id': SITE_ID,
    url: SITE.base + '/',
    name: SITE.name,
    alternateName: SITE.shortName,
    publisher: { '@id': ORG_ID },
    inLanguage: LANGS.map((l) => l.hreflang),
  };
}
function webPageNode(lang, page, type, extra = {}) {
  const t = lang.t;
  const url = abs(urlFor(lang, page));
  return {
    '@type': type,
    '@id': url + '#webpage',
    url,
    name: t.meta[page].title,
    description: t.meta[page].description,
    inLanguage: lang.hreflang,
    isPartOf: { '@id': SITE_ID },
    publisher: { '@id': ORG_ID },
    author: { '@id': FOUNDER_ID },
    dateModified: SITE.updated,
    primaryImageOfPage: { '@type': 'ImageObject', url: abs(PAGES[page].og), width: 1200, height: 630 },
    ...extra,
  };
}
function breadcrumbNode(lang, items) {
  return {
    '@type': 'BreadcrumbList',
    '@id': abs(items[items.length - 1][1]) + '#breadcrumb',
    itemListElement: items.map(([name, url], i) => ({ '@type': 'ListItem', position: i + 1, name, item: abs(url) })),
  };
}
function gameNode(lang) {
  const t = lang.t;
  return {
    '@type': 'VideoGame',
    '@id': GAME_ID,
    name: GAME.name,
    url: abs(urlFor(lang, 'game')),
    description: t.meta.game.description,
    image: [abs(GAME.keyart.jpg), abs(PAGES.game.og)],
    genre: ['Sports', 'Action', 'Survival'],
    gamePlatform: ['PC'],
    operatingSystem: 'Windows',
    applicationCategory: 'Game',
    playMode: 'MultiPlayer',
    numberOfPlayers: { '@type': 'QuantitativeValue', minValue: 2, maxValue: 2 },
    author: { '@id': ORG_ID },
    publisher: { '@id': ORG_ID },
    creator: { '@id': FOUNDER_ID },
    keywords: 'zombie hockey, 1v1 PvP, multiplayer, sports action, survival, Unity',
  };
}
function jsonLd(graph) {
  return `<script type="application/ld+json">${JSON.stringify({ '@context': 'https://schema.org', '@graph': graph })}</script>`;
}

// ---------------------------------------------------------------------------
// Shared layout
// ---------------------------------------------------------------------------
function head(lang, page, { title, description, ogImage, ogType = 'website', graph, noindex = false, preload = '' }) {
  const t = lang.t;
  const canonical = page ? abs(urlFor(lang, page)) : null;
  const alternates = page
    ? LANGS.map((l) => `<link rel="alternate" hreflang="${l.hreflang}" href="${abs(urlFor(l, page))}">`).join('\n  ') +
      `\n  <link rel="alternate" hreflang="x-default" href="${abs(urlFor(DEFAULT_LANG, page))}">`
    : '';
  const ogLocales = LANGS.filter((l) => l !== lang)
    .map((l) => `<meta property="og:locale:alternate" content="${l.t.locale}">`)
    .join('\n  ');
  const img = abs(ogImage);
  const isRoot = page === 'home' && lang === DEFAULT_LANG;
  const verification = isRoot ? `\n  <meta name="google-site-verification" content="${SITE.googleVerification}">` : '';
  // Old site used ?lang=ru|ua on the root URL — forward those visitors to the new language pages.
  const legacy = isRoot
    ? `(function(){var m=/[?&]lang=(ru|ua|uk)\\b/.exec(location.search);if(m)location.replace(m[1]==='ru'?'/ru/':'/uk/');})();`
    : '';
  return `<!DOCTYPE html>
<html lang="${lang.hreflang}" dir="ltr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta name="theme-color" content="${SITE.themeColor}">
  <meta name="color-scheme" content="dark light">
  <script>(function(){var d=document.documentElement,s=null;d.classList.add('js');try{s=localStorage.getItem('dg_theme')}catch(e){}if(s!=='light'&&s!=='dark')s=null;var m=s||(matchMedia('(prefers-color-scheme: light)').matches?'light':'dark');d.dataset.theme=m;d.dataset.themePref=s||'auto';var c=document.querySelector('meta[name="theme-color"]');if(c)c.content=m==='light'?'${SITE.themeColorLight}':'${SITE.themeColor}';})();${legacy}</script>
  <title>${esc(title)}</title>
  <meta name="description" content="${esc(description)}">
  <meta name="author" content="${SITE.founder.name}">
  <meta name="robots" content="${noindex ? 'noindex, follow' : 'index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1'}">
  ${canonical ? `<link rel="canonical" href="${canonical}">` : ''}
  ${alternates}
  <meta name="application-name" content="${SITE.name}">
  <meta name="apple-mobile-web-app-title" content="${SITE.shortName}">
  <meta name="format-detection" content="telephone=no">${verification}
  <link rel="icon" href="/favicon.ico" sizes="32x32">
  <link rel="icon" href="/assets/brand/favicon.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="/assets/brand/apple-touch-icon.png">
  <link rel="manifest" href="/site.webmanifest">
  <link rel="author" href="/humans.txt">
  ${preload}
  <link rel="stylesheet" href="/assets/css/main.css?v=${ASSET_VERSION.css}">
  <script src="/assets/js/main.js?v=${ASSET_VERSION.js}" defer></script>

  <meta property="og:site_name" content="${SITE.name}">
  <meta property="og:type" content="${ogType}">
  <meta property="og:title" content="${esc(title)}">
  <meta property="og:description" content="${esc(description)}">
  ${canonical ? `<meta property="og:url" content="${canonical}">` : ''}
  <meta property="og:image" content="${img}">
  <meta property="og:image:secure_url" content="${img}">
  <meta property="og:image:type" content="image/jpeg">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="${esc(OG_ALT[ogImage])}">
  <meta property="og:locale" content="${t.locale}">
  ${ogLocales}
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="${esc(title)}">
  <meta name="twitter:description" content="${esc(description)}">
  <meta name="twitter:image" content="${img}">
  <meta name="twitter:image:alt" content="${esc(OG_ALT[ogImage])}">
  ${graph ? jsonLd(graph) : ''}
</head>`;
}

const langLinks = (lang, page) =>
  LANGS.map((l) => {
    const href = page ? urlFor(l, page) : l.prefix + '/';
    return `<li><a href="${href}" hreflang="${l.hreflang}" lang="${l.hreflang}" data-lang="${l.code}"${l === lang ? ' aria-current="true"' : ''}>${l.name}</a></li>`;
  }).join('\n          ');

// Header: a dropdown that works without JavaScript. Footer: the full list.
const langSwitch = (lang, page) => `<details class="lang-switch" data-lang-switch>
        <summary aria-label="${lang.t.ui.language}: ${lang.name}">${lang.short}</summary>
        <ul>
          ${langLinks(lang, page)}
        </ul>
      </details>`;
const langList = (lang, page) => `<nav class="lang-list" aria-label="${lang.t.ui.language}">
        <ul>
          ${langLinks(lang, page)}
        </ul>
      </nav>`;

function themeSwitch(lang) {
  const t = lang.t;
  const opt = (v, ic, label) =>
    `<button type="button" role="menuitemradio" aria-checked="false" data-theme-set="${v}">${icon(ic, 'theme-opt-icon')}<span>${label}</span>${icon('check', 'theme-opt-check')}</button>`;
  return `<div class="theme-switch" data-theme-switch>
        <button class="theme-btn" type="button" aria-haspopup="menu" aria-expanded="false" aria-controls="theme-menu" title="${t.ui.theme}">
          ${icon('sun', 'theme-icon theme-icon-light')}${icon('moon', 'theme-icon theme-icon-dark')}<span class="visually-hidden">${t.ui.theme}</span>
        </button>
        <div class="theme-menu" id="theme-menu" role="menu" aria-label="${t.ui.theme}" hidden>
          ${opt('auto', 'auto', t.ui.themeAuto)}
          ${opt('light', 'sun', t.ui.themeLight)}
          ${opt('dark', 'moon', t.ui.themeDark)}
        </div>
      </div>`;
}

function header(lang, page) {
  const t = lang.t;
  const home = urlFor(lang, 'home');
  return `<a class="skip-link" href="#main">${t.ui.skip}</a>
  <header class="site-header" data-header>
    <div class="container header-inner">
      <a class="brand" href="${home}" aria-label="${SITE.name} — ${t.ui.home}">
        <img class="brand-emblem" src="/assets/brand/deadglaze-emblem.svg" width="30" height="30" alt="">
        ${wordmarkSvg({ className: 'brand-word', title: 'Deadglaze' })}
        <span class="brand-sub">Studios</span>
      </a>
      <nav class="main-nav" id="main-nav" aria-label="${t.ui.mainNav}">
        <ul>
          <li><a href="${home}#studio">${t.ui.studio}</a></li>
          <li><a href="${home}#games"${page === 'game' ? ' aria-current="page"' : ''}>${t.ui.games}</a></li>
          <li><a href="${home}#technology">${t.ui.technology}</a></li>
          <li><a href="${home}#contact">${t.ui.contact}</a></li>
          <li><a href="${notesUrl(lang)}">${t.zombieNotes.nav}</a></li>
        </ul>
      </nav>
      ${langSwitch(lang, page)}
      ${themeSwitch(lang)}
      <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="main-nav" data-label-open="${t.ui.menu}" data-label-close="${t.ui.close}">
        <span class="nav-toggle-bars" aria-hidden="true"></span><span class="visually-hidden">${t.ui.menu}</span>
      </button>
    </div>
  </header>`;
}

function footer(lang, page) {
  const t = lang.t;
  const home = urlFor(lang, 'home');
  return `<footer class="site-footer">
    <div class="container footer-grid">
      <div class="footer-brand">
        <a class="brand brand-lg" href="${home}" aria-label="${SITE.name} — ${t.ui.home}">
          <img class="brand-emblem" src="/assets/brand/deadglaze-emblem.svg" width="44" height="44" alt="" loading="lazy">
          ${wordmarkSvg({ className: 'brand-word', title: 'Deadglaze' })}
          <span class="brand-sub">Studios</span>
        </a>
        <p>${t.footer.about}</p>
      </div>
      <nav class="footer-col" aria-label="${t.ui.studio}">
        <h2>${t.ui.studio}</h2>
        <ul>
          <li><a href="${home}#studio">${t.ui.studio}</a></li>
          <li><a href="${home}#technology">${t.ui.technology}</a></li>
          <li><a href="${home}#contact">${t.ui.contact}</a></li>
        </ul>
      </nav>
      <nav class="footer-col" aria-label="${t.ui.games}">
        <h2>${t.ui.games}</h2>
        <ul>
          <li><a href="${urlFor(lang, 'game')}">${GAME.name}</a></li>
        </ul>
      </nav>
      <nav class="footer-col" aria-label="${t.zombieNotes.nav}">
        <h2>${t.zombieNotes.nav}</h2>
        <ul>
          <li><a href="${notesUrl(lang)}">${t.zombieNotes.all}</a></li>
          <li><a href="${notesUrl(lang, GUIDES[0])}">${t.zombieNotes.types}</a></li>
          <li><a href="${notesUrl(lang, GUIDES[1])}">${t.zombieNotes.real}</a></li>
        </ul>
      </nav>
      <nav class="footer-col" aria-label="${t.footer.legal}">
        <h2>${t.footer.legal}</h2>
        <ul>
          <li><a href="${urlFor(lang, 'privacy')}">${t.ui.privacy}</a></li>
          <li><a href="/humans.txt">humans.txt</a></li>
        </ul>
      </nav>
    </div>
    <div class="container footer-bottom">
      <p>${t.footer.rights} <span class="footer-note">${t.footer.note}</span></p>
      ${langList(lang, page)}
    </div>
  </footer>`;
}

// Turkish capitals turn "i" into "İ". English names keep their own rules.
const BRANDS = /Deadglaze Studios|Hockey Zombie Multiplayer|ZombieNotes|GitHub|Studios|Unity/g;
const keepBrands = (lang, html) =>
  lang.code === 'tr' ? html.replace(/>([^<]+)/g, (m, text) => {
    const marked = text.replace(BRANDS, (b) => `<span lang="en">${b}</span>`);
    // One wrapper around mixed text, so buttons and labels keep it as a single flex item.
    return marked === text ? m : `><span>${marked}</span>`;
  }) : html;

function layout(lang, page, opts, body, bodyClass) {
  const inner = `  ${header(lang, page)}
  <main id="main">
${body}
  </main>
  ${footer(lang, page)}`;
  return `${head(lang, page, opts)}
<body class="${bodyClass}">
${keepBrands(lang, inner)}
</body>
</html>
`;
}

const kicker = (txt) => `<p class="kicker">${txt}</p>`;

function keyartPicture(alt, { cls = '', sizes = '(min-width: 1100px) 560px, 92vw', eager = false } = {}) {
  const k = GAME.keyart;
  return `<picture>
            <source type="image/webp" srcset="${k.webp640} 640w, ${k.webp1024} 1024w" sizes="${sizes}">
            <img${cls ? ` class="${cls}"` : ''} src="${k.jpg}" width="${k.w}" height="${k.h}" alt="${esc(alt)}" ${eager ? 'fetchpriority="high"' : 'loading="lazy"'} decoding="async">
          </picture>`;
}

// ---------------------------------------------------------------------------
// Pages
// ---------------------------------------------------------------------------
function homePage(lang) {
  const t = lang.t;
  const gameUrl = urlFor(lang, 'game');
  const body = `
    <section class="hero" id="top" aria-labelledby="hero-title">
      <canvas class="hero-ice" aria-hidden="true"></canvas>
      <div class="hero-mark" aria-hidden="true">
        <svg class="hero-rink" viewBox="0 0 400 400" fill="none">
          <circle cx="200" cy="200" r="190" />
          <path d="M120 22v-14M280 22v-14M120 378v14M280 378v14M10 170h-10M10 230h-10M390 170h10M390 230h10" />
          <circle class="hero-rink-dot" cx="200" cy="200" r="7" />
        </svg>
        <img class="hero-emblem" src="/assets/brand/deadglaze-emblem.svg" width="560" height="560" alt="" fetchpriority="high">
      </div>
      <div class="hero-line" aria-hidden="true"></div>
      <div class="container hero-inner">
        <h1 class="hero-title" id="hero-title">
          <span class="eyebrow">${t.hero.eyebrow}</span>
          <span class="display">${t.hero.display}</span>
        </h1>
        <p class="lead">${t.hero.lead}</p>
        <div class="actions">
          <a class="btn btn-primary" href="#games">${t.hero.ctaPrimary}${icon('arrow', 'btn-icon')}</a>
          <a class="btn btn-ghost" href="#studio">${t.hero.ctaSecondary}</a>
        </div>
        <div class="actions actions-next">
          <a class="btn btn-ghost" href="${notesUrl(lang)}">${t.zombieNotes.cta}${icon('arrow', 'btn-icon')}</a>
        </div>
      </div>
      <a class="hero-now" href="${gameUrl}">
        <span class="hero-now-label">${t.hero.now}</span>
        <strong>${GAME.name}</strong>
        ${icon('arrow', 'hero-now-icon')}
      </a>
    </section>

    <section class="section studio" id="studio" aria-labelledby="studio-title">
      <div class="container">
        <header class="section-head reveal">
          ${kicker(t.studio.kicker)}
          <h2 id="studio-title" class="h-display">${t.studio.title}</h2>
        </header>
        <div class="studio-grid">
          <p class="manifesto reveal">${t.studio.manifesto}</p>
          <dl class="facts reveal">
            ${t.studio.facts.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('\n            ')}
          </dl>
        </div>
        <ol class="pillars">
          ${t.studio.pillars
            .map(
              ([h, p], i) => `<li class="pillar reveal" style="--i:${i}">
            <span class="pillar-num" aria-hidden="true">0${i + 1}</span>
            <h3>${h}</h3>
            <p>${p}</p>
          </li>`
            )
            .join('\n          ')}
        </ol>
        <div class="founder reveal">
          <img src="/assets/brand/deadglaze-emblem.svg" width="56" height="56" alt="" loading="lazy">
          <div>
            <p class="founder-role">${t.studio.founderRole}</p>
            <p class="founder-name">${SITE.founder.name}</p>
            <p class="founder-text">${t.studio.founderText}</p>
          </div>
          <a class="btn btn-ghost btn-sm" href="${SITE.founder.url}" rel="author noopener" target="_blank">${icon('github', 'btn-icon-left')}${t.studio.founderLink}<span class="visually-hidden"> (${t.ui.newTab})</span></a>
        </div>
      </div>
    </section>

    <section class="section games" id="games" aria-labelledby="games-title">
      <div class="container">
        <header class="section-head reveal">
          ${kicker(t.games.kicker)}
          <h2 id="games-title" class="h-display">${t.games.title}</h2>
        </header>
        <article class="game-feature reveal" aria-labelledby="game-card-title">
          <a class="game-media" href="${gameUrl}" tabindex="-1" aria-hidden="true">
          ${keyartPicture(t.games.imgAlt, { cls: 'game-img', sizes: '(min-width: 1100px) 560px, 92vw' })}
          </a>
          <div class="game-body">
            <h3 id="game-card-title" class="game-title"><a href="${gameUrl}">${GAME.name}</a></h3>
            <p class="game-tagline">${t.games.tagline}</p>
            <p class="game-text">${t.games.text}</p>
            <dl class="game-meta">
              ${[t.games.status, t.games.platform, t.games.mode].map((v, i) => `<div${i === 0 ? ' class="is-status"' : ''}><dt>${t.games.labels[i]}</dt><dd>${v}</dd></div>`).join('\n              ')}
            </dl>
            <a class="btn btn-primary" href="${gameUrl}">${t.games.cta}${icon('arrow', 'btn-icon')}</a>
          </div>
        </article>
        <p class="more-soon reveal"><span class="more-line" aria-hidden="true"></span>${t.games.more}</p>
      </div>
    </section>

    <section class="section tech" id="technology" aria-labelledby="tech-title">
      <div class="container split-grid">
        <header class="section-head reveal">
          ${kicker(t.tech.kicker)}
          <h2 id="tech-title" class="h-display">${t.tech.title}</h2>
          <p class="section-intro">${t.tech.intro}</p>
        </header>
        <ul class="tech-list">
          ${t.tech.items
            .map(
              ([h, p], i) => `<li class="reveal" style="--i:${i}">
            <span class="tech-index" aria-hidden="true">${String(i + 1).padStart(2, '0')}</span>
            <h3>${h}</h3>
            <p>${p}</p>
          </li>`
            )
            .join('\n          ')}
        </ul>
      </div>
    </section>

    <section class="section library" id="zombienotes" aria-labelledby="library-title">
      <div class="container split-grid">
        <header class="section-head reveal">
          ${kicker(t.zombieNotes.kicker)}
          <h2 id="library-title" class="h-display">${t.zombieNotes.title}</h2>
          <p class="section-intro">${t.zombieNotes.text}</p>
          <div class="actions">
            <a class="btn btn-ghost" href="${notesUrl(lang)}">${t.zombieNotes.all}${icon('arrow', 'btn-icon')}</a>
          </div>
        </header>
        <ul class="tech-list link-list">
          ${lang.notes
            .map(
              (n, i) => `<li class="reveal" style="--i:${i}">
            <span class="tech-index" aria-hidden="true">${String(i + 1).padStart(2, '0')}</span>
            <h3><a href="${n.url}">${n.name}</a></h3>
            <p>${n.text}</p>
          </li>`
            )
            .join('\n          ')}
        </ul>
      </div>
    </section>

    <section class="section contact" id="contact" aria-labelledby="contact-title">
      <div class="container contact-inner reveal">
        ${kicker(t.contact.kicker)}
        <h2 id="contact-title" class="h-display">${t.contact.title}</h2>
        <p class="section-intro">${t.contact.text}</p>
        <div class="actions">
          <a class="btn btn-primary" href="${SITE.contactUrl}" rel="noopener" target="_blank">${icon('github', 'btn-icon-left')}${t.contact.cta}<span class="visually-hidden"> (${t.ui.newTab})</span></a>
        </div>
      </div>
    </section>`;

  const graph = [
    orgNode(t),
    founderNode(),
    websiteNode(),
    gameNode(lang),
    webPageNode(lang, 'home', 'WebPage', { about: { '@id': ORG_ID }, mentions: { '@id': GAME_ID } }),
  ];
  return layout(
    lang,
    'home',
    { title: t.meta.home.title, description: t.meta.home.description, ogImage: PAGES.home.og, graph, preload: '<link rel="preload" href="/assets/brand/deadglaze-emblem.svg" as="image" type="image/svg+xml">' },
    body,
    'page-home'
  );
}

function gamePage(lang) {
  const t = lang.t;
  const g = t.game;
  const home = urlFor(lang, 'home');
  const k = GAME.keyart;
  const body = `
    <nav class="breadcrumb container" aria-label="${t.ui.breadcrumb}">
      <ol>
        <li><a href="${home}">${SITE.name}</a></li>
        <li><a href="${home}#games">${g.breadcrumbGames}</a></li>
        <li><span aria-current="page">${GAME.name}</span></li>
      </ol>
    </nav>

    <section class="game-hero" aria-labelledby="game-title">
      <div class="game-hero-bg" aria-hidden="true" style="background-image:url('${k.webp640}')"></div>
      <div class="container game-hero-grid">
        <div class="game-hero-copy">
          ${kicker(g.kicker)}
          <h1 id="game-title" class="h-display game-h1">${GAME.name}</h1>
          <p class="game-tagline">${t.games.tagline}</p>
          <ul class="tags">
            ${g.chips.map((c, i) => `<li class="tag${i === 0 ? ' tag-live' : ''}">${c}</li>`).join('\n            ')}
          </ul>
          <div class="actions">
            <a class="btn btn-primary" href="#gameplay">${g.ctaPrimary}${icon('arrow', 'btn-icon')}</a>
            <a class="btn btn-ghost" href="${home}#contact">${g.ctaSecondary}</a>
          </div>
        </div>
        <figure class="game-hero-art">
          ${keyartPicture(t.games.imgAlt, { cls: 'game-img', sizes: '(min-width: 1100px) 540px, 92vw', eager: true })}
        </figure>
      </div>
    </section>

    <section class="section pitch" aria-labelledby="pitch-title">
      <div class="container pitch-grid">
        <div class="reveal">
          ${kicker(g.pitchKicker)}
          <h2 id="pitch-title" class="h-display h-md">${g.pitchTitle}</h2>
          <p class="manifesto">${g.pitchText}</p>
        </div>
        <dl class="facts facts-stack reveal">
          ${g.facts.map(([a, b]) => `<div><dt>${a}</dt><dd>${b}</dd></div>`).join('\n          ')}
        </dl>
      </div>
    </section>

    <section class="section gameplay" id="gameplay" aria-labelledby="gameplay-title">
      <div class="container">
        <header class="section-head reveal">
          ${kicker(g.gameplayKicker)}
          <h2 id="gameplay-title" class="h-display h-md">${g.gameplayTitle}</h2>
        </header>
        <ul class="feature-grid">
          ${g.features
            .map(
              ([ic, h, p], i) => `<li class="feature reveal" style="--i:${i % 3}">
            ${icon(ic, 'feature-icon')}
            <h3>${h}</h3>
            <p>${p}</p>
          </li>`
            )
            .join('\n          ')}
        </ul>
      </div>
    </section>

    <section class="section flow" aria-labelledby="flow-title">
      <div class="container">
        <header class="section-head reveal">
          ${kicker(g.flowKicker)}
          <h2 id="flow-title" class="h-display h-md">${g.flowTitle}</h2>
        </header>
        <ol class="flow-steps">
          ${g.flow
            .map(
              ([h, p], i) => `<li class="reveal" style="--i:${i}">
            <span class="flow-num" aria-hidden="true">${i + 1}</span>
            <h3>${h}</h3>
            <p>${p}</p>
          </li>`
            )
            .join('\n          ')}
        </ol>
      </div>
    </section>

    <section class="section roadmap" id="devlog" aria-labelledby="roadmap-title">
      <div class="container split-grid">
        <header class="section-head reveal">
          ${kicker(g.roadmapKicker)}
          <h2 id="roadmap-title" class="h-display h-md">${g.roadmapTitle}</h2>
        </header>
        <ol class="timeline">
          ${g.roadmap
            .map(
              ([state, date, h, p]) => `<li class="tl-item tl-${state} reveal">
            <span class="tl-marker" aria-hidden="true"></span>
            <div class="tl-meta"><span class="tl-date">${date}</span><span class="tl-state">${g.status[state]}</span></div>
            <h3>${h}</h3>
            <p>${p}</p>
          </li>`
            )
            .join('\n          ')}
        </ol>
      </div>
    </section>

    <section class="section specs" aria-labelledby="specs-title">
      <div class="container split-grid">
        <header class="section-head reveal">
          ${kicker(g.specsKicker)}
          <h2 id="specs-title" class="h-display h-md">${g.specsTitle}</h2>
        </header>
        <table class="spec-table reveal">
          <tbody>
            ${g.specs.map(([a, b]) => `<tr><th scope="row">${a}</th><td>${b}</td></tr>`).join('\n            ')}
          </tbody>
        </table>
      </div>
    </section>

    <section class="section questions" id="questions" aria-labelledby="questions-title">
      <div class="container split-grid">
        <header class="section-head reveal">
          ${kicker(g.faqKicker)}
          <h2 id="questions-title" class="h-display h-md">${g.faqTitle}</h2>
        </header>
        <div class="qa-list">
          ${g.faq
            .map(
              ([q, a]) => `<div class="qa reveal">
            <h3>${q}</h3>
            <p>${a}</p>
          </div>`
            )
            .join('\n          ')}
        </div>
      </div>
    </section>

    <section class="section cta-band" aria-labelledby="cta-title">
      <div class="container cta-inner reveal">
        <h2 id="cta-title" class="h-display h-md">${g.ctaTitle}</h2>
        <p class="section-intro">${g.ctaText}</p>
        <div class="actions">
          <a class="btn btn-primary" href="${home}#contact">${g.ctaButton}${icon('arrow', 'btn-icon')}</a>
          <a class="btn btn-ghost" href="${home}">${t.ui.backHome}</a>
        </div>
      </div>
    </section>`;

  const graph = [
    orgNode(t),
    founderNode(),
    websiteNode(),
    gameNode(lang),
    webPageNode(lang, 'game', 'WebPage', {
      about: { '@id': GAME_ID },
      mainEntity: { '@id': GAME_ID },
      breadcrumb: { '@id': abs(urlFor(lang, 'game')) + '#breadcrumb' },
    }),
    breadcrumbNode(lang, [
      [SITE.name, urlFor(lang, 'home')],
      [g.breadcrumbGames, urlFor(lang, 'home') + '#games'],
      [GAME.name, urlFor(lang, 'game')],
    ]),
  ];
  const preload = `<link rel="preload" as="image" type="image/webp" imagesrcset="${k.webp640} 640w, ${k.webp1024} 1024w" imagesizes="(min-width: 1100px) 540px, 92vw" fetchpriority="high">`;
  return layout(lang, 'game', { title: t.meta.game.title, description: t.meta.game.description, ogImage: PAGES.game.og, graph, preload }, body, 'page-game theme-game');
}

function privacyPage(lang) {
  const t = lang.t;
  const home = urlFor(lang, 'home');
  const body = `
    <nav class="breadcrumb container" aria-label="${t.ui.breadcrumb}">
      <ol>
        <li><a href="${home}">${SITE.name}</a></li>
        <li><span aria-current="page">${t.privacy.title}</span></li>
      </ol>
    </nav>
    <article class="section legal container" aria-labelledby="legal-title">
      <header class="legal-head">
        <h1 id="legal-title" class="h-display h-md">${t.privacy.title}</h1>
        <p class="legal-updated"><time datetime="${SITE.updated}">${t.privacy.updated}</time></p>
      </header>
      ${t.privacy.sections
        .map(
          ([h, ps], i) => `<section class="legal-section" aria-labelledby="legal-${i}">
        <h2 id="legal-${i}"><span aria-hidden="true">${String(i + 1).padStart(2, '0')}</span>${h}</h2>
        ${ps.length > 1 ? `<ul>${ps.map((p) => `<li>${p.replace('{home}', home)}</li>`).join('')}</ul>` : `<p>${ps[0].replace('{home}', home)}</p>`}
      </section>`
        )
        .join('\n      ')}
    </article>`;
  const graph = [
    orgNode(t),
    founderNode(),
    websiteNode(),
    webPageNode(lang, 'privacy', 'WebPage', { breadcrumb: { '@id': abs(urlFor(lang, 'privacy')) + '#breadcrumb' } }),
    breadcrumbNode(lang, [
      [SITE.name, urlFor(lang, 'home')],
      [t.privacy.title, urlFor(lang, 'privacy')],
    ]),
  ];
  return layout(lang, 'privacy', { title: t.meta.privacy.title, description: t.meta.privacy.description, ogImage: PAGES.privacy.og, graph }, body, 'page-legal');
}

function notFoundPage() {
  const lang = DEFAULT_LANG;
  const t = lang.t;
  const body = `
    <section class="not-found">
      <canvas class="hero-ice" aria-hidden="true"></canvas>
      <div class="container not-found-inner">
        <img src="/assets/brand/deadglaze-emblem.svg" width="120" height="120" alt="">
        ${kicker(t.notFound.kicker)}
        <h1 class="h-display h-md">${t.notFound.title}</h1>
        <p class="section-intro">${t.notFound.text}</p>
        <div class="actions">
          <a class="btn btn-primary" href="/">${t.ui.backHome}</a>
          <a class="btn btn-ghost" href="${ZOMBIE_NOTES}">${t.zombieNotes.cta}${icon('arrow', 'btn-icon')}</a>
        </div>
      </div>
    </section>`;
  return layout(lang, null, { title: t.meta.notFound.title, description: t.meta.notFound.description, ogImage: PAGES.home.og, noindex: true }, body, 'page-404');
}

// ---------------------------------------------------------------------------
// Machine-readable files
// ---------------------------------------------------------------------------
function sitemap() {
  const entries = [];
  for (const page of Object.keys(PAGES)) {
    for (const lang of LANGS) {
      const loc = abs(urlFor(lang, page));
      const alts = LANGS.map((l) => `    <xhtml:link rel="alternate" hreflang="${l.hreflang}" href="${abs(urlFor(l, page))}"/>`)
        .concat(`    <xhtml:link rel="alternate" hreflang="x-default" href="${abs(urlFor(DEFAULT_LANG, page))}"/>`)
        .join('\n');
      const images =
        page === 'game'
          ? `\n    <image:image><image:loc>${abs(GAME.keyart.jpg)}</image:loc></image:image>\n    <image:image><image:loc>${abs(PAGES.game.og)}</image:loc></image:image>`
          : page === 'home'
          ? `\n    <image:image><image:loc>${abs(PAGES.home.og)}</image:loc></image:image>\n    <image:image><image:loc>${abs(GAME.keyart.jpg)}</image:loc></image:image>`
          : '';
      entries.push(`  <url>
    <loc>${loc}</loc>
    <lastmod>${SITE.updated}</lastmod>
    <changefreq>${PAGES[page].changefreq}</changefreq>
    <priority>${PAGES[page].priority}</priority>
${alts}${images}
  </url>`);
    }
  }
  return `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:xhtml="http://www.w3.org/1999/xhtml"
        xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">
${entries.join('\n')}
</urlset>
`;
}

function robots() {
  return `# ${SITE.name}
User-agent: *
Allow: /
Disallow: /404.html
Disallow: /assets/brand/concepts/

Sitemap: ${SITE.base}/sitemap.xml
Sitemap: ${SITE.base}${ZOMBIE_NOTES}sitemap.xml
Sitemap: ${SITE.base}/sitemap.txt
`;
}

// Every address of both sites, one per line: the simplest sitemap format there is.
async function sitemapTxt() {
  const notes = await fs.readFile(path.join(ROOT, 'ZombieNotes/sitemap.xml'), 'utf8');
  return [...(sitemap() + notes).matchAll(/<loc>([^<]*)<\/loc>/g)].map((m) => m[1]).join('\n') + '\n';
}

// Short plain-text guide to the site for AI assistants (llmstxt.org).
function llms() {
  const plain = (x) => strip(x).replace(/&rsquo;/g, '’').replace(/&quot;/g, '"').replace(/&amp;/g, '&');
  const g = en.game;
  return `# ${SITE.name}

> ${en.meta.home.description}

${SITE.name} is an independent game studio founded in ${SITE.foundingDate} by ${SITE.founder.name}. It is making one game, ${GAME.name}, and runs ZombieNotes, a free encyclopedia of zombie types.

## Game

- [${GAME.name}](${abs(urlFor(DEFAULT_LANG, 'game'))}): ${en.meta.game.description}

${g.facts.map(([k, v]) => `- ${k}: ${v}`).join('\n')}

${g.faq.map(([q, a]) => `### ${q}\n\n${a.replace('on this page', 'on the game page').replace('playtests here', 'playtests on the game page')}`).join('\n\n')}

## ZombieNotes

- [ZombieNotes](${abs(ZOMBIE_NOTES)}): ${plain(en.zombieNotes.text)}
${DEFAULT_LANG.notes.map((n) => `- [${plain(n.name)}](${abs(n.url)}): ${plain(n.text)}`).join('\n')}

## Languages

${LANGS.map((l) => `- ${l.name}: [studio](${abs(urlFor(l, 'home'))}), [ZombieNotes](${abs(notesUrl(l))})`).join('\n')}

## More

- [Privacy and legal](${abs(urlFor(DEFAULT_LANG, 'privacy'))})
- [All pages](${abs('/sitemap.txt')})
`;
}

function manifest() {
  return JSON.stringify(
    {
      name: SITE.name,
      short_name: SITE.shortName,
      description: en.meta.home.description,
      start_url: '/',
      scope: '/',
      display: 'standalone',
      background_color: SITE.themeColor,
      theme_color: SITE.themeColor,
      lang: 'en',
      icons: [
        { src: '/assets/brand/icon-192.png', sizes: '192x192', type: 'image/png' },
        { src: '/assets/brand/icon-512.png', sizes: '512x512', type: 'image/png' },
        { src: '/assets/brand/icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        { src: '/assets/brand/favicon.svg', sizes: 'any', type: 'image/svg+xml' },
      ],
    },
    null,
    2
  ) + '\n';
}

function humans() {
  return `/* TEAM */
  Founder & lead developer: ${SITE.founder.name}
  GitHub: ${SITE.founder.url}
  Studio: ${SITE.name}

/* GAMES */
  ${GAME.name} — ${SITE.base}/${GAME.slug}

/* SITE */
  Last update: ${SITE.updated}
  Languages: ${LANGS.map((l) => l.name).join(', ')}
  Standards: HTML5, CSS3, schema.org JSON-LD
  Software: hand-written static site, Node.js build script
`;
}

// ---------------------------------------------------------------------------
async function write(rel, content) {
  // Keep a real space before line breaks so headings read "forged in", not "forgedin",
  // for search engines and screen readers.
  if (rel.endsWith('.html')) content = content.replace(/([^\s>])<br>/g, '$1 <br>');
  const file = path.join(ROOT, rel);
  await fs.mkdir(path.dirname(file), { recursive: true });
  await fs.writeFile(file, content);
  return rel;
}
const pageFile = (lang, page) => {
  const p = urlFor(lang, page).replace(/^\//, '');
  return p.endsWith('/') || p === '' ? p + 'index.html' : p;
};
const hash = (buf) => crypto.createHash('sha1').update(buf).digest('hex').slice(0, 10);

async function main() {
  ASSET_VERSION = {
    css: hash(await fs.readFile(path.join(ROOT, 'assets/css/main.css'))),
    js: hash(await fs.readFile(path.join(ROOT, 'assets/js/main.js'))),
  };
  const written = [];
  for (const lang of LANGS) lang.notes = await notesPages(lang);
  for (const lang of LANGS) {
    written.push(await write(pageFile(lang, 'home'), homePage(lang)));
    written.push(await write(pageFile(lang, 'game'), gamePage(lang)));
    written.push(await write(pageFile(lang, 'privacy'), privacyPage(lang)));
  }
  written.push(await write('404.html', notFoundPage()));
  written.push(await write('sitemap.xml', sitemap()));
  written.push(await write('sitemap.txt', await sitemapTxt()));
  written.push(await write('llms.txt', llms()));
  written.push(await write('robots.txt', robots()));
  written.push(await write('site.webmanifest', manifest()));
  written.push(await write('humans.txt', humans()));
  written.push(await write('assets/brand/deadglaze-emblem.svg', emblemFile()));
  written.push(await write('assets/brand/favicon.svg', faviconFile()));
  written.push(await write('assets/brand/deadglaze-logo.svg', lockupFile()));
  console.log('Built ' + written.length + ' files:\n  ' + written.join('\n  '));
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
