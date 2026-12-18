// Procedural sound design for the Deadglaze intro (6 s, 48 kHz stereo).
// Writes dry.wav (the mix) and ir.wav (a cold hall impulse response for ffmpeg afir).
import fs from 'node:fs';
import path from 'node:path';

const SR = 48000, LEN = 6.0, N = Math.round(SR * LEN);
const out = process.argv[2] || '.';
const L = new Float32Array(N), R = new Float32Array(N);

let seed = 1234567;
const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
const nz = () => rnd() * 2 - 1;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const TAU = Math.PI * 2;

// simple filters
const onePoleLP = (fc) => { const a = Math.exp(-TAU * fc / SR); let y = 0; return (x) => (y = (1 - a) * x + a * y); };
const svf = () => { let lp = 0, bp = 0; return (x, fc, q) => { const f = 2 * Math.sin(Math.PI * Math.min(fc, SR / 6) / SR); const hp = x - lp - bp / q; bp += f * hp; lp += f * bp; return { lp, bp, hp }; }; };

const add = (i, v, pan = 0) => { if (i < 0 || i >= N) return; const gl = Math.cos((pan + 1) * Math.PI / 4), gr = Math.sin((pan + 1) * Math.PI / 4); L[i] += v * gl * 1.414; R[i] += v * gr * 1.414; };
const at = (t) => Math.round(t * SR);

// ---------------------------------------------------------------- tiny ice tick (crystal forming / crackle)
function tick(t, amp, pan, bright = 1) {
  const f = (2600 + rnd() * 5200) * bright, f2 = f * (1.47 + rnd() * 0.3);
  const dec = 0.004 + rnd() * 0.012, n = at(dec * 6), s = at(t);
  for (let k = 0; k < n; k++) {
    const tt = k / SR, e = Math.exp(-tt / dec);
    const v = (Math.sin(TAU * f * tt) * 0.7 + Math.sin(TAU * f2 * tt) * 0.3) * e + (k < 24 ? nz() * (1 - k / 24) * 0.8 : 0);
    add(s + k, v * amp, pan);
  }
}

// ---------------------------------------------------------------- the frozen-lake "pew": a dispersive chirp falling in pitch
function pew(t, amp, pan, f0 = 5200, f1 = 260, dur = 0.16) {
  const s = at(t), n = at(dur * 1.6);
  let ph = 0;
  for (let k = 0; k < n; k++) {
    const tt = k / SR, u = clamp(tt / dur);
    const f = f0 * Math.pow(f1 / f0, Math.pow(u, 0.55));
    ph += TAU * f / SR;
    const e = Math.min(1, tt / 0.0015) * Math.exp(-tt / (dur * 0.42));
    add(s + k, Math.sin(ph) * e * amp, pan);
  }
}

// ---------------------------------------------------------------- an ice crack: snap + modal ring + low thump + pew + running crackle
function crack(t, s, pan) {
  const st = at(t);
  // the snap: a broadband click with a hard body
  const bp = svf();
  for (let k = 0; k < at(0.03); k++) {
    const tt = k / SR, e = Math.exp(-tt / 0.0045);
    add(st + k, bp(nz(), 3200, 0.9).bp * e * 1.9 * s, pan);
    add(st + k, nz() * Math.exp(-tt / 0.0012) * 0.9 * s, pan);
  }
  // the slab ringing: inharmonic modes of a thick plate
  const modes = [[612, 0.09, 0.35], [1347, 0.06, 0.3], [2290, 0.045, 0.22], [3710, 0.03, 0.18], [5480, 0.02, 0.12]];
  for (const [f, d, a] of modes) {
    const ff = f * (0.93 + rnd() * 0.14), ph = rnd() * TAU;
    for (let k = 0; k < at(d * 6); k++) { const tt = k / SR; add(st + k, Math.sin(TAU * ff * tt + ph) * Math.exp(-tt / d) * a * s, pan); }
  }
  // the weight behind it: a short pitch-dropping thump
  let ph = 0;
  for (let k = 0; k < at(0.45); k++) {
    const tt = k / SR, f = 48 + 70 * Math.exp(-tt / 0.05);
    ph += TAU * f / SR;
    add(st + k, Math.sin(ph) * Math.exp(-tt / 0.14) * Math.min(1, tt / 0.002) * 0.95 * s, pan * 0.3);
  }
  pew(t + 0.006, 0.42 * s, pan + 0.1);
  pew(t + 0.05 + rnd() * 0.03, 0.2 * s, pan - 0.25, 4200, 380, 0.12);
  // the crack running through the ice: a crackle that thins out, panning with the line
  const run = 0.32 + 0.2 * s;
  for (let i = 0; i < 90 * s; i++) {
    const u = Math.pow(rnd(), 1.9), tt = t + 0.01 + u * run;
    tick(tt, (0.32 + rnd() * 0.3) * s * (1 - u * 0.7), clamp(pan + (rnd() - 0.5) * 0.9 * (0.3 + u), -1, 1), 0.7 + rnd() * 0.5);
  }
}

