// ZombieNotes: translated pages, language menu, structured data and sitemap.
//   node _src/build-notes.mjs            rebuild everything from the English pages
//   node _src/build-notes.mjs --extract  print English strings that have no place in _src/notes/source.json yet
//   node _src/build-notes.mjs --lock     rewrite _src/notes/source.json (only when all translations are redone)
//
// The English pages in /ZombieNotes/ are written by hand and are the source. Translations live in
// _src/notes/<lang>.txt: a `## page` line, then one string per line, in the same order as _src/notes/source.json.
// Strings that were added or changed later go under `## extra` as pairs: "= English string", next line the translation.
// Tags inside a string are numbered: <1>text</1> is the first tag of the English string, <2/> a whole element.
// A page with an untranslated string keeps its previous translation, and the script says which string it was.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { LANGS, BASE } from './langs.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const DIR = path.join(ROOT, 'ZombieNotes');
const LOCK = path.join(ROOT, '_src/notes/source.json');
const read = (f) => fs.readFileSync(f, 'utf8').replace(/\r\n/g, '\n');
const list = (d) => (fs.existsSync(path.join(DIR, d)) ? fs.readdirSync(path.join(DIR, d)).filter((f) => f.endsWith('.html') && !f.startsWith('_')).sort().map((f) => `${d}/${f}`) : []);
const ORDER = ['cordyceps-infected', 'feeding-dead', 'drain-hosts', 'radiation-walkers'];
const rank = (f) => { const i = ORDER.indexOf(path.basename(f, '.html')); return i < 0 ? 99 : i; };
const PAGES = ['index.html', 'about.html', ...list('zombies').sort((a, b) => rank(a) - rank(b)), ...list('guides')];

/* ---------- Blocks written by this script ---------- */
const strip = (h) => h
  .replace(/ *<!-- seo:[^>]*-->[\s\S]*?<!-- \/seo -->\n/, '')
  .replace(/ *<!-- langs -->[\s\S]*?<!-- \/langs -->\n/, '');

