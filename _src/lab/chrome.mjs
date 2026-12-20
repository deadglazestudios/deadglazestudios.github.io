// Headless Chrome с видеокартой и страницей bake.html. Нужен Chrome (или CHROME=путь).
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const DIR = path.dirname(fileURLToPath(import.meta.url));
const CHROME = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
export async function open(angle = process.env.ANGLE || 'd3d11') {
  const srv = http.createServer((q, r) => {
    const u = q.url.split('?')[0], f = u.startsWith('/ZombieNotes/') ? path.join(DIR, '../..', path.normalize(u)) : path.join(DIR, path.basename(u));
    if (!fs.existsSync(f)) { r.statusCode = 404; r.end(); return; }
    r.setHeader('content-type', { '.js': 'text/javascript', '.webp': 'image/webp', '.css': 'text/css', '.svg': 'image/svg+xml' }[path.extname(f)] || 'text/html; charset=utf-8'); r.end(fs.readFileSync(f));
  });
  await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'lab-')), port = 9800 + Math.floor(Math.random() * 190);
  const ch = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, '--ignore-gpu-blocklist', `--use-angle=${angle}`, '--force_high_performance_gpu', '--disable-gpu-watchdog', '--no-first-run', 'about:blank'], { stdio: 'ignore' });
  let ws; for (let i = 0; i < 100 && !ws; i++) { try { const l = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json(); ws = new WebSocket(l.find((t) => t.type === 'page').webSocketDebuggerUrl); } catch { await sleep(100); } }
  await new Promise((r) => { ws.onopen = r; });
  let id = 0; const wait = new Map();
  ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id) { wait.get(d.id)(d); wait.delete(d.id); } };
  const send = (method, params = {}) => new Promise((r) => { wait.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
  const run = async (expression) => {
    const { result, error } = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (error || result.exceptionDetails) throw new Error(error?.message || result.exceptionDetails.exception?.description);
    return result.result.value;
  };
  const goto = async (p) => {
    await send('Page.navigate', { url: `http://127.0.0.1:${srv.address().port}${p}` });
    for (let i = 0; i < 100 && !(await run('window.ok === true && document.readyState === "complete"')); i++) await sleep(100);
  };
  const shot = async (width, height) => (await send('Page.captureScreenshot', { format: 'webp', quality: 84, clip: { x: 0, y: 0, width, height, scale: 1 } })).result.data;
  await send('Page.enable'); await goto('/bake.html');
  return { run, goto, shot, send, close: () => { ch.kill(); srv.close(); ws.close(); } };
}