// ---------------------------------------------------------------- noise beds (creak, hiss, wind, tide) rendered per sample
const creakF = svf(), hissF = svf(), windF = svf(), windF2 = svf(), tideF = svf(), rumbleLP = onePoleLP(120), rumbleLP2 = onePoleLP(70);
const windSpeed = (t) => (t < 2.3 ? 0 : t < 2.9 ? Math.pow((t - 2.3) / 0.6, 2) : t < 3.6 ? 1 : 1 - (380 / 520) * smooth(3.6, 4.8, t));
let creakPh = 0, subPh = 0, subPh2 = 0;
for (let i = 0; i < N; i++) {
  const t = i / SR;
  let l = 0, r = 0;

  // room tone: a faint cold air, comes in with the picture
  const room = 0.012 * smooth(0.2, 1.2, t) * (1 - smooth(5.4, 5.9, t));
  const rn = rumbleLP(nz());
  l += rn * room * 6; r += rn * room * 6;

  // ice forming: a groaning creak sweeping through the slab
  const form = smooth(0.45, 0.8, t) * (1 - smooth(1.45, 1.9, t));
  if (form > 0) {
    creakPh += TAU * (2.2 + 1.6 * Math.sin(t * 3.1)) / SR;      // stick-slip rate
    const pulses = Math.pow(0.5 + 0.5 * Math.sin(creakPh), 6);
    const fc = 280 + 220 * Math.sin(t * 1.7) + 120 * Math.sin(t * 5.3);
    const c = creakF(nz() * pulses, fc, 9).bp * 0.8 * form;
    l += c * 0.8; r += c * 1.0;
  }

  // the jaw clench: one tight creak
  const jaw = Math.exp(-Math.pow((t - 1.9) / 0.09, 2));
  if (jaw > 0.001) { const c = creakF(nz() * Math.pow(0.5 + 0.5 * Math.sin(TAU * 31 * t), 8), 420, 12).bp * 0.5 * jaw; l += c; r += c; }

  // the presence under the ice: a low drone that swells as the skull rises
  const drone = smooth(0.9, 2.3, t) * (1 - smooth(2.6, 3.6, t)) * 0.6;
  if (drone > 0) {
    subPh += TAU * 41 / SR; subPh2 += TAU * 41.7 / SR;
    const d = (Math.sin(subPh) + Math.sin(subPh2) * 0.8 + Math.sin(subPh * 2.01) * 0.25) * 0.06 * drone;
    l += d; r += d;
  }

  // the slab giving way: a hiss of shattered frost
  const melt = smooth(2.38, 2.55, t) * (1 - smooth(2.9, 3.6, t));
  if (melt > 0) {
    const h = hissF(nz(), 5200 - 1600 * smooth(2.4, 3.4, t), 0.7).bp * 0.2 * melt;
    l += h * (0.8 + 0.2 * Math.sin(t * 7)); r += h * (0.8 - 0.2 * Math.sin(t * 7));
  }

  // wind: one gust that tracks the steam, left to right
  const v = windSpeed(t) * (1 - smooth(5.3, 5.8, t));
  if (v > 0.001) {
    const w1 = windF(nz(), 380 + 900 * v + 220 * Math.sin(t * 2.3), 1.6).bp;
    const w2 = windF2(nz(), 1400 + 1800 * v + 500 * Math.sin(t * 3.7 + 1), 3.5).bp * 0.35;
    const g = (w1 + w2) * 0.3 * Math.pow(v, 1.3) * (0.85 + 0.15 * Math.sin(t * 5.1));
    const pan = clamp(-0.6 + 1.2 * smooth(2.3, 3.8, t), -1, 1);
    l += g * Math.cos((pan + 1) * Math.PI / 4) * 1.41; r += g * Math.sin((pan + 1) * Math.PI / 4) * 1.41;
  }

  // darkness: a deep tide that rolls in from the left and swallows everything
  const tide = smooth(4.45, 5.2, t) * (1 - smooth(5.55, 5.95, t));
  if (tide > 0) {
    const tn = tideF(nz(), 140 + 420 * smooth(4.5, 5.3, t) * (1 - smooth(5.3, 5.8, t)), 0.9).lp * 1.4 * tide;
    const rb = rumbleLP2(nz()) * 5 * tide;
    const pan = -0.8 + 1.4 * smooth(4.5, 5.6, t);
    const gl = Math.cos((pan + 1) * Math.PI / 4) * 1.41, gr = Math.sin((pan + 1) * Math.PI / 4) * 1.41;
    l += (tn + rb) * gl; r += (tn + rb) * gr;
  }

  L[i] += l; R[i] += r;
}

// ---------------------------------------------------------------- crystals growing as the ice forms (denser as it sets)
for (let i = 0; i < 260; i++) {
  const t = 0.5 + Math.pow(rnd(), 0.75) * 1.3;
  tick(t, 0.05 + rnd() * 0.09 * smooth(0.5, 1.4, t), (rnd() - 0.5) * 1.6, 1.1 + rnd() * 0.4);
}
// a few fine stress pops while the skull rises
for (const t of [1.24, 1.47, 1.63, 1.79, 1.86]) { tick(t, 0.22, (rnd() - 0.5), 0.8); pew(t + 0.002, 0.05, (rnd() - 0.5), 6000, 1400, 0.05); }

