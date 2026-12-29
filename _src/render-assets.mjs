// Renders raster assets (icons, favicon.ico, Open Graph images, WebP key art)
// with headless Chrome over the DevTools protocol. Run after brand changes:
//   node _src/render-assets.mjs          everything
//   node _src/render-assets.mjs brand    emblem, icons and previews only (key art untouched)
// Requires Google Chrome or Microsoft Edge (set CHROME=path to override).
import { spawn } from 'node:child_process';
import fs from 'node:fs/promises';
import fss from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { EMBLEM_RATIO, wordmarkPath } from './brand.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const fileUrl = (rel) => pathToFileURL(path.join(ROOT, rel)).href;
const CHROME =
  process.env.CHROME ||
  ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', '/usr/bin/google-chrome', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'].find((p) => fss.existsSync(p));
const PORT = 9300 + Math.floor(Math.random() * 500);
const TMP = await fs.mkdtemp(path.join(os.tmpdir(), 'dg-render-'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const chrome = spawn(CHROME, [
  '--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${path.join(TMP, 'profile')}`,
  '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files', '--no-first-run', '--no-default-browser-check', 'about:blank',
], { stdio: 'ignore' });

async function endpoint() {
  for (let i = 0; i < 100; i++) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
      const page = list.find((t) => t.type === 'page');
      if (page) return page.webSocketDebuggerUrl;
    } catch { /* not up yet */ }
    await sleep(150);
  }
  throw new Error('Chrome did not start');
}

const ws = new WebSocket(await endpoint());
await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
let seq = 0;
const pending = new Map();
ws.onmessage = (m) => {
  const msg = JSON.parse(m.data);
  if (msg.id && pending.has(msg.id)) {
    const { res, rej } = pending.get(msg.id);
    pending.delete(msg.id);
    msg.error ? rej(new Error(msg.error.message)) : res(msg.result);
  }
};
const send = (method, params = {}) => new Promise((res, rej) => { const id = ++seq; pending.set(id, { res, rej }); ws.send(JSON.stringify({ id, method, params })); });
const evaluate = async (expression) => (await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })).result.value;

async function open(html, w, h, transparent = false) {
  const file = path.join(TMP, `page-${++seq}.html`);
  await fs.writeFile(file, html);
  await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: false });
  await send('Emulation.setDefaultBackgroundColorOverride', transparent ? { color: { r: 0, g: 0, b: 0, a: 0 } } : {});
  await send('Page.navigate', { url: pathToFileURL(file).href });
  for (let i = 0; i < 100; i++) {
    const ok = await evaluate(`document.readyState === 'complete' && (window.__ready !== false) && [...document.images].every(i => i.complete)`).catch(() => false);
    if (ok) break;
    await sleep(100);
  }
  await evaluate('document.fonts.ready.then(() => true)');
  await sleep(150);
}

async function shot(out, w, h, format = 'png', quality) {
  const params = { format, clip: { x: 0, y: 0, width: w, height: h, scale: 1 } };
  if (quality) params.quality = quality;
  const { data } = await send('Page.captureScreenshot', params);
  await fs.mkdir(path.dirname(path.join(ROOT, out)), { recursive: true });
  await fs.writeFile(path.join(ROOT, out), Buffer.from(data, 'base64'));
  console.log('  ' + out);
  return Buffer.from(data, 'base64');
}

// Square render of the 3D skull (_src/skull.py), transparent, tight to the outline.
const SKULL = fileUrl('_src/source/skull.png');
const emblem = (size) => `<img src="${SKULL}" width="${size}" height="${size}" style="display:block">`;
const wm = (h, fill = '#e8f0f4') => {
  const { d, width, height } = wordmarkPath();
  return `<svg viewBox="0 0 ${width} ${height}" height="${h}" width="${(width / height) * h}"><path fill="${fill}" fill-rule="evenodd" d="${d}"/></svg>`;
};

