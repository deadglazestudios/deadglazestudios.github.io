// Бесшовная текстура шума 256x256: R облака, G прожилки, B клетки, A мелкое зерно.
export function noiseTexture(gl) {
  const N = 256, data = new Uint8Array(N * N * 4);
  let seed = 1337;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const lattice = (n) => Float32Array.from({ length: n * n }, rnd);
  const value = (g, n, x, y) => {
    const xi = Math.floor(x), yi = Math.floor(y); let fx = x - xi, fy = y - yi;
    fx = fx * fx * fx * (fx * (fx * 6 - 15) + 10); fy = fy * fy * fy * (fy * (fy * 6 - 15) + 10);
    const a = g[(yi % n) * n + (xi % n)], b = g[(yi % n) * n + ((xi + 1) % n)];
    const c = g[((yi + 1) % n) * n + (xi % n)], d = g[((yi + 1) % n) * n + ((xi + 1) % n)];
    return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy;
  };
  const fbm = (base, oct) => {
    const gs = []; for (let i = 0, n = base; i < oct; i++, n *= 2) gs.push([lattice(n), n]);
    return (u, v) => { let s = 0, a = 0.5, t = 0; for (const [g, n] of gs) { s += a * value(g, n, u * n, v * n); t += a; a *= 0.55; } return s / t; };
  };
  const f1 = fbm(4, 6), f2 = fbm(5, 4), f3 = fbm(32, 3), warp = fbm(4, 4);
  const C = 12, pts = Array.from({ length: C * C }, () => [rnd(), rnd()]);
  const cell = (u, v) => {
    const x = u * C, y = v * C, xi = Math.floor(x), yi = Math.floor(y); let m = 9;
    for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) {
      const p = pts[((yi + j + C) % C) * C + ((xi + i + C) % C)];
      m = Math.min(m, Math.hypot(xi + i + p[0] - x, yi + j + p[1] - y));
    }
    return 1 - Math.min(m, 1);
  };
  const ch = [0, 1, 2, 3].map(() => new Float32Array(N * N));
  for (let y = 0, i = 0; y < N; y++) for (let x = 0; x < N; x++, i++) {
    const u = x / N, v = y / N, w = warp(u, v);
    ch[0][i] = f1(u, v);
    ch[1][i] = f2((u + w * 0.25 + 1) % 1, (v + w * 0.25 + 1) % 1);
    ch[2][i] = cell((u + w * 0.08) % 1, (v + w * 0.08) % 1);
    ch[3][i] = f3(u, v);
  }
  ch.forEach((c, k) => {
    let lo = 9, hi = -9; for (const v of c) { if (v < lo) lo = v; if (v > hi) hi = v; }
    for (let i = 0; i < c.length; i++) data[i * 4 + k] = 255 * (c[i] - lo) / (hi - lo);
  });
  const t = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, t);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, N, N, 0, gl.RGBA, gl.UNSIGNED_BYTE, data);
  gl.generateMipmap(gl.TEXTURE_2D);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
  return t;
}

