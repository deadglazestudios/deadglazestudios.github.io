// Deadglaze intro: sound design v3 (6 s, 48 kHz stereo).
// Procedural score; the cracks and the slab break use CC0 field recordings from Freesound
// (snippets in ./sfx-samples, sources in ./sfx-samples/CREDITS.md).
// Renders stems with per-stem reverb sends and writes:
//   dry.wav   the dry mix
//   send.wav  the reverb send bus (convolved with ir.wav by ffmpeg afir)
//   ir.wav    a cold hall impulse response
// Usage: node deadglaze-intro-sfx.mjs <outDir>
// Picture cues (from deadglaze-intro.html): ice forms 0.45-1.75 · skull rises 1.0-2.35 (recognisable ~1.6)
// impacts 2.0 / 2.17 / 2.28 · slab gives way 2.42 · DEADGLAZE 2.86 · glint 3.56 · darkness 4.5-5.75 · black 6.0
// Musical centre: D (36.7 / 73.4 Hz). Signature: an icy A5 -> D5 fall over a D resonance.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// ------------------------------------------------------------------ recorded snippets (16-bit PCM wav, 48 kHz)
const SAMPLE_DIR = path.join(path.dirname(fileURLToPath(import.meta.url)), 'sfx-samples');
function loadWav(name) {
  const b = fs.readFileSync(path.join(SAMPLE_DIR, name + '.wav'));
  let o = 12, ch = 1, data = null;
  while (o < b.length) {
    const id = b.toString('ascii', o, o + 4), sz = b.readUInt32LE(o + 4);
    if (id === 'fmt ') ch = b.readUInt16LE(o + 10);
    if (id === 'data') { data = b.subarray(o + 8, o + 8 + sz); break; }
    o += 8 + sz + (sz & 1);
  }
  const n = data.length / 2 / ch, L = new Float32Array(n), R = new Float32Array(n);
  let pk = 1e-9;
  for (let i = 0; i < n; i++) {
    L[i] = data.readInt16LE(i * ch * 2) / 32768;
    R[i] = ch > 1 ? data.readInt16LE(i * ch * 2 + 2) / 32768 : L[i];
    pk = Math.max(pk, Math.abs(L[i]), Math.abs(R[i]));
  }
  for (let i = 0; i < n; i++) { L[i] /= pk; R[i] /= pk; }   // peak-normalised; placement sets the level
  return { L, R, n };
}
const SAMPLES = {};
const smp = (name) => (SAMPLES[name] ??= loadWav(name));
// every snippet starts 30 ms before its onset, so `t` is when the crack is heard
function place(s, name, t, gain, pan = 0, { width = 1, rate = 1 } = {}) {
  const w = smp(name), st = Math.round((t - 0.03) * 48000);
  const gl = Math.cos((clamp(pan, -1, 1) + 1) * Math.PI / 4) * 1.414, gr = Math.sin((clamp(pan, -1, 1) + 1) * Math.PI / 4) * 1.414;
  const len = Math.floor(w.n / rate);
  for (let k = 0; k < len; k++) {
    const p = k * rate, i0 = Math.floor(p), fr = p - i0, i1 = Math.min(w.n - 1, i0 + 1);
    const l = w.L[i0] * (1 - fr) + w.L[i1] * fr, r = w.R[i0] * (1 - fr) + w.R[i1] * fr;
    const m = (l + r) / 2, sd = (l - r) / 2 * width;
    s.addLR(st + k, (m + sd) * gain * gl, (m - sd) * gain * gr);
  }
}

const SR = 48000, LEN = 6.0, N = Math.round(SR * LEN);
const out = process.argv[2] || '.';
const TAU = Math.PI * 2;
let seed = 1234567;
const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
const nz = () => rnd() * 2 - 1;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const at = (t) => Math.round(t * SR);
const onePoleLP = (fc) => { const a = Math.exp(-TAU * fc / SR); let y = 0; return (x) => (y = (1 - a) * x + a * y); };
const svf = () => { let lp = 0, bp = 0; return (x, fc, q) => { const f = 2 * Math.sin(Math.PI * Math.min(fc, SR / 6) / SR); const hp = x - lp - bp / q; bp += f * hp; lp += f * bp; return { lp, bp, hp }; }; };
const D1 = 36.71, D2 = 73.42, A2 = 110, D5 = 587.33, A5 = 880;

