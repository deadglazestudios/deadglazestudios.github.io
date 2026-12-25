/* ZombieNotes: живая картинка в карточке статьи, просчитанная в Blender. Зомби стоит в своём месте и смотрит на курсор.
   Сцены: images/lab/sewer/ (Drain Hosts, _src/kiosk/host_lab.py) и images/lab/airfield/ (Radiation Walkers, _src/kiosk/rad_lab.py).
   В папке сцены: room (место и тело без головы), head (голова в 9 x 5 поворотах), depth (её глубина), по желанию worms
   (кадры шевеления на теле) и wet (где вода), и lab.json: ячейки, шея, свечения, туман, пыль, капли, tv (экран телевизора).
   Папку задаёт data-lab="sewer" у блока <div class="lab" data-lab="...">. Нет WebGL2 или видеокарты? Остаётся <img>. */
(() => {
  'use strict';
  const box = document.querySelector('[data-lab]');
  if (!box || !box.dataset.lab || navigator.connection?.saveData) return;
  const BASE = new URL(`images/lab/${box.dataset.lab}/`, document.currentScript.src).href;
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const ASPECT = 3 / 4;
  const canvas = document.createElement('canvas');
  canvas.setAttribute('aria-hidden', 'true');
  let gl, L;

  /* ================= Шейдеры ================= */
  const VERT = `#version 300 es
  void main(){ vec2 p = vec2((gl_VertexID<<1)&2, gl_VertexID&2); gl_Position = vec4(p*2.-1.,0.,1.); }`;
  const f = (x) => (+x).toFixed(4);
  const vec = (a) => `vec${a.length}(${a.map(f).join(',')})`;
  const FRAG = () => {
    const glows = (L.glows || []).map(([x, y, fall, r, g, b, s, kind]) => {
      const k = kind === 1 ? 'uFl' : kind === 2 ? '(.65 + .35 * sin(uT * 2.6))' : '(.94 + .06 * sin(uT * 1.7))';
      return `{ vec2 q = (uv - vec2(${f(x / 900)}, ${f(y / 1200)})) * a; float r = length(q) * ${f(fall)}, k = ${k};
      ${kind === 1 ? 'col *= mix(1., k, .55 * exp(-r * 3.));' : ''}
      col += ${vec([r, g, b])} * k * ${f(s)} * (.05 * exp(-r * 9.) + .35 * exp(-r * 45.)) * (.6 + .4 * dust); }`;
    }).join('\n    ');
    const rings = (L.rings || []).map(([x, y, ppm, per, seed]) => `ring(uv, vec3(${f(x / 900)}, ${f(y / 1200)}, ${f(ppm)}), ${f(per)}, ${f(seed)}, a)`).join(' + ') || '0.';
    const d = L.drips, tv = L.tv && [L.tv[0] / 900, L.tv[1] / 1200, L.tv[2] / 900, L.tv[3] / 1200];   // экран телевизора: левый нижний и правый верхний угол
    return `#version 300 es
  precision highp float;
  uniform sampler2D uRoom, uWet, uHeadT, uDepth, uWorms, uNoise;
  uniform vec2 uRes;
  uniform float uT, uFl, uLod, uMove;
  uniform vec3 uView, uHead, uWorm;          // приближение; поворот, наклон, крен головы; кадр червей, следующий, доля
  out vec4 outColor;
  #define sat(x) clamp(x, 0., 1.)
  // Числа из lab.json
  const vec2 FULL = vec2(900., 1200.);
  const vec3 CAM = vec3(0., 1.1, 3.1); const float TAN = .385, SHIFT = -.04;
  const vec4 CELL = ${vec(L.CELL)}; const vec2 GRID = ${vec(L.GRID)}, STEP = ${vec(L.STEP)};
  const vec3 C = ${vec(L.C)}; const float Y0 = ${f(L.Y0)}, Y1 = ${f(L.Y1)};
  const vec4 WCELL = ${vec(L.WCELL)}; const vec2 WGRID = ${vec(L.WGRID)};
  float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  mat3 ry(float a){ float c = cos(a), s = sin(a); return mat3(c, 0., -s, 0., 1., 0., s, 0., c); }
  mat3 rx(float a){ float c = cos(a), s = sin(a); return mat3(1., 0., 0., 0., c, s, 0., -s, c); }
  mat3 rz(float a){ float c = cos(a), s = sin(a); return mat3(c, s, 0., -s, c, 0., 0., 0., 1.); }
  mat3 headM(vec3 h){ return ry(h.x) * rx(-h.y) * rz(h.z); }
  vec2 project(vec3 p){ vec3 d = p - CAM; d /= -d.z; return (vec2(d.x / TAN * 4. / 3., (d.y - SHIFT) / TAN) * .5 + .5) * FULL; }
  vec3 unproject(vec2 px, float z){ vec2 u = (px * 2. - FULL) / FULL.y; return CAM + vec3(u.x * TAN, u.y * TAN + SHIFT, -1.) * (CAM.z - z); }
  vec3 turn(mat3 m, vec3 p){ return mix(p, C + m * (p - C), smoothstep(Y0, Y1, p.y)); }   // шея внизу не вращается
  vec2 atlas(vec2 px, vec2 id){
    vec2 c = clamp(px - CELL.xy, vec2(1.), CELL.zw - 1.); c.y = CELL.w - c.y;
    return (id + c / CELL.zw) / GRID;
  }
  vec4 head(vec2 hp){
    if (any(lessThan(hp, CELL.xy - 4.)) || any(greaterThan(hp, CELL.xy + CELL.zw + 4.))) return vec4(0.);
    mat3 M = headM(uHead);
    vec2 g = clamp(uHead.xy / STEP + (GRID - 1.) * .5, vec2(0.), GRID - 1.001), g0 = floor(g), f = smoothstep(0., 1., g - g0);
    vec4 sum = vec4(0.);
    for (int i = 0; i < 4; i++) {
      vec2 o = vec2(i & 1, i >> 1), id = g0 + o; float w = mix(1. - f.x, f.x, o.x) * mix(1. - f.y, f.y, o.y);
      if (w < .001) continue;
      vec2 a = (id - (GRID - 1.) * .5) * STEP; mat3 P = headM(vec3(a, 0.)), fwd = P * transpose(M), back = M * transpose(P);
      float z = C.z; vec2 s = hp;
      for (int n = 0; n < 5; n++) {            // ищем, какая точка этой позы попадает в наш пиксель
        s = project(turn(fwd, unproject(hp, z)));
        float d = textureLod(uDepth, atlas(s, id), 0.).r - .5 + C.z;
        z = mix(z, turn(back, unproject(s, d)).z, .85);
      }
      vec2 inb = step(CELL.xy + 1., s) * step(s, CELL.xy + CELL.zw - 1.);
      sum += textureLod(uHeadT, atlas(s, id), uLod) * w * inb.x * inb.y;
    }
    return sum;
  }
  vec4 worm(vec2 px, float fr){
    ${L.WN ? '' : 'return vec4(0.);'}
    vec2 c = px - WCELL.xy;
    if (any(lessThan(c, vec2(1.))) || any(greaterThan(c, WCELL.zw - 1.))) return vec4(0.);
    c.y = WCELL.w - c.y; vec2 id = vec2(mod(fr, WGRID.x), floor(fr / WGRID.x));
    return textureLod(uWorms, (id + c / WCELL.zw) / WGRID, uLod);
  }
  vec3 room(vec2 uv, float l){ return textureLod(uRoom, vec2(uv.x, 1. - uv.y), l).rgb; }
  float ring(vec2 uv, vec3 r, float per, float seed, vec2 a){
    float age = fract(uT / per + seed); vec2 q = (uv - r.xy) * a * FULL.y / r.z; q.y *= 3.2;    // круг на воде лежит плашмя
    float d = length(q), R = age * .32;
    return sin((d - R) * 90.) * exp(-pow((d - R) * 22., 2.)) * (1. - age) * (1. - age);
  }
  float speck(vec2 uv, float sc, vec2 wind, float seed, float r){   // пылинки в луче
    uv = uv * sc + wind * uT; uv.y += sin(uT * .3 + uv.x * .7) * .25;
    vec2 id = floor(uv), q = fract(uv) - .5; float h = hash(id + seed);
    if (h < .7) return 0.;
    vec2 o = vec2(hash(id + seed + 3.), hash(id + seed + 5.)) * .6 - .3;
    return smoothstep(r, 0., length(q - o)) * (.4 + .6 * sin(uT * (.5 + h * 2.) + h * 40.)) * (h - .6);
  }
  void main(){
    vec2 scr = gl_FragCoord.xy / uRes, uv = uView.xy + (scr - uView.xy) / uView.z, a = vec2(uRes.x / uRes.y, 1.);
    float dust = texture(uNoise, uv * vec2(.6, .45) + vec2(uT * .007, -uT * .004)).r * .7 + texture(uNoise, uv * 1.3 - uT * .011).r * .3;
    vec2 off = vec2(0.);
    ${L.wet ? `float wet = textureLod(uWet, vec2(uv.x, 1. - uv.y), 0.).r;
    if (wet > .05) {                           // вода: медленная рябь и круги от капель
      vec2 n = texture(uNoise, uv * vec2(2.2, 7.) + vec2(uT * .013, uT * .031)).rg + texture(uNoise, uv * vec2(5., 15.) - uT * .02).rg * .5 - .75;
      float rg = ${rings};
      off = (n * vec2(.0035, .0016) * ${f(L.ripple ?? 1)} + vec2(0., rg * .004)) * wet;
      if (textureLod(uWet, vec2(uv.x + off.x, 1. - uv.y - off.y), 0.).r < .5) off = vec2(0.);
    }` : ''}
    vec2 ruv = uv + off;
    ${tv ? `// телевизор: раз в полсекунды отражаем кадр, и танцоры меняют позу
    const vec4 TV = ${vec(tv)}; vec2 tq = (uv - TV.xy) / (TV.zw - TV.xy);
    bool onTv = all(greaterThan(tq, vec2(0.))) && all(lessThan(tq, vec2(1.)));
    if (onTv && fract(uT * .95) > .5) ruv.x = TV.x + TV.z - uv.x;` : ''}
    vec3 col = room(ruv, max(uLod - 1., 0.));
    ${tv ? 'if (onTv) col *= .94 + .06 * sin(uT * 31.) + .22 * exp(-pow((fract(tq.y + uT * .13) - .5) * 9., 2.));   // мерцание и полоса, ползущая по экрану' : ''}
    vec2 px = uv * FULL;
    vec4 w = mix(worm(px, uWorm.x), worm(px, uWorm.y), uWorm.z);
    col = w.rgb + col * (1. - w.a);
    vec4 h = head(px);
    col = h.rgb + col * (1. - h.a);
    // свечения ламп
    ${glows}
    // туман, гуще внизу
    col += ${vec(L.fog.slice(0, 3))} * ${f(L.fog[3])} * (1. - smoothstep(.15, .75, uv.y)) * (.4 + .6 * dust);
    ${L.dust ? `// пыль в свете: дрейфует по ветру
    float sp = speck(uv * a, 26., vec2(-.25, .05), 1., .07) + speck(uv * a, 48., vec2(-.4, .08), 7., .08) * .7 + speck(uv * a, 11., vec2(-.12, .02), 13., .06) * 1.3;
    col += ${vec(L.dust.slice(0, 3))} * sp * ${f(L.dust[3])} * (.3 + dust);` : ''}
    ${d ? `// капли с кромки затвора: набухают и падают мимо нас
    float drip = 0.;
    for (int i = 0; i < ${d.n}; i++) {
      float fi = float(i), sx = ${f(d.x0 / 900)} + hash(vec2(fi, 3.)) * ${f((d.x1 - d.x0) / 900)};
      float per = 2.4 + hash(vec2(fi, 7.)) * 3.5, age = fract(uT * uMove / per + hash(vec2(fi, 11.))), fall = max(age - .55, 0.) / .45;
      vec2 dq = (uv - vec2(sx, ${f(d.y / 1200)} - fall * fall * 1.6 - .004)) * a;
      float bead = exp(-dot(dq * vec2(1., .6), dq * vec2(1., .6)) * 2e5) * (age < .55 ? smoothstep(0., .55, age) : 1.);
      float streak = exp(-dq.x * dq.x * 1e6) * step(0., dq.y) * (1. - sat(dq.y / (.015 + fall * .07))) * step(.001, fall);
      drip += bead * .9 + streak * .35;
    }
    col += vec3(.75, .72, .62) * drip * (.4 + .6 * uFl);` : ''}
    // плёнка: виньетка и зерно
    vec2 vg = (scr - .5) * vec2(1.05, .95); col *= 1. - .6 * pow(dot(vg, vg) * 1.5, 1.2);
    float l = dot(col, vec3(.3, .6, .1)); float gr = hash(gl_FragCoord.xy + fract(uT * 7.13) * 91.) - .5; col += gr * .03 * (1.1 - l);
    outColor = vec4(max(col, vec3(.02, .022, .02)), 1.);
  }`;
  };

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
    if (!img) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4));   // слоя нет: пустой пиксель
    else if (gray) gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, gl.RED, gl.UNSIGNED_BYTE, img);
    else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, img);
    mip = mip && !!img;
    if (mip) gl.generateMipmap(gl.TEXTURE_2D);
    for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, mip ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    img?.close();
    return t;
  }

  /* ================= WebGL: обвязка ================= */
  let prog, u = {}, noise, tex;
  function build(frag) {
    const p = gl.createProgram();
    const sh = [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, frag]].map(([type, src]) => {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(p, s); return s;
    });
    gl.linkProgram(p);
    return { p, sh };
  }
  function finish({ p, sh }) {
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
      console.warn('ZombieNotes live scene:', sh.map((s) => gl.getShaderInfoLog(s)).join('\n') || gl.getProgramInfoLog(p));
      return false;
    }
    const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const { name } = gl.getActiveUniform(p, i); u[name] = gl.getUniformLocation(p, name); }
    prog = p; return true;
  }
  function bindTex(name, unit, t) { if (!u[name]) return; gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(u[name], unit); }

  /* ================= Поведение ================= */
  let HEAD, FOCUS;                               // где голова на кадре и куда приближается камера при наведении (доли, снизу вверх)
  let pointer = null, lastMove = -1e9, zoom = 1, over = false, speed = 0;
  const look = { x: 0, y: 0 }, head = { x: 0, y: 0, vx: 0, vy: 0 };
  let twitchAt = 4, twitch = 0, twitchV = 0, wander = { x: 0, y: 0, next: 0 }, wormT = 0;
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const ease = (dt, k) => 1 - Math.exp(-dt * k);

  const track = (e) => {
    if (pointer) speed = Math.min(1, speed + Math.hypot(e.clientX - pointer.x, e.clientY - pointer.y) / 400);
    pointer = { x: e.clientX, y: e.clientY }; lastMove = performance.now(); kick();
  };
  addEventListener('pointermove', track, { passive: true });
  addEventListener('pointerdown', track, { passive: true });
  addEventListener('scroll', () => { lastMove = performance.now(); kick(); }, { passive: true });
  document.documentElement.addEventListener('pointerleave', () => { pointer = null; over = false; lastMove = performance.now(); kick(); });
  for (const name of ['pointerup', 'pointercancel']) addEventListener(name, (e) => { if (e.pointerType === 'touch') over = false; }, { passive: true });
  box.addEventListener('pointerenter', (e) => { over = e.pointerType === 'mouse'; });
  box.addEventListener('pointerleave', () => { over = false; });

  function aim(t) {
    if (pointer) {
      const r = canvas.getBoundingClientRect();
      // на узком экране картинка обрезана: object-fit: cover, по высоте сдвиг crop (из CSS)
      const full = r.width / ASPECT, top = r.top - (full - r.height) * crop;
      const hy = FOCUS.y + (HEAD.y - FOCUS.y) * zoom, hx = FOCUS.x + (HEAD.x - FOCUS.x) * zoom, reach = r.width * 0.75 * Math.sqrt(zoom);
      const dx = pointer.x - r.left - r.width * hx, dy = top + full * (1 - hy) - pointer.y;
      look.x = Math.atan(dx / reach); look.y = Math.atan(dy / Math.hypot(dx, reach));
    } else if (!calm.matches) {                  // курсора нет: вертит головой сам
      if (t > wander.next) wander = { x: (Math.random() - 0.5) * 1.2, y: (Math.random() - 0.55) * 0.5, next: t + 1.2 + Math.random() * 3.5 };
      look.x = wander.x; look.y = wander.y;
    } else look.x = look.y = 0;
  }
  function simulate(t, dt) {
    aim(t);
    const sp = L.spring || [30, 8.5];            // жёсткость и вязкость шеи
    for (const [k, v, to] of [['x', 'vx', clamp(look.x * 0.85, -0.78, 0.78)], ['y', 'vy', clamp(look.y * 0.7, -0.36, 0.34)]]) {
      head[v] += ((to - head[k]) * sp[0] - head[v] * sp[1]) * dt; head[k] += head[v] * dt;
    }
    zoom += ((over && !calm.matches ? FOCUS.zoom : 1) - zoom) * ease(dt, 2.6);
    speed *= 1 - ease(dt, 1.6);
    if (calm.matches) { twitch = 0; return; }
    wormT += dt * (5 + 7 * speed + 3 * (zoom - 1));          // черви шевелятся быстрее, когда рядом двигается курсор
    if (t > twitchAt) { twitchV = (Math.random() < 0.5 ? -1 : 1) * (2 + Math.random() * 2.2) * (L.twitch ?? 1); twitchAt = t + 3 + Math.random() * 7; }
    twitchV += (-twitch * 420 - twitchV * 13) * dt; twitch += twitchV * dt;
  }
  function flicker(t) {                          // лампа гудит ровно, изредка моргает
    const f = Math.sin(t * 0.43) * Math.sin(t * 1.31 + 1), buzz = f > 0.82 ? (Math.sin(t * 47) > 0.1 ? 0.35 : 1) : 1;
    return (0.95 + 0.05 * Math.sin(t * 7.3)) * buzz;
  }
  function draw(t) {
    const T = calm.matches ? 0 : t;
    gl.useProgram(prog); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, canvas.width, canvas.height);
    gl.uniform2f(u.uRes, canvas.width, canvas.height);
    bindTex('uNoise', 0, noise); bindTex('uRoom', 1, tex.room); bindTex('uWet', 2, tex.wet); bindTex('uHeadT', 3, tex.head); bindTex('uDepth', 4, tex.depth); bindTex('uWorms', 5, tex.worms);
    gl.uniform3f(u.uHead, head.x + twitch * 0.35, head.y + Math.sin(T * 1.7) * 0.01, twitch * 0.8 - head.x * 0.06);
    const n = L.WN || 1, fr = wormT % n, f0 = Math.floor(fr);
    if (u.uWorm) gl.uniform3f(u.uWorm, f0, (f0 + 1) % n, fr - f0);
    gl.uniform1f(u.uT, T % 600);
    if (u.uFl) gl.uniform1f(u.uFl, T ? flicker(T) : 1);
    if (u.uMove) gl.uniform1f(u.uMove, calm.matches ? 0 : 1);
    gl.uniform1f(u.uLod, Math.max(0, Math.log2(2 * 900 / (canvas.width * zoom))));    // голова и черви сняты вдвое крупнее
    gl.uniform3f(u.uView, FOCUS.x, FOCUS.y, zoom);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  /* ================= Цикл ================= */
  let visible = true, raf = 0, last = 0, dead = false, ready = false, crop = 0.08;
  function size() {
    crop = (parseFloat(getComputedStyle(canvas).objectPosition.split(' ')[1]) || 0) / 100;
    const w = Math.round(clamp(box.clientWidth * Math.min(devicePixelRatio || 1, 2), 320, 900)), h = Math.round(w / ASPECT);
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  }
  function frame(now) {
    raf = 0;
    if (dead || !visible || document.hidden) return;
    if (now - last < 15) { raf = requestAnimationFrame(frame); return; }
    const dt = Math.min((now - last) / 1000, 0.05), t = now / 1000; last = now;
    for (let i = 0; i < 3; i++) simulate(t, dt / 3);
    draw(t);
    box.classList.add('is-live');
    // «меньше движения»: кадры идут, только пока голова доворачивается за курсором
    if (!calm.matches || now - lastMove < 1800) raf = requestAnimationFrame(frame);
  }
  function kick() { if (!raf && ready && !dead) raf = requestAnimationFrame(frame); }

  async function start() {
    gl = canvas.getContext('webgl2', { alpha: false, antialias: false, depth: false, stencil: false, failIfMajorPerformanceCaveat: true });
    if (!gl || gl.getParameter(gl.MAX_TEXTURE_SIZE) < 4096) return;
    canvas.addEventListener('webglcontextlost', () => { dead = true; box.classList.remove('is-live'); });
    const r = await fetch(BASE + 'lab.json'); if (!r.ok) throw new Error('lab.json ' + r.status);
    L = await r.json();
    HEAD = { x: L.HEAD[0] / 900, y: L.HEAD[1] / 1200 };
    FOCUS = { x: 0.5, y: Math.min(0.82, HEAD.y + 0.06), zoom: L.zoom || 1.8 };
    const names = ['room', 'head', 'depth'].concat(L.wet ? ['wet'] : [], L.WN ? ['worms'] : []);
    const img = await Promise.all(names.map(load)), got = Object.fromEntries(names.map((n, i) => [n, img[i]]));
    if (!finish(build(FRAG()))) { img.forEach((i) => i.close()); return; }
    noise = noiseTexture();
    tex = Object.fromEntries(['room', 'head', 'depth', 'wet', 'worms'].map((n) => [n, imageTexture(got[n], { mip: n === 'room' || n === 'head' || n === 'worms', gray: n === 'wet' || n === 'depth' })]));
    box.append(canvas); size(); ready = true;
    new IntersectionObserver(([e]) => { visible = e.isIntersecting; kick(); }, { rootMargin: '80px' }).observe(box);
    new ResizeObserver(() => { size(); kick(); }).observe(box);
    document.addEventListener('visibilitychange', kick);
    calm.addEventListener('change', kick);
    kick();
  }
  // Файлы сцены загружаются, только когда картинка рядом с экраном
  new IntersectionObserver(([e], io) => {
    if (!e.isIntersecting) return;
    io.disconnect(); start().catch((err) => console.warn('ZombieNotes live scene:', err));
  }, { rootMargin: '300px' }).observe(box);
})();