/* ---------- Text ---------- */
const ENT = { amp: '&', lt: '<', gt: '>', quot: '"', rsquo: '’', lsquo: '‘', ldquo: '“', rdquo: '”', middot: '·', larr: '←', rarr: '→', deg: '°', nbsp: '\u00a0', mdash: '—', ndash: '–', hellip: '…', copy: '©' };
const decode = (s) => s.replace(/&(#?\w+);/g, (m, e) => { if (ENT[e]) return ENT[e]; throw new Error('Unknown entity ' + m); });
const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const escAttr = (s) => esc(s).replace(/"/g, '&quot;');
const TEXT = new Set(['p', 'h1', 'h2', 'h3', 'li', 'dt', 'dd', 'td', 'th', 'title', 'button', 'summary']);
const INLINE = new Set(['a', 'b', 'strong', 'em', 'cite', 'i', 'time', 'span', 'small', 'br']);
const META = /^<meta (?:name="description"|property="og:(?:title|description|image:alt)") /;
const same = (s) => !/\p{L}/u.test(s) || /^(← )?Deadglaze Studios$/.test(s) || /^ZombieNotes$/.test(s) || /^No\. \d+$/.test(s);

// Walks the page and gives every translatable string to `tr`; what `tr` returns goes back into the page.
function walk(html, tr, date) {
  const tokens = html.match(/<!--[\s\S]*?-->|<script[\s\S]*?<\/script>|<span class="threat"[\s\S]*?<\/span>|<time [\s\S]*?<\/time>|<[^>]+>|[^<]+/g);
  const out = []; let run = null;
  const say = (s) => (same(s) ? s : tr(s));
  const flush = () => {
    if (!run) return;
    let toks = run; run = null;
    const lead = [], tail = [];
    const blank = (t) => /^\s*$/.test(t);
    for (;;) {                                                     // peel whitespace and tags that wrap the whole string
      if (toks.length && blank(toks[0])) { lead.push(toks.shift()); continue; }
      if (toks.length && blank(toks.at(-1))) { tail.unshift(toks.pop()); continue; }
      const m = toks.length > 2 && /^<(\w+)/.exec(toks[0]);
      if (m && !/^<(span class="threat"|time) /.test(toks[0]) && toks.at(-1) === `</${m[1]}>`) {
        let d = 0, whole = true;
        for (let i = 0; i < toks.length - 1; i++) { if (new RegExp(`^<${m[1]}\\b`).test(toks[i])) d++; else if (toks[i] === `</${m[1]}>`) d--; if (d === 0) { whole = false; break; } }
        if (whole) { lead.push(toks.shift()); tail.unshift(toks.pop()); continue; }
      }
      break;
    }
    if (!toks.length) { out.push(...lead, ...tail); return; }
    const tags = [], stack = []; let s = '';
    for (const t of toks) {
      if (t[0] !== '<') { s += decode(t); continue; }
      if (/^<(span class="threat"|time) /.test(t)) { tags.push([t.startsWith('<time') ? date(t) : t, '']); s += `<${tags.length}/>`; continue; }
      if (t[1] === '/') { const n = stack.pop(); tags[n - 1][1] = t; s += `</${n}>`; continue; }
      tags.push([t, '']); stack.push(tags.length); s += `<${tags.length}>`;
    }
    s = s.replace(/\s+/g, ' ');
    const head = /^\s*/.exec(s)[0], end = /\s*$/.exec(s)[0];
    const res = say(s.trim());
    const used = [...res.matchAll(/<(\/?)(\d+)(\/?)>/g)];
    if (used.some((u) => +u[2] > tags.length)) throw new Error(`A tag that the English string does not have: ${res}`);
    if (res !== s.trim()) for (let n = 1; n <= tags.length; n++) {
      const want = tags[n - 1][1] ? 2 : 1, got = used.filter((u) => +u[2] === n).length;
      if (got !== want) throw new Error(`Tag ${n} used ${got} times instead of ${want} in: ${res}`);
    }
    const html = res.split(/(<\/?\d+\/?>)/).map((x) => { const u = /^<(\/?)(\d+)(\/?)>$/.exec(x); return u ? tags[u[2] - 1][u[1] ? 1 : 0] : esc(x); }).join('');
    out.push(...lead, head, html, end, ...tail);
  };
  const attrs = (t) => t.replace(/ (alt|aria-label)="([^"]+)"/g, (m, k, v) => ` ${k}="${escAttr(say(decode(v)))}"`);
  for (const t of tokens) {
    if (t.startsWith('<!') || t.startsWith('<script')) { if (run) run.push(t); else out.push(t); continue; }
    if (t[0] !== '<') { if (run) run.push(t); else if (/\S/.test(t)) { run = [t]; flush(); } else out.push(t); continue; }
    if (META.test(t)) { out.push(t.replace(/content="([^"]*)"/, (m, v) => `content="${escAttr(say(decode(v)))}"`)); continue; }
    const name = /^<\/?([\w-]+)/.exec(t)[1], close = t[1] === '/';
    if (run && INLINE.has(name)) { run.push(t); continue; }
    if (!run && /^<time /.test(t)) { out.push(date(t)); continue; }
    flush(); out.push(attrs(t));
    if (TEXT.has(name) && !close) run = [];
  }
  flush();
  return out.join('');
}

/* ---------- Strings ---------- */
const src = Object.fromEntries(PAGES.map((p) => [p, strip(read(path.join(DIR, p)))]));
const OF5 = /^(\d) of 5( <1\/>)?$/;          // threat level, translated as 4/5
function strings() {
  const seen = new Set(), res = {};
  for (const p of PAGES) { res[p] = []; walk(src[p], (s) => { if (!seen.has(s) && !OF5.test(s)) { seen.add(s); res[p].push(s); } return s; }, (t) => t); }
  return res;
}
const lock = fs.existsSync(LOCK) ? JSON.parse(read(LOCK)) : {};
if (process.argv.includes('--lock')) { fs.writeFileSync(LOCK, JSON.stringify(strings(), null, 1) + '\n'); console.log('Locked'); process.exit(0); }
const place = new Map(Object.entries(lock).flatMap(([p, a]) => a.map((s, i) => [s, [p, i]])));
if (process.argv.includes('--extract')) {
  for (const [p, a] of Object.entries(strings())) a.filter((s) => !place.has(s)).forEach((s) => console.log(`${p}\t${s}`));
  process.exit(0);
}

function parse(txt, code) {
  const res = { extra: {} }; let page = '', key = '';
  for (const line of txt.split('\n')) {
    if (!line.trim()) continue;
    if (line.startsWith('## ')) { page = line.slice(3).trim(); if (page !== 'extra') res[page] = []; continue; }
    if (page !== 'extra') res[page].push(line);
    else if (line.startsWith('= ')) key = line.slice(2);
    else if (key) { res.extra[key] = line; key = ''; } else throw new Error(`${code}: extra translation without an English string: ${line}`);
  }
  return res;
}

/* ---------- Addresses ---------- */
const isPage = (u) => /(^|\/)$|\.html$|^\.\.?$/.test(u.replace(/#.*/, ''));
const urlOf = (lang, page) => `/ZombieNotes/${lang.dir ? lang.dir + '/' : ''}${page.replace(/(^|\/)index\.html$/, '$1')}`;
const fileOf = (lang, page) => path.join(DIR, lang.dir, page);

function move(html, lang, page, has) {
  const fix = (u) => {
    if (!u || /^(#|https?:|mailto:|data:)/.test(u)) return u;
    if (u === '/') return `/${lang.dir}/`;
    if (u.startsWith('/')) return u;
    const abs = new URL(u, `${BASE}/ZombieNotes/${page}`), p = abs.pathname;
    if (!isPage(u)) return p + abs.search;
    const target = p.replace('/ZombieNotes/', '') || 'index.html';
    return has(target) ? u : p + abs.hash;
  };
  return html
    .replace(/<html lang="en">/, `<html lang="${lang.hreflang}">`)
    .replace(/ (href|src|srcset|data-kiosk)="([^"]*)"/g, (m, k, v) => ` ${k}="${fix(v)}"`)
    .replace(/(<link rel="canonical" href="|<meta property="og:url" content=")[^"]*/g, `$1${BASE}${urlOf(lang, page)}`);
}

/* ---------- Head block and language menu ---------- */
const pick = (h, re) => { const m = re.exec(h); return m ? decode(m[1]) : ''; };
const bare = (s) => s.replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim();
const metaOf = (h) => ({
  title: pick(h, /<title>([^<]*)/), desc: pick(h, /<meta name="description" content="([^"]*)/), image: pick(h, /property="og:image" content="([^"]*)/),
  h1: decode(bare((/<h1>([\s\S]*?)<\/h1>/.exec(h) || ['', ''])[1])), pub: pick(h, /article:published_time" content="([^"]*)/),
  mod: pick(h, /(?:article:modified_time|og:updated_time)" content="([^"]*)/),
});
const ORG = { '@type': 'Organization', '@id': BASE + '/#organization', name: 'Deadglaze Studios', url: BASE + '/', logo: { '@type': 'ImageObject', url: BASE + '/assets/brand/icon-512.png', width: 512, height: 512 } };

function data(lang, page, h, names) {
  const m = metaOf(h), url = BASE + urlOf(lang, page), home = BASE + urlOf(lang, 'index.html');
  const en = BASE + urlOf(LANGS[0], page), graph = [];
  if (page === 'index.html') {
    graph.push({ '@type': 'CollectionPage', '@id': url + '#page', url, name: m.title, description: m.desc, inLanguage: lang.hreflang, image: m.image, dateModified: m.mod, isPartOf: { '@id': BASE + '/#website' }, publisher: ORG,
      mainEntity: { '@type': 'ItemList', itemListElement: PAGES.filter((p) => p.includes('/') && names[p]).map((p, i) => ({ '@type': 'ListItem', position: i + 1, name: names[p], url: BASE + urlOf(lang, p) })) } });
  } else if (page.includes('/')) {
    graph.push({ '@type': 'Article', '@id': url + '#article', mainEntityOfPage: url, headline: m.h1, alternativeHeadline: m.title.replace(/ \| ZombieNotes$/, ''), description: m.desc, image: [m.image], datePublished: m.pub, dateModified: m.mod, inLanguage: lang.hreflang, isAccessibleForFree: true, author: ORG, publisher: { '@id': ORG['@id'] }, isPartOf: { '@id': home + '#page' }, ...(lang.dir ? { translationOfWork: { '@id': en + '#article' } } : {}) });
  } else {
    graph.push({ '@type': 'AboutPage', '@id': url + '#page', url, name: m.title, description: m.desc, inLanguage: lang.hreflang, dateModified: m.mod, publisher: ORG });
  }
  if (page !== 'index.html') graph.push({ '@type': 'BreadcrumbList', itemListElement: [{ '@type': 'ListItem', position: 1, name: 'ZombieNotes', item: home }, { '@type': 'ListItem', position: 2, name: m.h1, item: url }] });
  return JSON.stringify({ '@context': 'https://schema.org', '@graph': graph }).replace(/</g, '\\u003c');
}

function dress(html, lang, page, langs, names) {
  const rel = (l) => urlOf(l, page);
  const seo = [
    '<!-- seo: этот блок пишет _src/build-notes.mjs, руками не менять -->',
    '<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">',
    ...langs.map((l) => `<link rel="alternate" hreflang="${l.hreflang}" href="${BASE}${rel(l)}">`),
    `<link rel="alternate" hreflang="x-default" href="${BASE}${rel(LANGS[0])}">`,
    `<meta property="og:locale" content="${lang.locale}">`,
    ...langs.filter((l) => l !== lang).map((l) => `<meta property="og:locale:alternate" content="${l.locale}">`),
    `<script type="application/ld+json">${data(lang, page, html, names)}</script>`,
    '<!-- /seo -->',
  ].map((x) => `  ${x}\n`).join('');
  const menu = [
    '<!-- langs -->',
    `<details class="langs"><summary aria-label="${lang.word}: ${lang.name}">${lang.short}</summary><ul>`,
    ...langs.map((l) => `  <li><a href="${rel(l)}" hreflang="${l.hreflang}" lang="${l.hreflang}"${l === lang ? ' aria-current="true"' : ''}>${l.name}</a></li>`),
    '</ul></details>',
    '<!-- /langs -->',
  ].map((x) => `      ${x}\n`).join('');
  return html.replace('</head>', () => seo + '</head>').replace(/ {4}<\/nav>\n {2}<\/header>/, (m) => menu + m);
}

/* ---------- Build ---------- */
const report = [];
const done = Object.fromEntries(LANGS.map((l) => [l.code, {}]));
for (const p of PAGES) done.en[p] = src[p];
for (const lang of LANGS.slice(1)) {
  const f = path.join(ROOT, `_src/notes/${lang.code}.txt`);
  if (!fs.existsSync(f)) continue;
  const tr = parse(read(f), lang.code);
  for (const [p, a] of Object.entries(lock)) if (tr[p] && tr[p].length !== a.length) throw new Error(`${lang.code} ${p}: ${tr[p].length} strings, English has ${a.length}`);
  const fmt = new Intl.DateTimeFormat(lang.hreflang, { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
  const date = (t) => t.replace(/^(<time datetime="([^"]*)">)[^<]*/, (m, open, d) => open + fmt.format(new Date(d + 'T00:00:00Z')));
  for (const p of PAGES) {
    const missing = [];
    const html = walk(src[p], (s) => {
      const of5 = OF5.exec(s); if (of5) return `${of5[1]}/5${of5[2] || ''}`;
      const at = place.get(s), v = tr.extra?.[s] ?? (at && tr[at[0]]?.[at[1]]);
      if (!v) { missing.push(s); return s; }
      return v;
    }, date);
    if (!missing.length) done[lang.code][p] = html;
    else report.push(`${lang.code} ${p}: ${missing.length} strings without a translation, e.g. "${missing[0].slice(0, 80)}"`);
  }
}
const exists = (lang, p) => !!done[lang.code][p] || (lang.dir && fs.existsSync(fileOf(lang, p)));
let n = 0;
for (const lang of LANGS) {
  const names = Object.fromEntries(PAGES.filter((p) => done[lang.code][p]).map((p) => [p, metaOf(done[lang.code][p]).h1]));
  for (const p of PAGES) {
    let html = done[lang.code][p]; if (!html) continue;
    if (lang.dir) html = move(html, lang, p, (t) => exists(lang, t));
    html = dress(html, lang, p, LANGS.filter((l) => exists(l, p)), names);
    const f = fileOf(lang, p); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, html); n++;
  }
}

/* ---------- Sitemap ---------- */
const urls = [];
for (const p of PAGES) {
  const langs = LANGS.filter((l) => exists(l, p)), m = metaOf(src[p]);
  const alts = [...langs.map((l) => [l.hreflang, l]), ['x-default', LANGS[0]]].map(([c, l]) => `<xhtml:link rel="alternate" hreflang="${c}" href="${BASE}${urlOf(l, p)}"/>`).join('');
  for (const l of langs) urls.push(`  <url><loc>${BASE}${urlOf(l, p)}</loc><lastmod>${m.mod}</lastmod>${alts}<image:image><image:loc>${m.image}</image:loc></image:image></url>`);
}
fs.writeFileSync(path.join(DIR, 'sitemap.xml'), `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">
${urls.join('\n')}
</urlset>
`);
console.log(`ZombieNotes: ${n} pages, ${urls.length} addresses in the sitemap`);
if (report.length) console.log('Not rebuilt:\n  ' + report.join('\n  '));