// ---------------------------------------------------------------- the three impacts (same times and positions as the picture)
crack(2.0, 1.0, -0.05);
crack(2.17, 0.72, -0.45);
crack(2.28, 0.62, 0.4);

// ---------------------------------------------------------------- the slab gives way: a heavy hit and a shower of shards
{
  const st = at(2.42);
  let ph = 0;
  for (let k = 0; k < at(1.2); k++) {
    const tt = k / SR, f = 34 + 60 * Math.exp(-tt / 0.08);
    ph += TAU * f / SR;
    const v = Math.sin(ph) * Math.exp(-tt / 0.38) * Math.min(1, tt / 0.004) * 0.85;
    add(st + k, v, 0);
  }
  pew(2.425, 0.3, 0.05, 4800, 200, 0.22);
  for (let i = 0; i < 520; i++) {
    const u = Math.pow(rnd(), 1.4), t = 2.42 + u * 0.95;
    tick(t, (0.07 + rnd() * 0.22) * (1 - u * 0.8), (rnd() - 0.5) * 1.9, 0.75 + rnd() * 0.6);
  }
}

// ---------------------------------------------------------------- DEADGLAZE: a cold metallic strike, then a glint
function bell(t, amp, partials, pan = 0, attack = 0.004) {
  const st = at(t);
  for (const [f, d, a] of partials) {
    const ph = rnd() * TAU;
    for (let k = 0; k < at(d * 5); k++) {
      const tt = k / SR;
      const e = Math.min(1, tt / attack) * Math.exp(-tt / d);
      add(st + k, Math.sin(TAU * f * tt + ph + 0.4 * Math.sin(TAU * 4.5 * tt)) * e * a * amp, pan);
    }
  }
}
bell(2.86, 1.0, [[196, 0.9, 0.4], [523.3, 1.3, 0.38], [987, 0.9, 0.22], [1414, 0.7, 0.16], [2297, 0.45, 0.12], [3610, 0.3, 0.08]], 0, 0.006);
bell(2.86, 0.22, [[98, 0.7, 0.9]], 0, 0.02);   // weight under the strike
bell(3.56, 0.3, [[2637, 0.5, 0.5], [3951, 0.4, 0.35], [5274, 0.3, 0.25], [7040, 0.22, 0.15]], -0.5, 0.01);   // the glint, crossing
bell(3.74, 0.2, [[3136, 0.45, 0.5], [4699, 0.3, 0.3], [6272, 0.25, 0.2]], 0.5, 0.01);

// ---------------------------------------------------------------- write
function wav(file, chans, sr) {
  const n = chans[0].length, nc = chans.length, buf = Buffer.alloc(44 + n * nc * 4);
  buf.write('RIFF', 0); buf.writeUInt32LE(36 + n * nc * 4, 4); buf.write('WAVE', 8);
  buf.write('fmt ', 12); buf.writeUInt32LE(16, 16); buf.writeUInt16LE(3, 20); buf.writeUInt16LE(nc, 22);
  buf.writeUInt32LE(sr, 24); buf.writeUInt32LE(sr * nc * 4, 28); buf.writeUInt16LE(nc * 4, 32); buf.writeUInt16LE(32, 34);
  buf.write('data', 36); buf.writeUInt32LE(n * nc * 4, 40);
  let o = 44;
  for (let i = 0; i < n; i++) for (let c = 0; c < nc; c++) { buf.writeFloatLE(chans[c][i], o); o += 4; }
  fs.writeFileSync(file, buf);
}
// gentle fades at both ends
for (let i = 0; i < N; i++) { const t = i / SR; const g = smooth(0, 0.05, t) * (1 - smooth(5.88, 6.0, t)); L[i] *= g; R[i] *= g; }
let peak = 0; for (let i = 0; i < N; i++) peak = Math.max(peak, Math.abs(L[i]), Math.abs(R[i]));
const g = 0.7 / peak; for (let i = 0; i < N; i++) { L[i] *= g; R[i] *= g; }
wav(path.join(out, 'dry.wav'), [L, R], SR);

// cold hall: 2.2 s of decorrelated decaying noise, darker as it fades
const irN = at(2.2), IL = new Float32Array(irN), IR = new Float32Array(irN);
const lpL = onePoleLP(9000), lpR = onePoleLP(9000);
for (let k = 0; k < irN; k++) {
  const tt = k / SR, e = Math.exp(-tt / 0.42) * Math.min(1, tt / 0.012);
  const darken = 1 - Math.min(0.85, tt / 1.6);
  IL[k] = (lpL(nz()) * (1 - darken) + nz() * darken) * e;
  IR[k] = (lpR(nz()) * (1 - darken) + nz() * darken) * e;
}
wav(path.join(out, 'ir.wav'), [IL, IR], SR);
console.log('peak before norm', peak.toFixed(3));