// ------------------------------------------------------------------ stems and the reverb send bus
const DRY_L = new Float32Array(N), DRY_R = new Float32Array(N), SEND_L = new Float32Array(N), SEND_R = new Float32Array(N);
const stem = (gain, send) => ({
  gain, send,
  add(i, v, pan = 0) {
    if (i < 0 || i >= N) return;
    const p = clamp(pan, -1, 1), gl = Math.cos((p + 1) * Math.PI / 4) * 1.414, gr = Math.sin((p + 1) * Math.PI / 4) * 1.414;
    const l = v * gl * this.gain, r = v * gr * this.gain;
    DRY_L[i] += l; DRY_R[i] += r; SEND_L[i] += l * this.send; SEND_R[i] += r * this.send;
  },
  addLR(i, l, r) {
    if (i < 0 || i >= N) return;
    DRY_L[i] += l * this.gain; DRY_R[i] += r * this.gain; SEND_L[i] += l * this.gain * this.send; SEND_R[i] += r * this.gain * this.send;
  },
});
const AMB = stem(1.0, 0.35);      // drone, rumble, frozen wind, distant ice
const ICE = stem(1.0, 0.4);       // formation: shimmer, particles, creaks, resonance, reverse swell
const PULSE = stem(1.0, 0.3);     // the skull: pulse, activation
const CRACK = stem(1.4, 0.22);    // impacts: layered cracks
const HIT = stem(1.45, 0.45);      // the slab gives way: suction, sub, bass hit, shatter
const DEBRIS = stem(0.8, 0.35);   // shards and crystalline debris
const LOGO = stem(1.0, 0.5);      // DEADGLAZE strike, metallic resonance, glint
const SIG = stem(1.0, 0.6);       // the closing signature and dark tail

// ------------------------------------------------------------------ building blocks
// a tiny ice tick: particles, debris, crackle (bright < 1 is darker and heavier)
function tick(s, t, amp, pan, bright = 1) {
  const f = (2200 + rnd() * 4600) * bright, f2 = f * (1.47 + rnd() * 0.3);
  const dec = 0.004 + rnd() * 0.012, n = at(dec * 6), st = at(t);
  for (let k = 0; k < n; k++) {
    const tt = k / SR, e = Math.exp(-tt / dec);
    const v = (Math.sin(TAU * f * tt) * 0.7 + Math.sin(TAU * f2 * tt) * 0.3) * e + (k < 24 ? nz() * (1 - k / 24) * 0.8 : 0);
    s.add(st + k, v * amp, pan);
  }
}
// the frozen-lake chirp: kept from v1, used sparingly as part of the identity
function pew(s, t, amp, pan, f0 = 5200, f1 = 260, dur = 0.16) {
  const st = at(t), n = at(dur * 1.6);
  let ph = 0;
  for (let k = 0; k < n; k++) {
    const tt = k / SR, u = clamp(tt / dur), f = f0 * Math.pow(f1 / f0, Math.pow(u, 0.55));
    ph += TAU * f / SR;
    s.add(st + k, Math.sin(ph) * Math.min(1, tt / 0.0015) * Math.exp(-tt / (dur * 0.42)) * amp, pan);
  }
}
// pitch-dropping sine thump (sub impacts, pulses)
function thump(s, t, amp, f0, f1, drop, decay, attack = 0.003, pan = 0) {
  const st = at(t);
  let ph = 0;
  for (let k = 0; k < at(decay * 6); k++) {
    const tt = k / SR, f = f1 + (f0 - f1) * Math.exp(-tt / drop);
    ph += TAU * f / SR;
    s.add(st + k, Math.sin(ph) * Math.min(1, tt / attack) * Math.exp(-tt / decay) * amp, pan);
  }
}
// inharmonic bell / struck-metal / ice tone
function bell(s, t, amp, partials, pan = 0, attack = 0.004, vib = 0.4) {
  const st = at(t);
  for (const [f, d, a] of partials) {
    const ph = rnd() * TAU;
    for (let k = 0; k < at(d * 5); k++) {
      const tt = k / SR, e = Math.min(1, tt / attack) * Math.exp(-tt / d);
      s.add(st + k, Math.sin(TAU * f * tt + ph + vib * Math.sin(TAU * 4.5 * tt)) * e * a * amp, pan);
    }
  }
}
// render a sound forward into a buffer, then lay it in reversed so it ENDS at `end`
function reversed(s, end, len, gen, pan = 0) {
  const n = at(len), buf = new Float32Array(n);
  gen(buf, n);
  const st = at(end) - n;
  for (let k = 0; k < n; k++) {
    const fade = Math.min(1, (n - 1 - k) / at(0.004));   // no click at the end of the swell
    s.add(st + k, buf[n - 1 - k] * fade, pan);
  }
}