// Shared crack painter for OG images (same idea as the live hero, simplified)
const CRACKS = `
function cracks(c, cx, cy, W, H, seed, color, glow){
  let s=seed; const r=()=> (s=(s*16807)%2147483647)/2147483647;
  const g=c.getContext('2d'); c.width=W; c.height=H; g.lineCap='round'; g.lineJoin='round';
  const reach=Math.hypot(Math.max(cx,W-cx),Math.max(cy,H-cy))+40, rays=20, all=[];
  const lines=[];
  for(let i=0;i<rays;i++){ let a=i/rays*Math.PI*2+(r()-.5)*.28,x=cx,y=cy,d=0; const p=[x,y], smp=[];
    while(d<reach){ const st=16+r()*30; a+=(r()-.5)*.32; x+=Math.cos(a)*st; y+=Math.sin(a)*st; d=Math.hypot(x-cx,y-cy); p.push(x,y); smp.push([x,y,d]);
      if(d>70&&r()<.09){ let bx=x,by=y,ba=a+(r()<.5?-1:1)*(.35+r()*.6); const bp=[bx,by]; for(let k=0;k<50+r()*200;k+=18){ba+=(r()-.5)*.4;bx+=Math.cos(ba)*18;by+=Math.sin(ba)*18;bp.push(bx,by);} lines.push([bp,.8]); } }
    lines.push([p,1.4]); all.push(smp); }
  for(const R of [55,100,160,240,340,470]) for(let i=0;i<rays;i++){ if(r()>.72) continue;
    const A=all[i].find(q=>q[2]>=R*(.88+r()*.24)), B=all[(i+1)%rays].find(q=>q[2]>=R*(.88+r()*.24)); if(!A||!B) continue;
    lines.push([[A[0],A[1],(A[0]+B[0])/2+(r()-.5)*10,(A[1]+B[1])/2+(r()-.5)*10,B[0],B[1]],.9]); }
  g.strokeStyle=color; if(glow){g.shadowColor=glow; g.shadowBlur=6;}
  for(const [p,w] of lines){ g.lineWidth=w; g.beginPath(); g.moveTo(p[0],p[1]); for(let i=2;i<p.length;i+=2) g.lineTo(p[i],p[i+1]); g.stroke(); }
  g.globalCompositeOperation='destination-in';
  const gr=g.createRadialGradient(cx,cy,0,cx,cy,Math.max(W,H)*.75); gr.addColorStop(0,'#000'); gr.addColorStop(.5,'rgba(0,0,0,.5)'); gr.addColorStop(1,'rgba(0,0,0,.08)');
  g.fillStyle=gr; g.fillRect(0,0,W,H);
}`;

const BASE_CSS = `
*{margin:0;padding:0;box-sizing:border-box}
body{width:1200px;height:630px;overflow:hidden;background:#05070a;color:#e8f0f4;font-family:Bahnschrift,"Segoe UI",sans-serif}
.k{font-weight:600;letter-spacing:.34em;text-transform:uppercase;font-size:17px}
.noise{position:absolute;inset:0;opacity:.07;background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 0.9 0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>")}
`;

function ogStudioHtml() {
  return `<!doctype html><html><head><meta charset="utf-8"><style>${BASE_CSS}
.bg{position:absolute;inset:0;background:#0f0d0a}
canvas{position:absolute;inset:0}
.ring{position:absolute;left:31px;top:50px;width:530px;height:530px;border:2px solid #d0643f;border-radius:50%;opacity:.55}
.em{position:absolute;left:-4px;top:15px}
.txt{position:absolute;left:520px;top:0;bottom:0;display:flex;flex-direction:column;justify-content:center;gap:0}
.studios{color:#d0643f;margin-top:22px;font-size:20px;letter-spacing:.62em}
.tag{margin-top:46px;font-size:46px;font-weight:700;font-stretch:87.5%;text-transform:uppercase;line-height:1;letter-spacing:-.005em;color:#ece6da}
.sub{margin-top:18px;font-family:"Segoe UI",sans-serif;font-size:21px;color:#b2a998}
.rule{position:absolute;left:520px;right:80px;bottom:70px;height:1px;background:linear-gradient(90deg,rgba(208,100,63,.6),transparent)}
</style></head><body>
<div class="bg"></div><canvas id="c"></canvas><div class="ring"></div>
<div class="em">${emblem(600)}</div>
<div class="txt">${wm(64, '#ece6da')}<div class="k studios">Studios</div><div class="tag">Games forged in black ice</div><div class="sub">Independent studio · brutal, physics-driven multiplayer action</div></div>
<div class="rule"></div><div class="noise"></div>
<script>${CRACKS}; cracks(document.getElementById('c'),296,305,1200,630,90210,'rgba(222,210,188,.32)');</script>
</body></html>`;
}

