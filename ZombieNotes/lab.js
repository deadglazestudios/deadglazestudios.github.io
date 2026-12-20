/* ZombieNotes: живая лаборатория. Зомби стоит в комнате и смотрит на курсор.
   Сцена нарисована кодом (_src/lab/shaders.js) и заранее просчитана в images/lab/:
   node _src/render-lab.mjs. Здесь только лёгкая часть: повернуть голову, нарисовать глаза,
   добавить отражение в полу, дымку, споры и зерно.
   Нет WebGL2 или видеокарты? Остаётся обычная картинка из <img>. */
(() => {
  'use strict';
  const box = document.querySelector('[data-lab]');
  if (!box || navigator.connection?.saveData) return;
  const BASE = new URL('images/lab/', document.currentScript.src).href;
  const still = 'still' in box.dataset;          // кадр для обычной картинки
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const ASPECT = 3 / 4;
  const canvas = document.createElement('canvas');
  canvas.setAttribute('aria-hidden', 'true');
  let gl;

  /* ================= Шейдеры ================= */
  const VERT = `#version 300 es
  void main(){ vec2 p = vec2((gl_VertexID<<1)&2, gl_VertexID&2); gl_Position = vec4(p*2.-1.,0.,1.); }`;

  const COMMON = `#version 300 es
  precision highp float;
  precision highp int;
  uniform sampler2D uNoise;
  uniform vec2 uRes;
  out vec4 outColor;
  #define sat(x) clamp(x, 0., 1.)
  const vec3 CAM = vec3(0., 1.1, 3.1);
  const float TAN = .385, SHIFT = -.04;
  const vec3 LAMP = vec3(-.52, 2.12, -.95);
  vec3 rayDir(vec2 px){
    vec2 uv = (px * 2. - uRes) / uRes.y;
    return normalize(vec3(uv.x * TAN, uv.y * TAN + SHIFT, -1.));
  }
  float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  `;

  /* ---------- Зомби: тело + голова из четырёх ближайших поворотов ---------- */
  const ZOMBIE = COMMON + `
  uniform sampler2D uBodyT, uHeadT, uDepth, uEyes;
  uniform vec3 uHead;      // поворот, наклон, крен
  uniform vec4 uEye;       // взгляд вбок, вверх, веки, дыхание
  uniform vec2 uSway;
  // Числа совпадают с _src/render-lab.mjs
  const vec2 FULL = vec2(900., 1200.); const vec4 CELL = vec4(310., 840., 260., 316.); const vec2 GRID = vec2(9., 5.), STEP = vec2(.21, .2);
  const vec3 C = vec3(.004, 1.638, .137); const float HS = .128;
  mat3 ry(float a){ float c = cos(a), s = sin(a); return mat3(c, 0., -s, 0., 1., 0., s, 0., c); }
  mat3 rx(float a){ float c = cos(a), s = sin(a); return mat3(1., 0., 0., 0., c, s, 0., -s, c); }
  mat3 rz(float a){ float c = cos(a), s = sin(a); return mat3(c, s, 0., -s, c, 0., 0., 0., 1.); }
  mat3 headM(vec3 h){ return ry(h.x) * rx(-h.y) * rz(h.z); }
  vec2 project(vec3 p){ vec3 d = p - CAM; d /= -d.z; return (vec2(d.x / TAN * 4. / 3., (d.y - SHIFT) / TAN) * .5 + .5) * FULL; }
  vec3 unproject(vec2 px, float z){ vec2 u = (px * 2. - FULL) / FULL.y; return CAM + vec3(u.x * TAN, u.y * TAN + SHIFT, -1.) * (CAM.z - z); }
  vec3 turn(mat3 m, vec3 p){ return mix(p, C + m * (p - C), smoothstep(1.455, 1.54, p.y)); }   // шея внизу не вращается
  vec2 atlas(vec2 px, vec2 id){
    vec2 c = clamp(px - CELL.xy, vec2(2.), CELL.zw - 2.); c.y = CELL.w - c.y;
    return (id + c / CELL.zw) / GRID;
  }
  void main(){
    vec2 px = gl_FragCoord.xy / uRes * FULL;
    float y = px.y / FULL.y, k = smoothstep(.08, .7, y);
    px -= uSway * k * FULL.y;
    vec2 b = px; b.x = 450. + (b.x - 450.) * (1. - .007 * uEye.w * exp(-pow((y - .6) * 9., 2.))); b.y -= uEye.w * 1.1 * smoothstep(.5, .72, y);
    vec4 col = texture(uBodyT, vec2(b.x, FULL.y - b.y) / FULL);
    vec2 hp = b;
    if (all(greaterThan(hp, CELL.xy - 6.)) && all(lessThan(hp, CELL.xy + CELL.zw + 6.))) {
      mat3 M = headM(uHead);
      vec2 g = clamp(uHead.xy / STEP + (GRID - 1.) * .5, vec2(0.), GRID - 1.001), g0 = floor(g), f = smoothstep(0., 1., g - g0);
      vec4 sum = vec4(0.); float em = 0.;
      for (int i = 0; i < 4; i++) {
        vec2 o = vec2(i & 1, i >> 1), id = g0 + o; float w = mix(1. - f.x, f.x, o.x) * mix(1. - f.y, f.y, o.y);
        vec2 a = (id - (GRID - 1.) * .5) * STEP; mat3 P = headM(vec3(a, .05 - a.x * .1)), fwd = P * transpose(M), back = M * transpose(P);
        float z = .2; vec2 s = hp;
        for (int n = 0; n < 5; n++) {            // ищем, какая точка этой позы попадает в наш пиксель
          s = project(turn(fwd, unproject(hp, z)));
          float d = textureLod(uDepth, atlas(s, id), 0.).r * .9 - .4;
          z = mix(z, turn(back, unproject(s, d)).z, .85);
        }
        vec2 inb = step(CELL.xy + 2., s) * step(s, CELL.xy + CELL.zw - 2.); w *= inb.x * inb.y; vec2 at = atlas(s, id);
        sum += textureLod(uHeadT, at, 0.) * w; em += textureLod(uEyes, at, 0.).r * w;
      }
      if (em > .01 && sum.a > .01) {             // глаза
        vec3 ro = transpose(M) * (CAM - C) / HS, rd = transpose(M) * normalize(unproject(hp, 0.) - CAM), best = vec3(0.); float bd = 9., sd = 1.;
        for (int i = 0; i < 2; i++) {
          float sx = i == 0 ? -1. : 1.; vec3 oc = ro - vec3(sx * .315, -.02, .6); float bq = dot(oc, rd); vec3 n = oc - rd * bq; float d2 = dot(n, n);
          if (d2 < bd) { bd = d2; sd = sx; best = n - rd * sqrt(max(.04 - d2, 0.)); }
        }
        vec3 v = normalize(best);
        float gx = uEye.x - sd * .05; vec3 gd = vec3(sin(gx) * cos(uEye.y), sin(uEye.y), cos(gx) * cos(uEye.y));
        float ca = acos(clamp(dot(v, gd), -1., 1.)), an = atan(v.y - gd.y, v.x - gd.x);
        float fib = texture(uNoise, vec2(an * .95, ca * .3)).g, vein = smoothstep(.1, .0, abs(texture(uNoise, v.xy * .8).r - .5));
        vec3 sc = mix(vec3(.4, .34, .25), vec3(.27, .08, .045), vein * .55 + .4 * smoothstep(.6, 1.2, ca));
        vec3 ir = mix(vec3(.95, .68, .3), vec3(.36, .19, .06), smoothstep(.12, .42, ca)) * (.5 + fib);
        vec3 alb = mix(ir, sc, smoothstep(.42, .49, ca)) * (1. - .5 * smoothstep(.1, 0., abs(ca - .455))) * smoothstep(.14, .21, ca);
        vec3 e = sum.rgb / sum.a; e = e * e / .3;                         // свет, который падает на глаз
        vec3 c = e * alb + ir * smoothstep(.47, .36, ca) * smoothstep(.14, .21, ca) * .15;
        c += vec3(1., .85, .6) * .9 * smoothstep(.16, .05, length(v - normalize(vec3(-.3, .38, .9))));      // блик
        float lid = smoothstep(-.02, .02, v.y - mix(-.6, .75, uEye.z)); c = mix(c, e * vec3(.11, .095, .07), lid);
        sum.rgb = mix(sum.rgb, sqrt(clamp(c, 0., 1.)) * sum.a, sat(em / sum.a));
      }
      col = sum + col * (1. - sum.a);
    }
    outColor = col;                              // sqrt(свет), умноженный на прозрачность
  }`;

  /* ---------- Сборка кадра ---------- */
  const FINAL = COMMON + `
  uniform sampler2D uRoom, uZ, uWet;
  uniform float uT, uFl;
  uniform vec3 uView;      // центр приближения и масштаб
  vec3 room(vec2 uv, float l){ uv.y = 1. - uv.y; vec3 c = textureLod(uRoom, uv, l).rgb; return c * c * 1.5625; }
  vec4 zomb(vec2 uv, float l){ vec4 c = textureLod(uZ, uv, l); return vec4(c.rgb * c.rgb / max(c.a * c.a, 1e-4), c.a); }
  float spore(vec2 uv, float sc, float sp, float seed, float r){
    uv *= sc; uv.y -= uT * sp; uv.x += sin(uT * .25 + uv.y * .9) * .22;
    vec2 id = floor(uv), f = fract(uv) - .5; float h = hash(id + seed);
    if (h < .62) return 0.;
    vec2 o = vec2(hash(id + seed + 3.), hash(id + seed + 5.)) * .6 - .3;
    return smoothstep(r, 0., length(f - o)) * (.45 + .55 * sin(uT * (.4 + h) + h * 40.)) * (h - .5);
  }
  void main(){
    vec2 scr = gl_FragCoord.xy / uRes, uv = uView.xy + (scr - uView.xy) / uView.z; vec2 a = vec2(uRes.x / uRes.y, 1.);
    float wm = textureLod(uWet, vec2(uv.x, 1. - uv.y), 0.).r;
    vec3 col = mix(room(uv, 0.), room(uv, 1.6), .45) * mix(.62, 1., uFl);   // фон чуть не в фокусе
    // отражение зомби в мокром полу
    if (wm > .3) {
      col = room(uv, 0.) * mix(.62, 1., uFl);
      float wet = sat((wm - .5) * 2.);
      vec3 rd = rayDir(uv * uRes); vec3 p = CAM + rd * (CAM.y / -rd.y);
      // зеркалим луч от пола и встречаем плоскость фигуры
      float tz = (p.z - .02) / max(-rd.z, .01);
      if (tz > 0.) {
        vec4 nz = texture(uNoise, p.xz * 1.3);
        vec3 h = p + vec3(rd.x, -rd.y, rd.z) * tz; h.xy += (nz.ra - .5) * .07 * (tz + .1);
        vec3 dd = h - CAM; dd /= -dd.z; vec2 ru = vec2(dd.x / TAN / a.x, (dd.y - SHIFT) / TAN) * .5 + .5;
        vec4 z = zomb(ru, 1. + 1.5 * sat(tz));
        col = mix(col, z.rgb, z.a * wet * .42 * smoothstep(1.3, .0, tz));
      }
    }
    // контактная тень
    vec2 sp = (uv - vec2(.5, .072)) * a;
    col *= 1. - .6 * exp(-dot(sp * vec2(3.6, 13.), sp * vec2(3.6, 13.)));
    // дымка и конус лампы
    vec3 ld = LAMP - CAM; ld /= -ld.z; vec2 lu = vec2(ld.x / TAN / a.x, (ld.y - SHIFT) / TAN) * .5 + .5;
    vec2 q = (uv - lu) * a; float lr = length(q);
    float dustn = texture(uNoise, uv * vec2(.5, .4) + vec2(uT * .006, -uT * .004)).r * .7 + texture(uNoise, uv * 1.1 - uT * .009).r * .3;
    float cone = smoothstep(.62, .12, abs(q.x) / (max(-q.y, 0.) + .07)) * exp(max(-q.y, 0.) * -2.6) * step(q.y, .02);
    vec3 haze = vec3(1., .47, .16) * uFl * (.028 * exp(-lr * 3.2) + .45 * exp(-lr * 24.) + .042 * cone * (.35 + dustn));
    haze += vec3(.8, .38, .14) * .009 * (.4 + dustn) * smoothstep(1.1, .2, length((uv - vec2(.5, .7)) * a));
    col *= mix(vec3(1.), vec3(1.1, .42, .12), smoothstep(.05, .02, lr));
    col += haze;
    vec4 z = zomb(uv, 0.);
    col = mix(col, z.rgb * mix(.8, 1., uFl) + haze * .32, z.a);
    // свечение ярких мест
    vec3 bl = room(uv, 4.) * .04 + room(uv, 5.5) * .035; col += bl;
    // споры
    vec2 su = uv * a;
    float s = spore(su, 9., .16, 1., .05) + spore(su, 15., .3, 7., .055) * .8;
    float far = spore(su, 24., .34, 13., .07) * .5 * (1. - z.a);
    col += vec3(1., .6, .25) * (s * .75 + far * .5) * (.35 + .9 * exp(-lr * 1.6));
    col += vec3(1., .5, .2) * spore(su, 3.1, .12, 21., .085) * .09;
    // плёнка
    col *= 1.3;
    col = (col * (2.51 * col + .03)) / (col * (2.43 * col + .59) + .14);
    col = pow(sat(col), vec3(1. / 2.2));
    col = mix(col, col * col * (3. - 2. * col), .55) * .96;
    vec2 vg = (scr - .5) * vec2(1.05, .95); col *= 1. - .95 * pow(dot(vg, vg) * 1.5, 1.15);
    float l = dot(col, vec3(.3, .6, .1)); col = mix(vec3(l), col, .9);
    float gr = hash(gl_FragCoord.xy + fract(uT * 7.13) * 91.) - .5; col += gr * .035 * (1.15 - l);
    outColor = vec4(max(col, vec3(.028, .023, .018)), 1.);
  }`;


  /* ================= Текстуры ================= */
  function noiseTexture() {                      // бесшовный шум: R облака, G мелкий
    const N = 128, data = new Uint8Array(N * N * 4);
    let seed = 1337;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    const layer = (base, oct) => {
      const out = new Float32Array(N * N); let amp = 1, lo = 9, hi = -9;
      for (let n = base, o = 0; o < oct; o++, n *= 2, amp *= 0.55) {
        const g = Float32Array.from({ length: n * n }, rnd);
        for (let y = 0, i = 0; y < N; y++) for (let x = 0; x < N; x++, i++) {
          const u = x / N * n, v = y / N * n, a = Math.floor(u), b = Math.floor(v), c = (a + 1) % n, d = (b + 1) % n;
          let fx = u - a, fy = v - b; fx *= fx * (3 - 2 * fx); fy *= fy * (3 - 2 * fy);
          out[i] += amp * ((g[b * n + a] * (1 - fx) + g[b * n + c] * fx) * (1 - fy) + (g[d * n + a] * (1 - fx) + g[d * n + c] * fx) * fy);
        }
      }
      for (const v of out) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
      return out.map((v) => 255 * (v - lo) / (hi - lo));
    };
    const r = layer(4, 5), g = layer(16, 3);
    for (let i = 0; i < r.length; i++) { data[i * 4] = r[i]; data[i * 4 + 1] = data[i * 4 + 3] = g[i]; data[i * 4 + 2] = r[i]; }
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, N, N, 0, gl.RGBA, gl.UNSIGNED_BYTE, data);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    return t;
  }
  async function load(name) {
    const r = await fetch(BASE + name + '.webp');
    if (!r.ok) throw new Error(name + ' ' + r.status);
    return createImageBitmap(await r.blob(), { premultiplyAlpha: 'premultiply', colorSpaceConversion: 'none' });
  }
  function imageTexture(img, { mip = false, gray = false } = {}) {
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    if (gray) gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, gl.RED, gl.UNSIGNED_BYTE, img);
    else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, img);
    if (mip) gl.generateMipmap(gl.TEXTURE_2D);
    for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, mip ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    img.close();
    return t;
  }

  /* ================= WebGL: обвязка ================= */
  let parallel;
  function build(frag) {
    const prog = gl.createProgram();
    const shaders = [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, frag]].map(([type, src]) => {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(prog, s); return s;
    });
    gl.linkProgram(prog);
    return { prog, shaders, u: {} };
  }
  const ready = (p) => !parallel || gl.getProgramParameter(p.prog, parallel.COMPLETION_STATUS_KHR);
  function finish(p) {
    if (!gl.getProgramParameter(p.prog, gl.LINK_STATUS)) {
      console.warn('ZombieNotes lab:', p.shaders.map((s) => gl.getShaderInfoLog(s)).join('\n') || gl.getProgramInfoLog(p.prog));
      return false;
    }
    const n = gl.getProgramParameter(p.prog, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const { name } = gl.getActiveUniform(p.prog, i); p.u[name] = gl.getUniformLocation(p.prog, name); }
    return true;
  }
  function target(w, h, filter) {
    const tex = gl.createTexture(), fbo = gl.createFramebuffer();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texStorage2D(gl.TEXTURE_2D, Math.floor(Math.log2(Math.max(w, h))) + 1, gl.RGBA8, w, h);
    for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, filter]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    return { tex, fbo, w, h };
  }
  function bindTex(p, name, unit, tex) { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(p.u[name], unit); }
  function use(p, t) {
    gl.useProgram(p.prog); gl.bindFramebuffer(gl.FRAMEBUFFER, t ? t.fbo : null);
    const w = t ? t.w : canvas.width, h = t ? t.h : canvas.height;
    gl.viewport(0, 0, w, h); gl.uniform2f(p.u.uRes, w, h); bindTex(p, 'uNoise', 0, noise);
  }


  let noise, pZ, pEnd, tex, zT;

  /* ================= Поведение ================= */
  const HEAD = { x: 0.5, y: 0.765 };             // где голова на кадре (доли, снизу вверх)
  const FOCUS = { x: 0.5, y: 0.9225, zoom: 1.9 }; // куда приближается камера при наведении
  let pointer = null, lastMove = -1e9, zoom = 1, over = false;
  const look = { x: 0, y: 0 };                   // куда хочет смотреть
  const eye = { x: 0, y: 0 }, head = { x: 0, y: 0, vx: 0, vy: 0 };
  let blinkAt = 2, blink = 0, twitchAt = 5, twitch = 0, twitchV = 0, wander = { x: 0, y: 0, next: 0 };
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const ease = (dt, speed) => 1 - Math.exp(-dt * speed);

  const track = (e) => { pointer = { x: e.clientX, y: e.clientY }; lastMove = performance.now(); kick(); };
  addEventListener('pointermove', track, { passive: true });
  addEventListener('pointerdown', track, { passive: true });
  addEventListener('scroll', () => { lastMove = performance.now(); kick(); }, { passive: true });
  const lose = () => { pointer = null; over = false; lastMove = performance.now(); kick(); };
  document.documentElement.addEventListener('pointerleave', lose);
  for (const name of ['pointerup', 'pointercancel']) addEventListener(name, (e) => { if (e.pointerType === 'touch') over = false; }, { passive: true });
  box.addEventListener('pointerenter', (e) => { over = e.pointerType === 'mouse'; });
  box.addEventListener('pointerleave', () => { over = false; });

  function aim(t) {
    if (pointer) {
      const r = canvas.getBoundingClientRect();
      // на узком экране картинка обрезана: object-fit: cover, 50% 8%
      const full = r.width / ASPECT, top = r.top - (full - r.height) * 0.08;
      const hy = FOCUS.y + (HEAD.y - FOCUS.y) * zoom, reach = r.width * 0.6 * Math.sqrt(zoom);
      const dx = pointer.x - r.left - r.width * HEAD.x, dy = top + full * (1 - hy) - pointer.y;
      look.x = Math.atan(dx / reach); look.y = Math.atan(dy / Math.hypot(dx, reach));
    } else if (!calm.matches && !still) {        // курсора нет: оглядывается сам
      if (t > wander.next) wander = { x: (Math.random() - 0.5) * 1.3, y: (Math.random() - 0.6) * 0.5, next: t + 1.5 + Math.random() * 3.5 };
      look.x = wander.x; look.y = wander.y;
    } else look.x = look.y = 0;
  }
  function simulate(t, dt) {
    aim(t);
    const gx = clamp(look.x, -1.3, 1.3), gy = clamp(look.y, -0.95, 0.8);
    // голова догоняет взгляд тяжёлой пружиной, глаза успевают раньше
    for (const [k, v, to] of [['x', 'vx', clamp(gx * 0.7, -0.6, 0.6)], ['y', 'vy', clamp(gy * 0.55, -0.4, 0.26)]]) {
      head[v] += ((to - head[k]) * 34 - head[v] * 9.5) * dt; head[k] += head[v] * dt;
    }
    const k = ease(dt, 20);
    eye.x += (clamp(gx - head.x, -0.6, 0.6) - eye.x) * k; eye.y += (clamp(gy - head.y, -0.34, 0.3) - eye.y) * k;
    zoom += ((over && !calm.matches ? FOCUS.zoom : 1) - zoom) * ease(dt, 2.6);
    if (calm.matches || still) { blink = twitch = 0; return; }
    if (t > blinkAt) { blink = 1; blinkAt = t + 2.5 + Math.random() * 5; }
    blink = Math.max(0, blink - dt * 5.5);
    if (t > twitchAt) { twitchV = (Math.random() < 0.5 ? -1 : 1) * (2.2 + Math.random() * 2); twitchAt = t + 4 + Math.random() * 8; }
    twitchV += (-twitch * 420 - twitchV * 13) * dt; twitch += twitchV * dt;
  }
  function flicker(t) {                          // лампа изредка проседает, без резких вспышек
    const n = Math.sin(t * 1.7) * Math.sin(t * 2.9 + 1) * Math.sin(t * 0.53);
    return 1 - 0.4 * clamp((n - 0.55) * 4, 0, 1) - 0.04 * (1 + Math.sin(t * 13) * Math.sin(t * 7.3));
  }
  function draw(t) {
    const T = calm.matches || still ? 0 : t, breath = Math.sin(T * 1.9);
    use(pZ, zT);
    bindTex(pZ, 'uBodyT', 1, tex.body); bindTex(pZ, 'uHeadT', 2, tex.head); bindTex(pZ, 'uDepth', 3, tex.depth); bindTex(pZ, 'uEyes', 4, tex.eyes);
    gl.uniform3f(pZ.u.uHead, head.x + twitch * 0.4, head.y + breath * 0.012, 0.05 - head.x * 0.1 + twitch);
    gl.uniform4f(pZ.u.uEye, eye.x, eye.y, 1 - Math.sin(blink * Math.PI), breath);
    gl.uniform2f(pZ.u.uSway, Math.sin(T * 0.7) * 0.0022 + look.x * 0.003, 0);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.bindTexture(gl.TEXTURE_2D, zT.tex); gl.generateMipmap(gl.TEXTURE_2D);
    use(pEnd, null);
    bindTex(pEnd, 'uRoom', 1, tex.room); bindTex(pEnd, 'uZ', 2, zT.tex); bindTex(pEnd, 'uWet', 3, tex.wet);
    gl.uniform1f(pEnd.u.uT, T % 600); gl.uniform1f(pEnd.u.uFl, T ? flicker(T) : 0.96);
    gl.uniform3f(pEnd.u.uView, FOCUS.x, FOCUS.y, zoom);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  /* ================= Цикл ================= */
  let visible = true, raf = 0, last = 0, dead = false;
  function size() {
    const w = Math.round(clamp(box.clientWidth * Math.min(devicePixelRatio || 1, 2), 320, 900)), h = Math.round(w / ASPECT);
    if (canvas.width === w && canvas.height === h) return;
    canvas.width = w; canvas.height = h;
    if (zT) { gl.deleteTexture(zT.tex); gl.deleteFramebuffer(zT.fbo); }
    // с запасом: при приближении к лицу детали не мылятся
    const zw = clamp(Math.round(w * 1.5), 600, 900); zT = target(zw, Math.round(zw / ASPECT), gl.LINEAR_MIPMAP_LINEAR);
  }
  function frame(now) {
    raf = 0;
    if (dead || !visible || document.hidden) return;
    if (now - last < 15) { raf = requestAnimationFrame(frame); return; }   // 60 кадров хватает
    const dt = Math.min((now - last) / 1000, 0.05), t = now / 1000; last = now;
    for (let i = 0; i < 3; i++) simulate(t, dt / 3);
    draw(t);
    box.classList.add('is-live');
    // «меньше движения»: кадры идут, только пока голова доворачивается за курсором
    if (!calm.matches || now - lastMove < 1800) raf = requestAnimationFrame(frame);
  }
  function kick() { if (!raf && zT && !dead) raf = requestAnimationFrame(frame); }

  async function start() {
    gl = canvas.getContext('webgl2', { alpha: false, antialias: false, depth: false, stencil: false, failIfMajorPerformanceCaveat: true });
    if (!gl || gl.getParameter(gl.MAX_TEXTURE_SIZE) < 4096) return;
    parallel = gl.getExtension('KHR_parallel_shader_compile');
    canvas.addEventListener('webglcontextlost', () => { dead = true; box.classList.remove('is-live'); });
    const list = [build(ZOMBIE), build(FINAL)], names = ['room', 'wet', 'body', 'head', 'depth', 'eyes'];
    const img = await Promise.all(names.map(load));
    while (!list.every(ready)) await new Promise((r) => setTimeout(r, 30));
    if (!list.every(finish)) return;
    [pZ, pEnd] = list;
    noise = noiseTexture();
    tex = Object.fromEntries(names.map((n, i) => [n, imageTexture(img[i], { mip: n === 'room' || n === 'body', gray: n === 'wet' || n === 'depth' || n === 'eyes' })]));
    box.append(canvas); size();
    new IntersectionObserver(([e]) => { visible = e.isIntersecting; kick(); }, { rootMargin: '80px' }).observe(box);
    new ResizeObserver(() => { size(); kick(); }).observe(box);
    document.addEventListener('visibilitychange', kick);
    calm.addEventListener('change', kick);
    kick();
  }
  // Файлы сцены загружаются, только когда картинка рядом с экраном
  new IntersectionObserver(([e], io) => {
    if (!e.isIntersecting) return;
    io.disconnect(); start().catch((err) => console.warn('ZombieNotes lab:', err));
  }, { rootMargin: '300px' }).observe(box);
})();