// ------------------------------------------------------------------ 1. AMBIENCE: drone, rumble, frozen wind (continuous)
{
  const lpA = svf(), lpB = svf(), rum = onePoleLP(55), rum2 = onePoleLP(55);
  const wL = svf(), wR = svf(), gL = svf(), gR = svf(), gL2 = svf(), gR2 = svf();
  let p1 = 0, p2 = 0, p3 = 0, p4 = 0;
  const saw = (p) => 2 * (p / TAU - Math.floor(p / TAU + 0.5));
  const windSpeed = (t) => (t < 2.3 ? 0 : t < 2.9 ? Math.pow((t - 2.3) / 0.6, 2) : t < 3.6 ? 1 : 1 - 0.73 * smooth(3.6, 4.8, t));
  for (let i = 0; i < N; i++) {
    const t = i / SR;
    // the drone: something large and cold below the surface. It grows until the slab breaks,
    // ducks under the impact, settles under the logo, then hands over to the signature.
    const dAmp = 0.5 * smooth(0.0, 0.9, t) + 0.2 * smooth(0.9, 2.4, t)
      - 0.35 * smooth(2.42, 2.6, t) * (1 - smooth(2.6, 3.4, t))
      - 0.25 * smooth(3.4, 4.7, t) - 0.25 * smooth(4.7, 5.9, t);
    const cutoff = 70 + 260 * smooth(0, 2.4, t) - 140 * smooth(3.0, 4.8, t) + 25 * Math.sin(t * 1.3);
    p1 += TAU * D2 * 0.997 / SR; p2 += TAU * D2 * 1.004 / SR; p3 += TAU * D1 / SR; p4 += TAU * A2 * 1.002 / SR;
    const src = saw(p1) + saw(p2) + 0.6 * saw(p3) + 0.18 * saw(p4);
    const dl = lpA(src, cutoff, 0.8).lp, dr = lpB(src, cutoff * 1.04, 0.8).lp;
    const d = 0.09 * Math.max(0, dAmp);
    // a deep rumble under it: the mass of the ice
    const rAmp = 0.06 * smooth(0, 0.6, t) + 0.05 * smooth(0.6, 2.4, t) - 0.12 * smooth(2.6, 4.0, t) - 0.04 * smooth(4.8, 5.9, t);
    const rl = rum(nz()) * 4 * Math.max(0, rAmp), rr = rum2(nz()) * 4 * Math.max(0, rAmp);
    // frozen wind: barely there, two decorrelated bands drifting across the field
    const wAmp = 0.022 * smooth(0, 0.8, t) * (1 - 0.5 * smooth(4.6, 5.9, t));
    const wf = 900 + 380 * Math.sin(t * 0.9), wf2 = 1100 + 380 * Math.sin(t * 0.7 + 2);
    const wl = wL(nz(), wf, 1.3).bp * wAmp * (1 + 0.4 * Math.sin(t * 1.7)), wr = wR(nz(), wf2, 1.3).bp * wAmp * (1 + 0.4 * Math.sin(t * 1.3 + 1));
    // the gust that carries the steam (picture: 2.3-4.8, left to right); softer than v1, a texture, not an effect
    const v = windSpeed(t) * (1 - smooth(5.0, 5.8, t));
    let gl = 0, gr = 0;
    if (v > 0.001) {
      const g = 0.16 * Math.pow(v, 1.3);
      const pan = clamp(-0.5 + 1.0 * smooth(2.3, 3.8, t), -1, 1);
      const a = gL(nz(), 420 + 800 * v, 1.6).bp + 0.3 * gL2(nz(), 1500 + 1500 * v, 3).bp;
      const b = gR(nz(), 440 + 820 * v, 1.6).bp + 0.3 * gR2(nz(), 1550 + 1500 * v, 3).bp;
      gl = a * g * Math.cos((pan + 1) * Math.PI / 4) * 1.41; gr = b * g * Math.sin((pan + 1) * Math.PI / 4) * 1.41;
    }
    AMB.addLR(i, dl * d + rl + wl + gl, dr * d + rr + wr + gr);
  }
  // distant ice: faint settling ticks far away, mostly reverb
  for (let i = 0; i < 26; i++) {
    const t = 0.1 + rnd() * 1.1;
    const s2 = stem(0.6, 1.6);
    tick(s2, t, 0.03 + rnd() * 0.03, (rnd() - 0.5) * 1.2, 0.45);
  }
}