function ogGameHtml() {
  return `<!doctype html><html><head><meta charset="utf-8"><style>${BASE_CSS}
.art{position:absolute;right:0;top:-35px;width:700px;height:700px;background:url('${fileUrl('_src/source/hockey-zombie-keyart-source.jpg')}') center/cover}
.fade{position:absolute;inset:0;background:linear-gradient(90deg,#05070a 38%,rgba(5,7,10,.9) 48%,rgba(5,7,10,.25) 70%,rgba(5,7,10,0) 85%),linear-gradient(0deg,rgba(5,7,10,.7),transparent 30%)}
.glow{position:absolute;left:-200px;top:100px;width:900px;height:500px;background:radial-gradient(closest-side,rgba(150,255,80,.12),transparent)}
.txt{position:absolute;left:72px;top:74px;width:620px}
.kick{color:#b6ff5c;display:flex;align-items:center;gap:16px}.kick:before{content:"";width:40px;height:1px;background:currentColor}
h1{margin-top:28px;font-size:96px;font-weight:700;font-stretch:87.5%;line-height:.86;text-transform:uppercase;letter-spacing:-.01em;background:linear-gradient(180deg,#fff,#d9f3c6);-webkit-background-clip:text;color:transparent}
.tl{margin-top:26px;color:#b6ff5c;font-size:24px;font-weight:600;letter-spacing:.24em;text-transform:uppercase}
.chips{display:flex;gap:10px;margin-top:30px}
.chip{border:1px solid rgba(170,214,236,.3);padding:8px 14px;font-size:15px;font-weight:600;letter-spacing:.18em;text-transform:uppercase;color:#cbd6dd}
.chip.live{border-color:rgba(255,77,94,.6);background:rgba(255,77,94,.12);color:#fff;display:flex;align-items:center;gap:10px}.chip.live:before{content:"";width:8px;height:8px;border-radius:50%;background:#ff4d5e}
.by{position:absolute;left:72px;bottom:46px;display:flex;align-items:center;gap:14px}
.by .e{width:40px;height:66px;display:grid;place-items:center}
.by .s{color:#8fdcff;font-size:13px;letter-spacing:.5em;font-weight:600}
</style></head><body>
<div class="art"></div><div class="glow"></div><div class="fade"></div>
<div class="txt"><div class="k kick">A Deadglaze Studios game</div><h1>Hockey<br>Zombie<br>Multiplayer</h1><div class="tl">Hockey. Zombies. No rules.</div>
<div class="chips"><span class="chip live">In development</span><span class="chip">PC</span><span class="chip">1v1 Online</span></div></div>
<div class="by"><div class="e">${emblem(66)}</div>${wm(20)}<span class="s">STUDIOS</span></div>
<div class="noise"></div>
</body></html>`;
}

// zoom: skull height relative to the tile; y: which point of the skull (0 top, 1 bottom) sits in the middle.
// Tiny icons zoom into the face, otherwise the eyes and teeth turn to mush.
function iconHtml(size, { zoom, y = 0.5, radius, filter = 'none' }) {
  const n = size * zoom;
  return `<!doctype html><html><head><style>*{margin:0}html,body{width:${size}px;height:${size}px;background:transparent;overflow:hidden}
.t{width:${size}px;height:${size}px;border-radius:${radius * size}px;background:#14110d;position:relative;overflow:hidden}
img{position:absolute;left:${(size - n) / 2}px;top:${size / 2 - n * y}px;filter:${filter}}</style></head>
<body><div class="t">${emblem(n)}</div></body></html>`;
}

function icoFromPngs(pngs) {
  // ICO container with embedded PNG images (supported since Windows Vista and by all browsers).
  const header = Buffer.alloc(6);
  header.writeUInt16LE(0, 0); header.writeUInt16LE(1, 2); header.writeUInt16LE(pngs.length, 4);
  const dir = Buffer.alloc(16 * pngs.length);
  let offset = 6 + dir.length;
  pngs.forEach(({ size, data }, i) => {
    const o = i * 16;
    dir.writeUInt8(size >= 256 ? 0 : size, o); dir.writeUInt8(size >= 256 ? 0 : size, o + 1);
    dir.writeUInt8(0, o + 2); dir.writeUInt8(0, o + 3);
    dir.writeUInt16LE(1, o + 4); dir.writeUInt16LE(32, o + 6);
    dir.writeUInt32LE(data.length, o + 8); dir.writeUInt32LE(offset, o + 12);
    offset += data.length;
  });
  return Buffer.concat([header, dir, ...pngs.map((p) => p.data)]);
}

