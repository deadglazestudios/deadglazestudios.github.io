// Просчитывает лабораторию ZombieNotes (шейдеры в _src/lab/) в файлы для ZombieNotes/lab.js:
//   node _src/render-lab.mjs            всё
//   node _src/render-lab.mjs --poster   только обычная картинка
// Нужны Chrome и нормальная видеокарта.
//   room.webp   пустая комната
//   wet.webp    где пол мокрый (там отражение)
//   body.webp   тело без головы, с прозрачностью
//   head.webp   голова в 9 x 5 поворотах, с прозрачностью
//   depth.webp  глубина тех же 45 голов
//   eyes.webp   где у них глаза (сами глаза рисует lab.js)
//   ../cordyceps-infected.webp  обычная картинка, если сцена не запустилась
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { open } from './lab/chrome.mjs';
const OUT = path.join(path.dirname(fileURLToPath(import.meta.url)), '../ZombieNotes/images/lab');
fs.mkdirSync(OUT, { recursive: true });
const c = await open();
console.log(await c.run('gpu'));
const save = async (name, expr) => {
  const b = Buffer.from(await c.run(expr), 'base64'); fs.writeFileSync(path.join(OUT, name), b);
  console.log(name, Math.round(b.length / 1024), 'KB');
};
// Числа должны совпадать с lab.js
if (!process.argv.includes('--poster')) {
await c.run(`(async () => {
  const { render, pose, blit, cv, b64, src } = bake, W = 900, H = 1200, full = [W, H], all = [0, 0, W, H];
  const CELL = [310, 840, 260, 316], YAW = 9, PITCH = 5, [,, cw, ch] = CELL;
  // Шейдер отдаёт sqrt(свет / 4). В файлы пишем ярче, чтобы сжатие не съело тени.
  const up = (k) => (r, g, b, a) => [r * k, g * k, b * k, a].map((v) => Math.min(v, 1));
  const R = await render('room', src.room, full, all, 16);
  const [rc, rx] = cv(W, H); blit(rx, R, W, H, 0, 0, (r, g, b) => up(1.6)(r, g, b, 1));
  const [wc, wx] = cv(W, H); blit(wx, R, W, H, 0, 0, (r, g, b, a) => [a, a, a, 1]);
  const B = await render('zombie', src.zombie, full, all, 16, pose(0, 0, 1, 0));
  const [bc, bx] = cv(W, H); blit(bx, B, W, H, 0, 0, up(2));
  const [hc, hx] = cv(cw * YAW, ch * PITCH), [dc, dx] = cv(cw * YAW / 2, ch * PITCH / 2), [ec, ex] = cv(cw * YAW, ch * PITCH), hw = cw / 2, hh = ch / 2;
  for (let j = 0; j < PITCH; j++) for (let i = 0; i < YAW; i++) {
    const yaw = (i - 4) * .21, pitch = (j - 2) * .2;
    const C = await render('zombie', src.zombie, full, CELL, 12, pose(yaw, pitch, 2, 0));
    blit(hx, C, cw, ch, i * cw, j * ch, up(2));
    const E = await render('zombie', src.zombie, full, CELL, 8, pose(yaw, pitch, 2, 1));
    blit(ex, E, cw, ch, i * cw, j * ch, (r, g, b, a) => { const v = g * g * a; return [v, v, v, 1]; });
    const D = await render('zombie', src.zombie, full.map((v) => v / 2), CELL.map((v) => v / 2), 1, pose(yaw, pitch, 2, 1));
    blit(dx, D, hw, hh, i * hw, j * hh, (r, g, b, a) => { const v = a > .5 ? r : .55; return [v, v, v, 1]; });
  }
  window.files = { room: await b64(rc, 'image/webp', .86), wet: await b64(wc, 'image/webp', .6), body: await b64(bc, 'image/webp', .86), head: await b64(hc, 'image/webp', .8), depth: await b64(dc, 'image/webp', .93), eyes: await b64(ec, 'image/webp', .8) };
})()`);
for (const n of ['room', 'wet', 'body', 'head', 'depth', 'eyes']) await save(n + '.webp', `files.${n}`);
}
// Обычная картинка: кадр готовой сцены, взгляд прямо
await c.send('Emulation.setDeviceMetricsOverride', { width: 900, height: 1200, deviceScaleFactor: 1, mobile: false });
await c.goto('/poster.html');
await c.run(`new Promise((r) => { const t = setInterval(() => { if (document.querySelector('.is-live')) { clearInterval(t); setTimeout(r, 1500); } }, 50); })`);
fs.writeFileSync(path.join(OUT, '../cordyceps-infected.webp'), Buffer.from(await c.shot(900, 1200), 'base64'));
c.close(); process.exit();