// ------------------------------------------------------------------ 2. ICE FORMATION (0.45-1.75)
{
  // crystalline shimmer: a cloud of tiny tuned grains (D minor colour), drifting in stereo
  const notes = [1174.7, 1396.9, 1760, 2349.3, 2793.8, 3520, 4698.6];
  for (let i = 0; i < 420; i++) {
    const t = 0.5 + Math.pow(rnd(), 0.9) * 1.5;
    const dens = smooth(0.5, 1.1, t) * (1 - smooth(1.5, 2.05, t));
    if (rnd() > dens) continue;
    const f = notes[Math.floor(rnd() * notes.length)] * (1 + (rnd() - 0.5) * 0.006);
    const dur = 0.06 + rnd() * 0.16, n = at(dur), st = at(t), a = 0.006 + rnd() * 0.012;
    const pan = clamp(Math.sin(t * 2.4 + i) * 0.6, -0.7, 0.7);
    for (let k = 0; k < n; k++) { const w = 0.5 - 0.5 * Math.cos(TAU * k / n); ICE.add(st + k, Math.sin(TAU * f * k / SR) * w * a, pan); }
  }
  // particles: v1's crystallising ticks, a little darker and softer
  for (let i = 0; i < 240; i++) {
    const t = 0.5 + Math.pow(rnd(), 0.75) * 1.3;
    tick(ICE, t, (0.035 + rnd() * 0.06) * smooth(0.45, 1.3, t), (rnd() - 0.5) * 1.3, 0.85 + rnd() * 0.35);
  }
  // low frozen resonance and the heavy creak of the slab setting (centred: the slab is the anchor)
  const res1 = svf(), res2 = svf(), cr = svf();
  let creakPh = 0;
  for (let i = at(0.45); i < at(2.3); i++) {
    const t = i / SR;
    const r = smooth(0.55, 1.25, t) * (1 - smooth(1.5, 2.2, t));
    const x = nz();
    const v = res1(x, 98, 30).bp * 0.5 + res2(x, 147, 26).bp * 0.32;
    let c = 0;
    const form = smooth(0.5, 0.85, t) * (1 - smooth(1.45, 1.9, t));
    if (form > 0) {
      creakPh += TAU * (2.0 + 1.4 * Math.sin(t * 3.1)) / SR;
      const pulses = Math.pow(0.5 + 0.5 * Math.sin(creakPh), 6);
      c = cr(nz() * pulses, 190 + 120 * Math.sin(t * 1.7) + 60 * Math.sin(t * 5.3), 9).bp * 0.6 * form;
    }
    ICE.add(i, v * 0.05 * r + c, 0);
  }
  // the reverse swell: the slab "breathes in" as it becomes solid, landing at 1.38 on a soft settle
  reversed(ICE, 1.38, 0.75, (buf, n) => {
    const f = svf();
    for (let k = 0; k < n; k++) {
      const tt = k / SR, e = Math.exp(-tt / 0.22);
      buf[k] = (f(nz(), 1800 - 900 * (k / n), 1.2).bp * 0.5
        + Math.sin(TAU * D5 * tt) * 0.12 + Math.sin(TAU * A5 * 1.003 * tt) * 0.08 + Math.sin(TAU * 1174.7 * tt) * 0.06) * e * 0.35;
    }
  });
  bell(ICE, 1.38, 0.05, [[D5, 0.5, 0.5], [A5, 0.4, 0.35], [1174.7 * 1.01, 0.3, 0.25], [2637, 0.18, 0.15]], 0, 0.01, 0.1);
  thump(ICE, 1.38, 0.12, 90, 55, 0.05, 0.12, 0.01);
}