try {
  await send('Page.enable');
  await send('Runtime.enable');

  const save = async (rel, dataUrl) => { await fs.writeFile(path.join(ROOT, rel), Buffer.from(dataUrl.split(',')[1], 'base64')); console.log('  ' + rel); };
  if (process.argv[2] !== 'brand') {
  console.log('Key art:');
  await open(`<!doctype html><body style="margin:0"><img id="i" src="${fileUrl('_src/source/hockey-zombie-keyart-source.jpg')}"></body>`, 400, 400);
  const outs = await evaluate(`(async () => {
    const img = document.getElementById('i'); await img.decode();
    const enc = (w, type, q) => { const c = document.createElement('canvas'); c.width = w; c.height = Math.round(img.naturalHeight * w / img.naturalWidth);
      const g = c.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(img, 0, 0, c.width, c.height); return c.toDataURL(type, q); };
    return { jpg1024: enc(1024, 'image/jpeg', 0.86), webp1024: enc(1024, 'image/webp', 0.82), webp640: enc(640, 'image/webp', 0.8) };
  })()`);
  await save('assets/img/hockey-zombie-keyart-1024.jpg', outs.jpg1024);
  await save('assets/img/hockey-zombie-keyart-1024.webp', outs.webp1024);
  await save('assets/img/hockey-zombie-keyart-640.webp', outs.webp640);
  }

  console.log('Emblem:');
  await open(`<!doctype html><body style="margin:0"><img id="i" src="${SKULL}"></body>`, 400, 400);
  const em = await evaluate(`(async () => {
    const img = document.getElementById('i'); await img.decode(); const N = img.naturalWidth;
    const enc = (w, h, sx, sw, q) => { const c = document.createElement('canvas'); c.width = w; c.height = h;
      const g = c.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(img, sx, 0, sw, N, 0, 0, w, h); return c.toDataURL('image/webp', q); };
    return { l: enc(1120, 1120, 0, N, 0.86), m: enc(640, 640, 0, N, 0.86), s: enc(${Math.round(360 * EMBLEM_RATIO)}, 360, N * ${(1 - EMBLEM_RATIO) / 2}, N * ${EMBLEM_RATIO}, 0.9) };
  })()`);
  await save('assets/brand/skull-1120.webp', em.l);
  await save('assets/brand/skull-640.webp', em.m);
  await save('assets/brand/skull-small.webp', em.s);

  console.log('Icons:');
  const ico = [];
  for (const size of [16, 32, 48]) {
    await open(iconHtml(size, { zoom: 1.4, y: 0.5, radius: 0.2, filter: 'brightness(1.3) contrast(1.1) saturate(1.3)' }), size, size, true);
    ico.push({ size, data: await shot(`_src/.tmp/icon-${size}.png`, size, size) });
  }
  await fs.writeFile(path.join(ROOT, 'favicon.ico'), icoFromPngs(ico));
  console.log('  favicon.ico');
  await open(iconHtml(180, { zoom: 0.96, radius: 0 }), 180, 180);
  await shot('assets/brand/apple-touch-icon.png', 180, 180);
  for (const size of [192, 512]) {
    await open(iconHtml(size, { zoom: 0.94, radius: 0.22 }), size, size, true);
    await shot(`assets/brand/icon-${size}.png`, size, size);
  }
  await open(iconHtml(512, { zoom: 0.76, radius: 0 }), 512, 512);
  await shot('assets/brand/icon-maskable-512.png', 512, 512);

  console.log('Open Graph:');
  await open(ogStudioHtml(), 1200, 630);
  await shot('assets/og/og-studio.jpg', 1200, 630, 'jpeg', 88);
  await open(ogGameHtml(), 1200, 630);
  await shot('assets/og/og-hockey-zombie.jpg', 1200, 630, 'jpeg', 88);
} finally {
  ws.close();
  chrome.kill();
  await fs.rm(path.join(ROOT, '_src/.tmp'), { recursive: true, force: true });
  await sleep(300);
  await fs.rm(TMP, { recursive: true, force: true }).catch(() => {});
}