// ------------------------------------------------------------------ 3. THE SKULL (visible ~1.6)
{
  // a deep pulse as the skull becomes readable, and a softer echo leading into the cracks
  thump(PULSE, 1.6, 0.3, 58, 40, 0.06, 0.22, 0.025);
  thump(PULSE, 1.6, 0.1, 116, 82, 0.05, 0.1, 0.02);       // upper body: audible on small speakers
  thump(PULSE, 1.86, 0.18, 54, 39, 0.06, 0.2, 0.025);
  thump(PULSE, 1.86, 0.06, 110, 80, 0.05, 0.09, 0.02);
  // crystalline activation: a short rising cold tone as the eyes catch the light
  {
    const st = at(1.58), n = at(0.26);
    let ph = 0, ph2 = 0;
    for (let k = 0; k < n; k++) {
      const tt = k / SR, u = tt / 0.26, f = 880 * Math.pow(2, u);
      ph += TAU * f / SR; ph2 += TAU * f * 2.01 / SR;
      const e = Math.sin(Math.PI * clamp(u)) * (0.6 + 0.4 * Math.sin(TAU * 18 * tt));
      PULSE.add(st + k, (Math.sin(ph) + 0.35 * Math.sin(ph2)) * e * 0.035, 0);
    }
    bell(PULSE, 1.82, 0.05, [[1760, 0.35, 0.5], [2637 * 1.004, 0.25, 0.3], [3520, 0.18, 0.2]], 0, 0.006, 0.15);
  }
  // internal stress: the jaw clench creak and a few small pops inside the ice
  const cr = svf();
  for (let i = at(1.6); i < at(2.2); i++) {
    const t = i / SR, jaw = Math.exp(-Math.pow((t - 1.9) / 0.09, 2));
    PULSE.add(i, cr(nz() * Math.pow(0.5 + 0.5 * Math.sin(TAU * 31 * t), 8), 330, 12).bp * 0.45 * jaw, 0.05);
  }
  for (const t of [1.24, 1.47, 1.66, 1.79, 1.93]) { tick(PULSE, t, 0.14, (rnd() - 0.5) * 0.8, 0.7); }
}

// ------------------------------------------------------------------ 4. CRACKS (2.0 / 2.17 / 2.28): four layers each, from recordings
// [sharp, fracture, crunches] per impact; different takes so the three cracks are not copies
const CRACK_TAKES = [
  ['sharp-a', 'fracture-a', ['crunch-a', 'crunch-c', 'crunch-b']],
  ['sharp-b', 'fracture-b', ['crunch-b', 'crunch-a']],
  ['sharp-c', 'fracture-a', ['crunch-c', 'crunch-b']],
];
let crackNo = 0;
function crack(t, s, pan) {
  const [sharp, fracture, crunches] = CRACK_TAKES[crackNo++];
  // 1. the sharp initial crack (recorded)
  place(CRACK, sharp, t, 0.72 * s, pan, { width: 0.5 });
  // 2. the structural fracture: a recorded lake-ice fracture, pitched down a touch for weight, plus a sub under it
  place(CRACK, fracture, t + 0.004, 0.78 * s, pan * 0.5, { width: 0.6, rate: 0.9 });
  thump(CRACK, t, 0.4 * s, 110, 56, 0.03, 0.12, 0.002, pan * 0.2);
  pew(CRACK, t + 0.006, 0.1 * s, pan + 0.1);   // the frozen-lake chirp: a quiet thread of identity
  // 3. secondary cracks following the branches (recorded crunches)
  crunches.forEach((c, j) => {
    const tj = t + 0.06 + j * 0.05 + rnd() * 0.05, pj = clamp(pan + (j % 2 ? 0.35 : -0.35) * (0.6 + rnd() * 0.4), -0.8, 0.8);
    place(CRACK, c, tj, (0.34 - 0.06 * j) * s, pj, { width: 0.7, rate: 0.95 + rnd() * 0.1 });
  });
  // 4. crystalline debris along the line: a recorded crackle run plus a few fine ticks
  place(DEBRIS, 'crackle-run', t + 0.03, 0.28 * s, clamp(pan * 1.3, -0.8, 0.8), { width: 0.8 });
  for (let i = 0; i < 22 * s; i++) {
    const u = Math.pow(rnd(), 1.8);
    tick(DEBRIS, t + 0.015 + u * (0.3 + 0.2 * s), (0.08 + rnd() * 0.1) * s * (1 - 0.7 * u), clamp(pan + (rnd() - 0.5) * 0.9 * (0.3 + u), -0.85, 0.85), 0.65 + rnd() * 0.5);
  }
}
crack(2.0, 1.0, -0.05);
crack(2.17, 0.72, -0.4);
crack(2.28, 0.62, 0.35);

// ------------------------------------------------------------------ 5. THE SLAB GIVES WAY (2.42): the main event, centred
{
  const T = 2.42;
  // reverse suction: the air pulled into the break, rising to a hard stop just before the hit
  reversed(HIT, T - 0.006, 0.34, (buf, n) => {
    const f = svf(), f2 = svf();
    for (let k = 0; k < n; k++) {
      const tt = k / SR, u = k / n, e = Math.exp(-tt / 0.11);
      buf[k] = (f(nz(), 4200 - 3000 * u, 1.1).bp * 0.6 + f2(nz(), 300 - 180 * u, 1.4).bp * 0.5) * e * 0.55;
    }
  });
  reversed(HIT, T - 0.006, 0.3, (buf, n) => { for (let k = 0; k < n; k++) { const tt = k / SR; buf[k] = Math.sin(TAU * (D2 + 30 * tt) * tt) * Math.exp(-tt / 0.1) * 0.22; } });
  // the low-frequency impact: controlled sub with a body you also hear on laptop speakers
  thump(HIT, T, 1.0, 64, 31, 0.07, 0.45, 0.003);
  thump(HIT, T, 0.32, 150, 92, 0.025, 0.08, 0.002);
  // the dark bass hit: a tonal D under the impact, lightly saturated
  {
    const st = at(T);
    for (let k = 0; k < at(2.4); k++) {
      const tt = k / SR, e = Math.min(1, tt / 0.006) * Math.exp(-tt / 0.55);
      const x = Math.sin(TAU * D1 * tt) * 0.9 + Math.sin(TAU * D2 * tt) * 0.55 + Math.sin(TAU * A2 * tt) * 0.12;
      HIT.add(st + k, Math.tanh(x * 1.3) * 0.32 * e, 0);
    }
  }
  // the break itself: two recorded lake-ice fractures, centred, with the recorded crack tails spreading out
  place(HIT, 'fracture-big', T, 0.95, 0, { width: 0.5, rate: 0.92 });
  place(HIT, 'fracture-big2', T + 0.05, 0.45, 0.1, { width: 0.8 });
  place(HIT, 'crack-tail', T + 0.02, 0.3, -0.15, { width: 1 });
  place(DEBRIS, 'shatter-tail', T + 0.06, 0.42, 0.1, { width: 1 });
  // the icy shatter: a bright crash plus a burst of fragments (mixed with darker shards so it is ice, not glass)
  {
    const hp = svf(), st = at(T);
    for (let k = 0; k < at(0.6); k++) {
      const tt = k / SR;
      HIT.add(st + k, hp(nz(), 3000, 0.7).hp * Math.min(1, tt / 0.001) * Math.exp(-tt / 0.07) * 0.2, (rnd() - 0.5) * 0.3);
    }
    for (let i = 0; i < 70; i++) {
      const u = Math.pow(rnd(), 2.2);
      tick(HIT, T + 0.002 + u * 0.28, (0.12 + rnd() * 0.22) * (1 - 0.6 * u), (rnd() - 0.5) * 1.1, 0.55 + rnd() * 0.7);
    }
    pew(HIT, T + 0.004, 0.16, 0.05, 4800, 200, 0.22);
  }
  // crystalline debris scattering wide, slowing down, with a few late bounces
  for (let i = 0; i < 380; i++) {
    const u = Math.pow(rnd(), 1.35), t = T + 0.05 + u * 1.0;
    tick(DEBRIS, t, (0.03 + rnd() * 0.08) * (1 - 0.85 * u), (rnd() - 0.5) * 1.6, 0.7 + rnd() * 0.55);
  }
  // a subtle atmospheric tail: frost hanging in the air after the break
  {
    const f = svf(), g = svf();
    for (let i = at(T); i < at(3.9); i++) {
      const t = i / SR, e = smooth(T, T + 0.06, t) * Math.exp(-(t - T) / 0.55);
      const x = f(nz(), 2600 - 1200 * smooth(T, 3.6, t), 0.8).bp * 0.12 + g(nz(), 420, 1).bp * 0.08;
      HIT.add(i, x * e, Math.sin(t * 3) * 0.3);
    }
  }
}

// ------------------------------------------------------------------ 6. DEADGLAZE (2.86) and the logo settling (3.4-4.7)
{
  // the wordmark lands: v1's cold metallic strike, a step back so the slab break stays the main hit
  bell(LOGO, 2.86, 0.6, [[196, 0.9, 0.4], [523.3, 1.3, 0.38], [987, 0.9, 0.22], [1414, 0.7, 0.16], [2297, 0.45, 0.12], [3610, 0.3, 0.08]], 0, 0.006);
  bell(LOGO, 2.86, 0.16, [[98, 0.7, 0.9]], 0, 0.02);
  // metallic resonance that keeps the logo alive: a bowed, slowly beating D/A
  for (let i = at(2.95); i < at(4.9); i++) {
    const t = i / SR, e = smooth(2.95, 3.5, t) * (1 - smooth(4.1, 4.9, t));
    const x = Math.sin(TAU * D5 * t) * (0.6 + 0.4 * Math.sin(TAU * 0.7 * t))
      + Math.sin(TAU * A5 * 1.0015 * t) * 0.45 * (0.6 + 0.4 * Math.sin(TAU * 0.45 * t + 1))
      + Math.sin(TAU * 1318.5 * t) * 0.12;
    LOGO.add(i, x * 0.012 * e, 0);
  }
  // the glint: a crystalline shimmer crossing the letters (v1)
  bell(LOGO, 3.56, 0.24, [[2637, 0.5, 0.5], [3951, 0.4, 0.35], [5274, 0.3, 0.25], [7040, 0.22, 0.15]], -0.45, 0.01);
  bell(LOGO, 3.74, 0.16, [[3136, 0.45, 0.5], [4699, 0.3, 0.3], [6272, 0.25, 0.2]], 0.45, 0.01);
  // faint cold texture: a few last shimmer grains while it holds
  const notes = [2349.3, 2793.8, 3520];
  for (let i = 0; i < 40; i++) {
    const t = 3.2 + rnd() * 1.4, f = notes[i % 3], dur = 0.1 + rnd() * 0.15, n = at(dur), st = at(t), a = 0.004 + rnd() * 0.006;
    for (let k = 0; k < n; k++) LOGO.add(st + k, Math.sin(TAU * f * k / SR) * (0.5 - 0.5 * Math.cos(TAU * k / n)) * a, (rnd() - 0.5) * 1.2);
  }
}

// ------------------------------------------------------------------ 7. THE SIGNATURE (4.7-6.0): resonance, icy fall A5 -> D5, dark tail
{
  // 1. deep bass resonance: swells in, no attack
  for (let i = at(4.6); i < N; i++) {
    const t = i / SR, e = smooth(4.6, 4.95, t) * (1 - smooth(5.3, 5.95, t));
    const x = Math.sin(TAU * D1 * t) * 0.7 + Math.sin(TAU * D2 * t) * 0.5 + Math.sin(TAU * A2 * 0.999 * t) * 0.14 + Math.sin(TAU * 146.8 * t) * 0.06;
    SIG.add(i, x * 0.16 * e, 0);
  }
  // 2. the icy tone: two short struck notes falling a fifth, "dead - glaze"
  const ice = (f) => [[f, 0.55, 0.5], [f * 2.003, 0.38, 0.28], [f * 2.76, 0.26, 0.17], [f * 4.07, 0.18, 0.1], [f * 5.43, 0.12, 0.06]];
  bell(SIG, 4.72, 0.22, ice(A5), 0, 0.004, 0.12);
  bell(SIG, 4.98, 0.3, ice(D5), 0, 0.004, 0.12);
  bell(SIG, 4.98, 0.06, [[D2 * 2, 1.0, 1]], 0, 0.03, 0);
  // 3. dark atmospheric tail: the darkness arriving from the left and settling
  const f = svf(), g = onePoleLP(90), g2 = onePoleLP(90);
  for (let i = at(4.45); i < N; i++) {
    const t = i / SR, e = smooth(4.45, 5.15, t) * (1 - smooth(5.45, 5.95, t));
    const pan = -0.6 + 1.0 * smooth(4.5, 5.6, t);
    const x = f(nz(), 160 + 260 * smooth(4.5, 5.2, t) * (1 - smooth(5.2, 5.8, t)), 0.8).lp * 0.5;
    SIG.addLR(i, (x + g(nz()) * 1.8) * e * Math.cos((pan + 1) * Math.PI / 4) * 1.41, (x + g2(nz()) * 1.8) * e * Math.sin((pan + 1) * Math.PI / 4) * 1.41);
  }
}

// ------------------------------------------------------------------ write
function wav(file, chans) {
  const n = chans[0].length, nc = chans.length, buf = Buffer.alloc(44 + n * nc * 4);
  buf.write('RIFF', 0); buf.writeUInt32LE(36 + n * nc * 4, 4); buf.write('WAVE', 8);
  buf.write('fmt ', 12); buf.writeUInt32LE(16, 16); buf.writeUInt16LE(3, 20); buf.writeUInt16LE(nc, 22);
  buf.writeUInt32LE(SR, 24); buf.writeUInt32LE(SR * nc * 4, 28); buf.writeUInt16LE(nc * 4, 32); buf.writeUInt16LE(32, 34);
  buf.write('data', 36); buf.writeUInt32LE(n * nc * 4, 40);
  let o = 44;
  for (let i = 0; i < n; i++) for (let c = 0; c < nc; c++) { buf.writeFloatLE(chans[c][i], o); o += 4; }
  fs.writeFileSync(file, buf);
}
for (let i = 0; i < N; i++) {   // controlled ends: a breath of fade in, a full fade out to black
  const t = i / SR, g = smooth(0, 0.08, t) * (1 - smooth(5.82, 5.99, t));
  DRY_L[i] *= g; DRY_R[i] *= g; SEND_L[i] *= g; SEND_R[i] *= g;
}
wav(path.join(out, 'dry.wav'), [DRY_L, DRY_R]);
wav(path.join(out, 'send.wav'), [SEND_L, SEND_R]);

// cold hall: 15 ms pre-delay, ~2 s decay, highs die first
const irN = at(2.4), IL = new Float32Array(irN), IR = new Float32Array(irN);
const lpL = onePoleLP(7000), lpR = onePoleLP(7000), lpL2 = onePoleLP(1800), lpR2 = onePoleLP(1800), pre = at(0.015);
for (let k = pre; k < irN; k++) {
  const tt = (k - pre) / SR, e = Math.exp(-tt / 0.38) * Math.min(1, tt / 0.01), mix = Math.min(1, tt / 1.2);
  IL[k] = (lpL(nz()) * (1 - mix) + lpL2(nz()) * 2.2 * mix) * e;
  IR[k] = (lpR(nz()) * (1 - mix) + lpR2(nz()) * 2.2 * mix) * e;
}
wav(path.join(out, 'ir.wav'), [IL, IR]);
console.log('rendered', out);
