/* ZombieNotes: киоск-лаборатория. Комната всегда одна, а за дверью место того зомби, которого выбрали на доске:
   data-place="port" (ночной порт, Cordyceps Infected), "blocks" (двор девятиэтажек зимой, Feeding Dead) или "sewer" (коллектор, Drain Hosts).
   Комната и улица заранее просчитаны в Blender (_src/kiosk/): отдельно слой «лампы», отдельно всё остальное.
   Здесь каждый кадр: поворот взгляда, зомби, их тени, отражения, туман или снег.
   Клик по доске подводит камеру, камера ныряет в снимок и выныривает из него уже в месте этого зомби.
   Нет WebGL2? Остаётся картинка. */
(() => {
  'use strict';
  const box = document.querySelector('[data-kiosk]');
  if (!box) return;
  const DIR = box.dataset.kiosk, PLACE = ['blocks', 'sewer'].includes(box.dataset.place) ? box.dataset.place : 'port', canvas = document.createElement('canvas');
  canvas.setAttribute('aria-hidden', 'true');
  const gl = canvas.getContext('webgl2', { alpha: false, antialias: false, depth: false, stencil: false, powerPreference: 'high-performance', failIfMajorPerformanceCaveat: true });
  if (!gl || gl.getParameter(gl.MAX_TEXTURE_SIZE) < 4096) return;
  const calm = matchMedia('(prefers-reduced-motion: reduce)');

  /* Числа из scene.py и zombies.py */
  const CAM = [0, -1.4, 1.5], BOARD = { x: 1.625, y: 3.16, z: 1.52, w: 1.42, h: 1.12 };
  const PHOTOS = [[-0.5, 0.04, 0.035], [-0.17, -0.03, -0.03], [0.17, 0.05, 0.025], [0.5, -0.04, -0.04]], PW = 0.255, PH = 0.355;
  const ANIM = {}; let total = 0;
  for (const [n, len] of [['walkA', 18], ['walkB', 18], ['run', 14], ['come', 18], ['idleA', 14], ['idleB', 14]]) { ANIM[n] = { at: total, len }; total += len; }
  const MAX = 9;

  const VERT = `#version 300 es
  void main(){ vec2 p = vec2((gl_VertexID<<1)&2, gl_VertexID&2); gl_Position = vec4(p*2.-1.,0.,1.); }`;
  const COPY = `#version 300 es
  precision highp float; uniform sampler2D uA; out vec4 o; void main(){ o = texelFetch(uA, ivec2(gl_FragCoord.xy), 0).rrrr; }`;
  const HEAD = `#version 300 es
  precision highp float; precision highp int;
  uniform sampler2D uInL, uInR, uOutL, uOutR, uBoard, uGeo, uMask, uZ, uNoise, uFog;
  uniform vec2 uRes; uniform vec3 uCam; uniform vec2 uRot; uniform float uTan, uT, uFl, uNear, uFade;
  uniform vec4 uA[${MAX}];      // x, y, рост со знаком (минус = идёт влево), кадр
  uniform int uN, uSteps; uniform float uHasBoard;
  out vec4 outColor;
  #define sat(x) clamp(x, 0., 1.)
  const vec3 CAM = vec3(0., -1.4, 1.5), LAMP = vec3(.75, 14.5, 3.45);
  const vec2 HALF = vec2(3.7 / 4.6, 3.7 / 4.6 * 1216. / 2560.);
  const float GROUND = -.03;
  vec3 dec(vec3 c){ return pow(c, vec3(2.6)) * 8.; }
  float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  vec2 proj(vec3 p){ p -= CAM; return vec2(p.x, p.z) / p.y / HALF * .5 + .5; }
  float geo(vec2 uv, vec2 cell){ uv = clamp(uv, vec2(.0008, .0017), vec2(.9992, .9983)); return textureLod(uGeo, (uv + cell) * .5, 0.).r; }

  // кадр зомби: свет сзади слева, сзади справа, спереди, маска
  vec4 cell(vec4 a, vec2 q, float lod){
    float s = abs(a.z); q.x = (q.x - a.x) / (1.76 * a.z) + .5; q.y = (q.y - GROUND + .12 * s) / (2.2 * s);
    if (q.x < .01 || q.x > .99 || q.y < .01 || q.y > .99) return vec4(0.);
    vec2 c = vec2(mod(a.w, 12.), 7. - floor(a.w / 12.));
    q = clamp(q, .004 * exp2(lod), 1. - .004 * exp2(lod));
    vec4 z = textureLod(uZ, (c + q) / vec2(12., 8.), lod); if (a.z < 0.) z.xy = z.yx; return z;
  }
  float shade(vec3 p){                      // доля света фонаря, которую не закрыли зомби
    float s = 1.;
    for (int i = 0; i < uN; i++) {
      float k = (uA[i].y - LAMP.y) / (p.y - LAMP.y); if (k <= .02 || k >= .995) continue;
      vec3 q = LAMP + (p - LAMP) * k;
      s *= 1. - .96 * cell(uA[i], q.xz, sat((1. - k) * 1.4) * 4.).a;
    }
    return s;
  }
  float openings(vec3 p){                   // внутрь киоска свет попадает только через дверь и окно
    vec3 q = LAMP + (p - LAMP) * ((3.28 - LAMP.y) / (p.y - LAMP.y)); float e = .03;
    vec2 d = smoothstep(-e, e, q.xz - vec2(-.95, 0.)) * smoothstep(-e, e, vec2(.65, 2.25) - q.xz);
    vec2 w = smoothstep(-e, e, q.xz - vec2(-3.1, 1.)) * smoothstep(-e, e, vec2(-1.4, 2.2) - q.xz);
    return d.x * d.y + w.x * w.y * .8;
  }
  const vec3 lampC = vec3(1., .5, .17), FOG = vec3(.05, .024, .011);
  vec4 actor(vec4 a, vec3 p, float lod){    // цвет, умноженный на прозрачность
    vec4 z = cell(a, p.xz, lod); if (z.a < .004) return vec4(0.);
    vec3 l = LAMP - vec3(a.x, a.y, 1.2); float d2 = dot(l, l), side = sat(.5 + l.x / sqrt(d2) * .9);
    vec3 b = z.rgb * z.rgb * 2.;
    float back = mix(b.x, b.y, side) * smoothstep(-1., 1.5, l.y) + b.z * .9 * smoothstep(1., -1.5, l.y);
    vec3 c = lampC * back * 26. / (d2 + 4.) * uFl + b.z * FOG + b.z * vec3(.5, .27, .11) * .6 / (1. + (a.y - 3.2) * (a.y - 3.2));
    return vec4(c, z.a);
  }
  vec3 ray(vec2 v){
    float cy = cos(uRot.x), sy = sin(uRot.x), cp = cos(uRot.y), sp = sin(uRot.y);
    vec3 f = vec3(sy * cp, cy * cp, sp), r = vec3(cy, -sy, 0.), u = cross(r, f);
    return normalize(f + r * v.x + u * v.y);
  }
  float toRoom(vec3 rd){                    // расстояние до комнаты и до улицы вдоль луча
    float t = (3.2 - uCam.y) / rd.y;
    for (int i = 0; i < 3; i++) t = (CAM.y + 2.5 / max(geo(proj(uCam + rd * t), vec2(0., 1.)), .05) - uCam.y) / rd.y;
    return t;
  }
  float toQuay(vec3 rd){
    float t = (12. - uCam.y) / rd.y;
    for (int i = 0; i < 2; i++) t = (CAM.y + 4.5 / max(geo(proj(uCam + rd * t), vec2(1., 1.)), .004) - uCam.y) / rd.y;
    return t;
  }`;

  /* Туман с лучами: самый дорогой расчёт, поэтому идёт в маленькую картинку. */
  const FOG = HEAD + `
  void main(){
    vec2 px = gl_FragCoord.xy; vec3 rd = ray((px * 2. - uRes) / uRes.y * uTan);
    float ign = fract(52.9829189 * fract(dot(px + 5.588238 * floor(mod(uT * 30., 64.)), vec2(.06711056, .00583715))));
    float t = toRoom(rd), t1 = t; bool seen = textureLod(uMask, proj(uCam + rd * t), 2.).r < .97;
    if (seen) {
      t1 = min(toQuay(rd), 40.); if (rd.z < 0.) t1 = min(t1, (GROUND - uCam.z) / rd.z);
      for (int i = 0; i < uN; i++) { float k = (uA[i].y - uCam.y) / rd.y; if (k < t1) t1 = mix(t1, k, cell(uA[i], (uCam + rd * k).xz, 2.).a); }
    }
    float t0 = max((.4 - uCam.y) / rd.y, 0.); t1 = min(t1, (14.3 - uCam.y) / rd.y);
    float volO = 0., volI = 0., st = (t1 - t0) / float(uSteps);
    if (st > 0.) for (int i = 0; i < uSteps; i++) {
      vec3 q = uCam + rd * (t0 + (float(i) + ign) * st), d = q - LAMP; bool inn = q.y < 3.28;
      if (!inn && !seen) break;
      float w = inn ? openings(q) : 1.; if (w < .01) continue;
      float n = textureLod(uNoise, q.xz * .11 + vec2(uT * .008, q.y * .13 - uT * .005), 0.).r;
      float s = w * shade(q) * (.25 + 1.3 * n) * exp(-max(q.z, 0.) * .25) / (dot(d, d) + 1.2) * st;
      if (inn) volI += s * 1.5; else volO += s;
    }
    outColor = vec4(sqrt(sat(vec2(volO, volI) * .25)), 0., 1.);
  }`;

  const FRAG = HEAD + `
  void main(){
    vec2 px = gl_FragCoord.xy; vec3 rd = ray((px * 2. - uRes) / uRes.y * uTan);
    float jit = hash(px + fract(uT * 3.71) * 57.), lodPx = uTan * 2. / uRes.y;

    // ---- внутри: где луч встречает комнату
    float t = toRoom(rd); vec3 p = uCam + rd * t; vec2 uv = proj(p);
    if (p.z < .05 && rd.z < 0.) { t = -uCam.z / rd.z; p = uCam + rd * t; }
    float a = smoothstep(.02, .98, texture(uMask, uv).r);
    vec3 inL = dec(texture(uInL, uv).rgb), inR = dec(texture(uInR, uv).rgb);
    float shIn = dot(inL, vec3(1.)) > .004 && p.z < 1.2 ? shade(p) : 1.;
    vec3 room = inL * shIn * uFl + inR;
    if (uHasBoard > 0. && uNear > 0.) {     // вблизи доска берётся из отдельного чёткого снимка
      vec2 b = vec2(p.x - 1.625, p.z - 1.52) / (p.y - 1.66), bu = b / vec2(1., 1944. / 3072.) * .5 + .5;
      vec2 e = smoothstep(vec2(0.), vec2(.02), bu) * smoothstep(vec2(1.), vec2(.98), bu);
      float w = smoothstep(.2, .95, uNear) * e.x * e.y * uHasBoard;
      room = mix(room, dec(texture(uBoard, bu).rgb), w * mix(a, 1., w)); a = mix(a, 1., w * w);
    }

    // ---- снаружи
    vec3 col = vec3(0.); float tout = 0.;
    if (a < .995) {
      float to = toQuay(rd); vec3 q = uCam + rd * to; vec2 uo = proj(q); bool onGround = false;
      if (q.z < .1 && rd.z < 0.) { to = (GROUND - uCam.z) / rd.z; q = uCam + rd * to; onGround = true; }
      vec3 L = dec(texture(uOutL, uo).rgb) * uFl, Rr = dec(texture(uOutR, uo).rgb);
      float sh = q.y < 14.4 ? shade(q + vec3(0., 0., .01)) : 1.;
      col = L * mix(.02, 1., sh) + Rr;
      if (onGround) {                       // отражение: тот же луч, отскочивший от земли
        float wet = geo(uo, vec2(1., 0.));
        vec3 rr = vec3(rd.x, rd.y, -rd.z); vec2 n = texture(uNoise, q.xy * .35 + uT * .004).ra - .5; rr.x += n.x * mix(.16, .035, wet); rr.z += n.y * mix(.1, .02, wet);
        float F = .3 + .7 * pow(1. - abs(rd.z), 4.);
        for (int i = 0; i < uN; i++) { float k = (uA[i].y - q.y) / rr.y; if (k <= 0.) continue; vec4 z = actor(uA[i], q + rr * k, mix(4., 1.2, wet)); col = mix(col, z.rgb * F, z.a * mix(.3, .88, wet)); }
      }
      col = mix(col, FOG, (1. - exp(-max(to - 12., 0.) * .006)) * .7);
      for (int i = 0; i < uN; i++) {
        float k = (uA[i].y - uCam.y) / rd.y; if (k > to + .25) continue;
        vec4 z = actor(uA[i], uCam + rd * k, max(0., log2(k * lodPx / (2.2 / 320.))));
        col = mix(col, z.rgb / max(z.a, .25) + FOG * (1. - exp(-k * .006)), z.a); to = mix(to, min(to, k), z.a);
      }
      tout = min(to, 40.);
    }

    // ---- туман, в котором видно лучи
    vec2 vol = textureLod(uFog, px / uRes, 0.).rg; vol *= vol * 4. * (1. - uNear);
    float hb = dot(LAMP - uCam, rd), hd = length(cross(rd, LAMP - uCam));
    float halo = tout > hb - 1. ? .0022 / (hd * hd + .006) + .010 / (hd + .12) : 0.;
    vec3 fogC = vec3(1., .47, .16) * uFl;
    col = room + (col + fogC * (vol.x * .24 + halo)) * (1. - a) + fogC * vol.y * .42;

    // пылинки в луче из двери
    if (uNear < .9) for (int i = 0; i < 2; i++) {
      float y = 1.1 + 1.2 * float(i); vec3 q = uCam + rd * ((y - uCam.y) / rd.y); float l = openings(q) * step(0., q.z); if (l < .02) continue;
      vec2 g = q.xz * (9. + 4. * float(i)) + vec2(sin(uT * .2 + q.z * 2.) * .5, -uT * .12), id = floor(g); float h = hash(id + float(i) * 17.);
      vec2 o = vec2(hash(id + 3.), hash(id + 5.)) * .6 - .3;
      col += fogC * smoothstep(.07, 0., length(fract(g) - .5 - o)) * step(.72, h) * (.5 + .5 * sin(uT * (.5 + h) + h * 40.)) * l * .16 * shade(q);
    }

    // плёнка
    col *= 1.55; col = (col * (2.51 * col + .03)) / (col * (2.43 * col + .59) + .14); col = pow(sat(col), vec3(1. / 2.2));
    vec2 vg = px / uRes - .5; col *= 1. - .62 * pow(dot(vg, vg) * 1.7, 1.2);
    col *= 1. - .75 * uNear * smoothstep(.42, .95, length((px * 2. - uRes) / uRes.y * uTan / max(uTan, .3) * vec2(.62, .5))); col += (jit - .5) * .035; col *= uFade;
    outColor = vec4(max(col, vec3(.028, .023, .018)), 1.);
  }`;

  /* ================= Двор девятиэтажек (blocks.py, morph.py) =================
     Слой «лампы» тут один: керосинка в живом окне. Луна светит из-за домов, свет киоска выходит в дверь на снег. */
  const BHEAD = `#version 300 es
  precision highp float; precision highp int;
  uniform sampler2D uInL, uInR, uOutL, uOutR, uBoard, uGeo, uMask, uZ, uNoise;
  uniform vec2 uRes; uniform vec3 uCam; uniform vec2 uRot; uniform float uTan, uT, uFl, uNear, uFade, uHasBoard;
  uniform vec4 uA[${MAX}];      // x, y, рост со знаком (минус = смотрит влево), кадр
  uniform float uAz[${MAX}];    // высота лап над землёй
  uniform vec4 uPuff[2];        // снежные облачка от прыжков: x, y, z, возраст
  uniform int uN;
  out vec4 outColor;
  #define sat(x) clamp(x, 0., 1.)
  const vec3 CAM = vec3(0., -1.4, 1.5), WIN = vec3(2.5, 38., 5.35), SRC = vec3(0., -1.3, 2.2), MOON = vec3(-.4415, .8026, .4013);
  const vec2 HALF = vec2(3.7 / 4.6, 3.7 / 4.6 * 1216. / 2560.);
  const float GROUND = -.03;
  const vec3 SKY = vec3(.05, .052, .05), WARM = vec3(1., .6, .3), FOGC = vec3(.022, .023, .022);
  vec3 dec(vec3 c){ return pow(c, vec3(2.6)) * 8.; }
  float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  vec2 proj(vec3 p){ p -= CAM; return vec2(p.x, p.z) / p.y / HALF * .5 + .5; }
  float geo(vec2 uv, vec2 cell){ uv = clamp(uv, vec2(.0008, .0017), vec2(.9992, .9983)); return textureLod(uGeo, (uv + cell) * .5, 0.).r; }

  // кадр морфа: свет сверху, спереди, сзади, маска. Ячейка 3 x 2 м, земля на 0.1 м выше низа
  vec4 cell(int i, vec2 q, float lod){
    vec4 a = uA[i]; float s = abs(a.z); q.x = (q.x - a.x) / (3. * a.z) + .5; q.y = (q.y - GROUND - uAz[i] + .1 * s) / (2. * s);
    if (q.x < .005 || q.x > .995 || q.y < .005 || q.y > .995) return vec4(0.);
    vec2 c = vec2(mod(a.w, 10.), 5. - floor(a.w / 10.));
    q = clamp(q, .003 * exp2(lod), 1. - .003 * exp2(lod));
    return textureLod(uZ, (c + q) / vec2(10., 6.), lod);
  }
  float spill(vec3 p){                      // свет киоска, вышедший через дверь и окна
    vec3 q = SRC + (p - SRC) * ((3.28 - SRC.y) / max(p.y - SRC.y, .01)); float e = .06;
    float d = smoothstep(-e, e, q.x + .95) * smoothstep(-e, e, .65 - q.x) * smoothstep(-e, e, 2.25 - q.z) * smoothstep(-e, e, q.z);
    d += (smoothstep(-e, e, q.x + 3.1) * smoothstep(-e, e, -1.4 - q.x) + smoothstep(-e, e, q.x - 2.65) * smoothstep(-e, e, 3.85 - q.x)) * smoothstep(-e, e, 2.2 - q.z) * smoothstep(-e, e, q.z - 1.05) * .3;
    vec3 v = p - SRC; return d * 9. / (dot(v, v) + 2.);
  }
  vec4 actor(int i, vec3 p, float lod){    // цвет, умноженный на прозрачность
    vec4 z = cell(i, p.xz, lod); if (z.a < .004) return vec4(0.);
    vec3 b = z.rgb * z.rgb * 2., o = vec3(uA[i].x, uA[i].y, uAz[i] + .6);
    vec3 c = b.x * SKY * .42 + b.z * vec3(.06, .062, .06) + b.y * (WARM * spill(o) * .4 + SKY * .14);
    return vec4(c * vec3(.92, .9, .84), z.a);
  }
  float shadow(vec3 q){                     // тени морфа на снегу: от луны, от света киоска и прямо под ним
    float s = 1.;
    for (int i = 0; i < uN; i++) {
      float k = (uA[i].y - q.y) / MOON.y; if (k > .05) s *= 1. - .6 * cell(i, (q + MOON * k).xz, 2.5).a;
      vec3 v = q - SRC; float k2 = (uA[i].y - SRC.y) / v.y; if (k2 > .05 && k2 < .98) s *= 1. - .8 * sat(spill(q) * .6) * cell(i, (SRC + v * k2).xz, 2.).a;
      vec2 d = (q.xy - uA[i].xy) * vec2(1. / (1.3 * abs(uA[i].z)), 2.2);
      s *= 1. - .5 * exp(-dot(d, d) * 2.) * sat(1. - uAz[i] * .7) * step(abs(q.z - uAz[i]), .6);
    }
    return s;
  }
  vec3 ray(vec2 v){
    float cy = cos(uRot.x), sy = sin(uRot.x), cp = cos(uRot.y), sp = sin(uRot.y);
    vec3 f = vec3(sy * cp, cy * cp, sp), r = vec3(cy, -sy, 0.), u = cross(r, f);
    return normalize(f + r * v.x + u * v.y);
  }
  float toRoom(vec3 rd){
    float t = (3.2 - uCam.y) / rd.y;
    for (int i = 0; i < 3; i++) t = (CAM.y + 2.5 / max(geo(proj(uCam + rd * t), vec2(0., 1.)), .05) - uCam.y) / rd.y;
    return t;
  }
  float toOut(vec3 rd){
    float t = (12. - uCam.y) / rd.y;
    for (int i = 0; i < 3; i++) t = (CAM.y + 4.5 / max(geo(proj(uCam + rd * t), vec2(1., 1.)), .004) - uCam.y) / rd.y;
    return t;
  }
  vec3 flakes(vec3 rd, float tmax){         // падающий снег: слои на разной глубине, ветер, около двери тёплые искры
    vec3 s = vec3(0.);
    for (int i = 0; i < 10; i++) {
      float fi = float(i), y = 3.9 + fi * fi * .45 + fi * .9, k = (y - uCam.y) / rd.y; if (k > tmax) break;
      vec3 q = uCam + rd * k; float den = 6.5 / (1. + fi * .45);
      vec2 g = vec2(q.x + sin(uT * .37 + fi * 1.7 + q.z * .2) * .35 + uT * .22, q.z + uT * (.75 + .12 * mod(fi, 3.))) * den;
      vec2 id = floor(g); float h = hash(id + fi * 17.31); if (h < .8) continue;
      vec2 f = fract(g) - .5 - (vec2(hash(id + 2.7), hash(id + 9.1)) - .5) * .6; f.y *= .55;
      float r = .025 + .04 * hash(id + 5.3);
      s += smoothstep(r, r * .15, length(f)) * (SKY * 2.6 + WARM * spill(q) * 1.4) * (1. - fi * .06);
    }
    return s;
  }
  vec3 puffs(vec3 rd, float tmax){          // снег, поднятый прыжком
    vec3 s = vec3(0.);
    for (int i = 0; i < 2; i++) {
      vec4 p = uPuff[i]; if (p.w < 0. || p.w > 1.3) continue;
      float k = (p.y - uCam.y) / rd.y; if (k > tmax) continue;
      vec3 q = uCam + rd * k; vec2 d = (q.xz - vec2(p.x, p.z + .12 + p.w * .35)) / vec2(.35 + p.w * 1.1, .18 + p.w * .45);
      float n = texture(uNoise, q.xz * 1.3 + vec2(0., -p.w * .4) + p.xy * .1).r;
      s += exp(-dot(d, d) * 2.2) * (.4 + n) * pow(1. - p.w / 1.3, 2.) * .7 * (SKY * 4. + WARM * spill(q) * .9);
    }
    return s;
  }`;

  const BFRAG = BHEAD + `
  void main(){
    vec2 px = gl_FragCoord.xy; vec3 rd = ray((px * 2. - uRes) / uRes.y * uTan);
    float jit = hash(px + fract(uT * 3.71) * 57.), lodPx = uTan * 2. / uRes.y;

    // ---- внутри
    float t = toRoom(rd); vec3 p = uCam + rd * t; vec2 uv = proj(p);
    if (p.z < .05 && rd.z < 0.) { t = -uCam.z / rd.z; p = uCam + rd * t; }
    float a = smoothstep(.02, .98, texture(uMask, uv).r);
    vec3 room = dec(texture(uInL, uv).rgb) * uFl + dec(texture(uInR, uv).rgb);
    if (uHasBoard > 0. && uNear > 0.) {
      vec2 b = vec2(p.x - 1.625, p.z - 1.52) / (p.y - 1.66), bu = b / vec2(1., 1944. / 3072.) * .5 + .5;
      vec2 e = smoothstep(vec2(0.), vec2(.02), bu) * smoothstep(vec2(1.), vec2(.98), bu);
      float w = smoothstep(.2, .95, uNear) * e.x * e.y * uHasBoard;
      room = mix(room, dec(texture(uBoard, bu).rgb), w * mix(a, 1., w)); a = mix(a, 1., w * w);
    }

    // ---- снаружи
    vec3 col = vec3(0.);
    if (a < .995) {
      float to = toOut(rd); vec3 q = uCam + rd * to; vec2 uo = proj(q);
      col = dec(texture(uOutL, uo).rgb) * uFl + dec(texture(uOutR, uo).rgb);
      if (q.z < 3.3 && uN > 0) col *= shadow(q);
      if (q.z < .7 && rd.z < 0. && uN > 0) {                // наледь на тропинке отражает
        float wet = geo(uo, vec2(1., 0.));
        if (wet > .03) {
          vec3 rr = vec3(rd.x, rd.y, -rd.z); rr.xz += (texture(uNoise, q.xy * .4).ra - .5) * .05; float F = .3 + .7 * pow(1. - abs(rd.z), 4.);
          for (int i = 0; i < uN; i++) { float k = (uA[i].y - q.y) / rr.y; if (k <= 0.) continue; vec4 z = actor(i, q + rr * k, 1.5); col = mix(col, z.rgb * F, z.a * wet * .8); }
        }
      }
      col = mix(col, FOGC, (1. - exp(-max(to - 8., 0.) * .01)) * .75);
      for (int i = 0; i < uN; i++) {
        float k = (uA[i].y - uCam.y) / rd.y; if (k > to + .25) continue;
        vec4 z = actor(i, uCam + rd * k, max(0., log2(k * lodPx / (2. / 256.))));
        col = mix(col, z.rgb / max(z.a, .25) + FOGC * (1. - exp(-k * .01)), z.a); to = mix(to, min(to, k), z.a);
      }
      float tout = min(to, 80.);
      col += puffs(rd, tout);
      float hb = dot(WIN - uCam, rd), hd = length(cross(rd, WIN - uCam));          // ореол живого окна
      col += WARM * uFl * (tout > hb - 3. ? .00035 / (hd * hd + .02) + .0012 / (hd + .3) : 0.) * (1. - uNear);
      col += flakes(rd, tout) * (1. - uNear * .7);
      col *= 3.;
    }
    col = room + col * (1. - a);

    // плёнка
    col *= 1.55; col = (col * (2.51 * col + .03)) / (col * (2.43 * col + .59) + .14); col = pow(sat(col), vec3(1. / 2.2));
    vec2 vg = px / uRes - .5; col *= 1. - .62 * pow(dot(vg, vg) * 1.7, 1.2);
    col *= 1. - .75 * uNear * smoothstep(.42, .95, length((px * 2. - uRes) / uRes.y * uTan / max(uTan, .3) * vec2(.62, .5))); col += (jit - .5) * .035; col *= uFade;
    outColor = vec4(max(col, vec3(.022, .021, .019)), 1.);
  }`;

  /* ================= Коллектор (sewer.py, host.py) =================
     Слой «лампы» тут один: рабочая лампа на дальней стене, она иногда моргает. Из люка падает холодный столб света.
     Носители бредут по каналу, вода скрывает ноги. Рябь от них и от капель качает отражения. */
  const SHEAD = `#version 300 es
  precision highp float; precision highp int;
  uniform sampler2D uInL, uInR, uOutL, uOutR, uBoard, uGeo, uMask, uZ, uNoise;
  uniform vec2 uRes; uniform vec3 uCam; uniform vec2 uRot; uniform float uTan, uT, uFl, uNear, uFade, uHasBoard;
  uniform vec4 uA[${MAX}];      // x, y, рост со знаком (минус = смотрит влево), кадр
  uniform float uAz[${MAX}];    // высота подошв: дно канала -1.2
  uniform vec4 uDrip[4];        // капли с потолка: x, y, возраст круга
  uniform int uN;
  out vec4 outColor;
  #define sat(x) clamp(x, 0., 1.)
  const vec3 CAM = vec3(0., -1.4, 1.5), LAMP = vec3(-2.2, 14.97, 2.9), SRC = vec3(0., -1.3, 2.2), HATCH = vec3(-.6, 15., 6.8);
  const vec2 HALF = vec2(3.7 / 4.6, 3.7 / 4.6 * 1216. / 2560.);
  const float WATER = -.45, NEARW = 6., FARW = 13.;
  const vec3 LAMPC = vec3(1., .8, .52), COLD = vec3(.55, .72, .66), MIST = vec3(.016, .021, .019), WARM = vec3(1., .6, .3);
  vec3 dec(vec3 c){ return pow(c, vec3(2.6)) * 8.; }
  float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  vec2 proj(vec3 p){ p -= CAM; return vec2(p.x, p.z) / p.y / HALF * .5 + .5; }
  float geo(vec2 uv, vec2 cell){ uv = clamp(uv, vec2(.0008, .0017), vec2(.9992, .9983)); return textureLod(uGeo, (uv + cell) * .5, 0.).r; }

  // кадр носителя: свет сверху, спереди, сзади, маска. Ячейка 1.6 x 2.4 м, подошва на 0.1 м выше низа
  vec4 cell(int i, vec2 q, float lod){
    vec4 a = uA[i]; float s = abs(a.z); q.x = (q.x - a.x) / (1.6 * a.z) + .5; q.y = (q.y - uAz[i] + .1 * s) / (2.4 * s);
    if (q.x < .005 || q.x > .995 || q.y < .005 || q.y > .995) return vec4(0.);
    vec2 c = vec2(mod(a.w, 10.), 4. - floor(a.w / 10.));
    q = clamp(q, .003 * exp2(lod), 1. - .003 * exp2(lod));
    return textureLod(uZ, (c + q) / vec2(10., 5.), lod);
  }
  float spill(vec3 p){                      // свет киоска, вышедший через дверь и окна
    vec3 q = SRC + (p - SRC) * ((3.28 - SRC.y) / max(p.y - SRC.y, .01)); float e = .06;
    float d = smoothstep(-e, e, q.x + .95) * smoothstep(-e, e, .65 - q.x) * smoothstep(-e, e, 2.25 - q.z) * smoothstep(-e, e, q.z);
    d += (smoothstep(-e, e, q.x + 3.1) * smoothstep(-e, e, -1.4 - q.x) + smoothstep(-e, e, q.x - 2.65) * smoothstep(-e, e, 3.85 - q.x)) * smoothstep(-e, e, 2.2 - q.z) * smoothstep(-e, e, q.z - 1.05) * .3;
    vec3 v = p - SRC; return d * 9. / (dot(v, v) + 2.);
  }
  float beamAt(vec3 o){ vec2 d = o.xy - HATCH.xy; return exp(-dot(d, d) * .7); }
  float shade(vec3 p){                      // тени носителей от лампы
    float s = 1.;
    for (int i = 0; i < uN; i++) {
      float k = (uA[i].y - LAMP.y) / (p.y - LAMP.y); if (k <= .02 || k >= .995) continue;
      vec3 q = LAMP + (p - LAMP) * k; s *= 1. - .9 * cell(i, q.xz, sat((1. - k) * 1.4) * 4.).a;
    }
    return s;
  }
  vec4 actor(int i, vec3 p, float lod){    // цвет, умноженный на прозрачность
    vec4 z = cell(i, p.xz, lod); if (z.a < .004) return vec4(0.);
    vec3 b = z.rgb * z.rgb * 2., o = vec3(uA[i].x, uA[i].y, uAz[i] + 1.3), l = LAMP - o; float d2 = dot(l, l); vec3 lit = LAMPC * 16. / (d2 + 3.) * uFl;
    vec3 c = (uA[i].y < LAMP.y ? b.z * lit : b.y * lit * .1) + b.x * COLD * (.035 + .6 * beamAt(o)) + b.y * (WARM * spill(o) * .4 + COLD * .03);   // за решёткой лампа светит в лицо
    return vec4(c * vec3(.4, .46, .42), z.a);
  }
  float wave(vec2 p){                       // высота ряби: течение, круги от носителей и от капель
    float h = (texture(uNoise, p * vec2(.22, .7) + vec2(uT * .035, 0.)).r - .5) * .35;
    for (int i = 0; i < uN; i++) {
      if (uAz[i] > -.6 || uA[i].y > FARW) continue;
      float r = length((p - uA[i].xy) * vec2(.75, 1.3)); h += sin(r * 13. - uT * 4.5) * exp(-r * 1.2) * smoothstep(.1, .35, r) * .6;
    }
    for (int j = 0; j < 4; j++) {
      vec4 d = uDrip[j]; if (d.z < 0. || d.z > 2.5) continue;
      float r = length(p - d.xy), R = d.z * .55; h += sin((r - R) * 26.) * exp(-abs(r - R) * 8.) * (1. - d.z / 2.5) * .7;
    }
    return h;
  }
  vec3 ray(vec2 v){
    float cy = cos(uRot.x), sy = sin(uRot.x), cp = cos(uRot.y), sp = sin(uRot.y);
    vec3 f = vec3(sy * cp, cy * cp, sp), r = vec3(cy, -sy, 0.), u = cross(r, f);
    return normalize(f + r * v.x + u * v.y);
  }
  float toRoom(vec3 rd){
    float t = (3.2 - uCam.y) / rd.y;
    for (int i = 0; i < 3; i++) t = (CAM.y + 2.5 / max(geo(proj(uCam + rd * t), vec2(0., 1.)), .05) - uCam.y) / rd.y;
    return t;
  }
  float toOut(vec3 rd){
    float t = (12. - uCam.y) / rd.y;
    for (int i = 0; i < 3; i++) t = (CAM.y + 4.5 / max(geo(proj(uCam + rd * t), vec2(1., 1.)), .004) - uCam.y) / rd.y;
    return t;
  }`;

  const SFRAG = SHEAD + `
  void main(){
    vec2 px = gl_FragCoord.xy; vec3 rd = ray((px * 2. - uRes) / uRes.y * uTan);
    float jit = hash(px + fract(uT * 3.71) * 57.), lodPx = uTan * 2. / uRes.y;

    // ---- внутри
    float t = toRoom(rd); vec3 p = uCam + rd * t; vec2 uv = proj(p);
    if (p.z < .05 && rd.z < 0.) { t = -uCam.z / rd.z; p = uCam + rd * t; }
    float a = smoothstep(.02, .98, texture(uMask, uv).r);
    vec3 room = dec(texture(uInL, uv).rgb) * uFl + dec(texture(uInR, uv).rgb);
    if (uHasBoard > 0. && uNear > 0.) {
      vec2 b = vec2(p.x - 1.625, p.z - 1.52) / (p.y - 1.66), bu = b / vec2(1., 1944. / 3072.) * .5 + .5;
      vec2 e = smoothstep(vec2(0.), vec2(.02), bu) * smoothstep(vec2(1.), vec2(.98), bu);
      float w = smoothstep(.2, .95, uNear) * e.x * e.y * uHasBoard;
      room = mix(room, dec(texture(uBoard, bu).rgb), w * mix(a, 1., w)); a = mix(a, 1., w * w);
    }

    // ---- снаружи
    vec3 col = vec3(0.);
    if (a < .995) {
      float to = toOut(rd); vec3 q = uCam + rd * to; vec2 uo = proj(q);
      float tw = rd.z < 0. ? (WATER - uCam.z) / rd.z : 1e9; vec3 qw = uCam + rd * tw;
      bool wat = qw.y > NEARW + .05 && qw.y < FARW - .05 && tw < to + .5;
      vec2 g = vec2(0.);
      if (wat) {                            // рябь качает отражение в воде
        to = tw; q = qw; float h0 = wave(q.xy);
        g = vec2(wave(q.xy + vec2(.03, 0.)) - h0, wave(q.xy + vec2(0., .03)) - h0) / .03;
        uo = proj(q) + g * vec2(.0035, .009);
      }
      col = dec(texture(uOutL, uo).rgb) * uFl * mix(.12, 1., q.y < 14.9 ? shade(q + vec3(0., 0., .01)) : 1.) + dec(texture(uOutR, uo).rgb);
      if (wat) {
        vec3 rr = vec3(rd.x, rd.y, -rd.z); rr.xz += g * vec2(.02, .04); float F = .3 + .7 * pow(1. - abs(rd.z), 4.);
        for (int i = 0; i < uN; i++) { float k = (uA[i].y - q.y) / rr.y; if (k <= 0.) continue; vec4 z = actor(i, q + rr * k, 1.5); col = mix(col, z.rgb * F * .7, z.a * .55); }
        col += (LAMPC * uFl * .012 + COLD * .004) * smoothstep(.6, 2.5, length(g));          // блики на гребнях
        vec2 fd = (q.xy - vec2(1.7, 12.55)) * vec2(1., 2.2);                                // пена под трубой
        col += COLD * .03 * smoothstep(.55, .85, texture(uNoise, q.xy * 2.2 + vec2(0., uT * .25)).r) * exp(-dot(fd, fd) * 1.2);
      }
      if (abs(q.x - 1.7) < .45 && abs(q.y - 13.) < .12 && q.z > WATER - .05 && q.z < .05) {   // струя из трубы
        float n = texture(uNoise, vec2(q.x * 1.7, q.z * .5 + uT * .9)).r; col += (LAMPC * .07 * uFl + COLD * .02) * smoothstep(.45, .85, n);
      }
      col = mix(col, MIST, (1. - exp(-max(to - 6., 0.) * .03)) * .6);
      for (int i = 0; i < uN; i++) {
        float k = (uA[i].y - uCam.y) / rd.y;
        if (k > to + .25) {                 // под водой ноги видны едва-едва
          if (wat && uAz[i] < -.6 && uA[i].y < FARW) { vec4 z = actor(i, uCam + rd * k, 2.); col = mix(col, z.rgb * .12 + MIST, z.a * .22); }
          continue;
        }
        vec4 z = actor(i, uCam + rd * k, max(0., log2(k * lodPx / (2.4 / 384.))));
        col = mix(col, z.rgb / max(z.a, .25) + MIST * (1. - exp(-k * .03)), z.a); to = mix(to, min(to, k), z.a);
      }
      float tout = min(to, 60.);
      // столб света из люка
      vec2 o = uCam.xy - HATCH.xy; float L2 = dot(rd.xy, rd.xy), tb = -dot(o, rd.xy) / L2;
      if (tb > 0. && tb < tout + .5) {
        vec3 pb = uCam + rd * tb; float d = length(pb.xy - HATCH.xy), r = .4 + .2 * (HATCH.z - pb.z);
        float n = texture(uNoise, vec2(pb.z * .12 - uT * .015, d * .6 + uT * .01)).r;
        col += COLD * smoothstep(r, r * .15, d) * step(-.1, pb.z) * (.35 + n) * .05 * r / sqrt(L2) * (1. - uNear * .6);
      }
      // низкий туман над водой
      float tm = (-.1 - uCam.z) / rd.z;
      if (rd.z < 0. && tm < tout) {
        vec3 pm = uCam + rd * tm;
        if (pm.y > NEARW - .5 && pm.y < FARW + 1.) {
          float n = texture(uNoise, pm.xy * vec2(.09, .25) + vec2(uT * .018, uT * .004)).r; vec3 dl = pm - LAMP;
          col += (MIST * 2.5 + LAMPC * uFl * .25 / (6. + dot(dl, dl)) + COLD * .03 * beamAt(pm)) * smoothstep(.3, .85, n) * .6;
        }
      }
      float hb = dot(LAMP - uCam, rd), hd = length(cross(rd, LAMP - uCam));                    // ореол лампы
      col += LAMPC * uFl * (tout > hb - 1. ? .0016 / (hd * hd + .006) + .006 / (hd + .12) : 0.) * (1. - uNear);
      col *= 1.6;
    }
    col = room + col * (1. - a);

    // плёнка
    col *= 1.55; col = (col * (2.51 * col + .03)) / (col * (2.43 * col + .59) + .14); col = pow(sat(col), vec3(1. / 2.2));
    vec2 vg = px / uRes - .5; col *= 1. - .62 * pow(dot(vg, vg) * 1.7, 1.2);
    col *= 1. - .75 * uNear * smoothstep(.42, .95, length((px * 2. - uRes) / uRes.y * uTan / max(uTan, .3) * vec2(.62, .5))); col += (jit - .5) * .035; col *= uFade;
    outColor = vec4(max(col, vec3(.018, .021, .02)), 1.);
  }`;

  /* ================= WebGL: обвязка ================= */
  const parallel = gl.getExtension('KHR_parallel_shader_compile');
  function build(frag) {
    const p = gl.createProgram();
    const sh = [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, frag]].map(([type, src]) => {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(p, s); return s;
    });
    gl.linkProgram(p); return { p, sh, u: {} };
  }
  async function finish(g) {
    while (parallel && !gl.getProgramParameter(g.p, parallel.COMPLETION_STATUS_KHR)) await new Promise((r) => setTimeout(r, 40));
    if (!gl.getProgramParameter(g.p, gl.LINK_STATUS)) throw new Error(g.sh.map((s) => gl.getShaderInfoLog(s)).join('\n') || gl.getProgramInfoLog(g.p));
    for (let i = gl.getProgramParameter(g.p, gl.ACTIVE_UNIFORMS) - 1; i >= 0; i--) { const n = gl.getActiveUniform(g.p, i).name.replace('[0]', ''); g.u[n] = gl.getUniformLocation(g.p, n); }
    return g;
  }
  async function picture(name) { const i = new Image(); i.src = `${DIR}${name}.webp`; await i.decode(); return i; }
  function setTex(min) {
    for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, min]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  }
  function texture(src, mip = true, gray = false) {
    const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true); gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    gl.texImage2D(gl.TEXTURE_2D, 0, gray ? gl.R8 : gl.RGBA8, gray ? gl.RED : gl.RGBA, gl.UNSIGNED_BYTE, src);
    setTex(mip ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR);
    if (mip) gl.generateMipmap(gl.TEXTURE_2D);
    return t;
  }
  function noise() {
    const N = 128, d = new Uint8Array(N * N * 4); let seed = 7;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    const layer = (n) => {
      const g = Float32Array.from({ length: n * n }, rnd), at = (p, q) => g[(q % n) * n + (p % n)];
      return (u, v) => {
        const x = u * n, y = v * n, i = x | 0, j = y | 0; let a = x - i, b = y - j; a = a * a * (3 - 2 * a); b = b * b * (3 - 2 * b);
        return (at(i, j) * (1 - a) + at(i + 1, j) * a) * (1 - b) + (at(i, j + 1) * (1 - a) + at(i + 1, j + 1) * a) * b;
      };
    };
    for (let c = 0; c < 4; c++) {
      const ls = [4, 8, 16, 32].map(layer);
      for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
        let s = 0, a = 0.5; for (const l of ls) { s += l(x / N, y / N) * a; a *= 0.55; }
        d[(y * N + x) * 4 + c] = clamp((s - 0.25) / 0.5 * 255, 0, 255);
      }
    }
    const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, N, N, 0, gl.RGBA, gl.UNSIGNED_BYTE, d); gl.generateMipmap(gl.TEXTURE_2D); return t;
  }
  /* Четыре серых листа складываются в одну текстуру, по каналу на лист. */
  async function zombieSheet(copy) {
    const im = await Promise.all([0, 1, 2, 3].map((k) => picture(`zombie-${k}`))), w = im[0].naturalWidth, h = im[0].naturalHeight;
    const t = gl.createTexture(), fb = gl.createFramebuffer();
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, t); gl.texStorage2D(gl.TEXTURE_2D, 6, gl.RGBA8, w, h);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    gl.useProgram(copy.p); gl.viewport(0, 0, w, h); gl.uniform1i(copy.u.uA, 0);
    im.forEach((s, k) => { const x = texture(s, false, true); gl.colorMask(k === 0, k === 1, k === 2, k === 3); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.deleteTexture(x); });
    gl.colorMask(true, true, true, true); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.deleteFramebuffer(fb);
    gl.bindTexture(gl.TEXTURE_2D, t); gl.generateMipmap(gl.TEXTURE_2D); setTex(gl.LINEAR_MIPMAP_LINEAR); return t;
  }

  /* ================= Зомби ================= */
  const rand = (a, b) => a + Math.random() * (b - a), clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const edge = (y) => (y + 1.4) * 0.84 + 1;                 // за этой границей их уже не видно
  // метров за один цикл шагов, длина цикла в секундах
  const GAIT = { walkA: [0.95, 1.7], walkB: [1.02, 1.35], run: [2.7, 0.62], come: [0.8, 1.6], idleA: [0, 4.2], idleB: [0, 5.2] };
  const crowd = [
    { n: 'idleA', x: -1.35, y: 10.8, dir: 1, s: 1 }, { n: 'idleB', x: 1.45, y: 13.1, dir: 1, s: 1.04 }, { n: 'idleA', x: 7.6, y: 9.6, dir: -1, s: 0.98 },
    { n: 'walkA', x: -2.6, y: 8.2, dir: 1, s: 1.02 }, { n: 'walkB', x: 5, y: 11.8, dir: -1, s: 0.97 }, { n: 'walkA', x: -7, y: 12.6, dir: 1, s: 0.95 },
    { n: 'come', x: 0.35, y: 12.2, dir: 1, s: 1 }, { n: 'run', x: 99, y: 7.2, dir: -1, s: 0.98, wait: 3.5 },
  ].map((z, i) => ({ ...z, ph: (i * 0.37) % 1, wait: z.wait || 0 }));
  function live(dt) {
    for (const z of crowd) {
      if (z.wait > 0) { z.wait -= dt; if (z.wait <= 0) z.x = -z.dir * edge(z.y); continue; }
      const [stride, time] = GAIT[z.n]; z.ph = (z.ph + dt / time) % 1;
      if (z.n === 'come') {                                  // бредёт к киоску, потом сворачивает
        z.y -= stride / time * dt; z.x += dt * 0.06;
        if (z.y < 6.4) { z.n = Math.random() < 0.5 ? 'walkA' : 'walkB'; z.dir = Math.random() < 0.5 ? -1 : 1; z.turned = true; }
        continue;
      }
      if (!stride) continue;
      z.x += z.dir * stride / time * dt * z.s;
      if (z.x * z.dir > edge(z.y)) {
        if (z.turned) { z.turned = false; z.n = 'come'; z.x = rand(-1.6, 0.6); z.y = 15.6; continue; }
        const fast = z.n === 'run'; z.dir = Math.random() < 0.5 ? -1 : 1; z.x = 99;
        z.y = fast ? rand(5.4, 9) : rand(6.4, 13.4); z.wait = fast ? rand(5, 13) : rand(0.5, 5);
        if (!fast) z.n = Math.random() < 0.5 ? 'walkA' : 'walkB';
      }
    }
  }
  const data = new Float32Array(MAX * 4);
  function upload(u) {
    const on = crowd.filter((z) => z.wait <= 0).sort((a, b) => b.y - a.y);
    on.forEach((z, i) => { const a = ANIM[z.n]; data.set([z.x, z.y, z.s * z.dir, a.at + Math.floor(z.ph * a.len) % a.len], i * 4); });
    gl.uniform4fv(u.uA, data); gl.uniform1i(u.uN, on.length);
  }
  /* Фонарь горит ровно, изредка проседает. Частых вспышек нет. */
  function lampLight(t) {
    if (calm.matches) return 1;
    const n = Math.sin(t * 0.61) * Math.sin(t * 0.97 + 1) * Math.sin(t * 0.23 + 2), dip = clamp((Math.abs(n) - 0.52) / 0.14, 0, 1);
    return (0.96 + 0.04 * Math.sin(t * 5.1) * Math.sin(t * 3.3)) * (1 - dip * (0.5 + 0.3 * Math.sin(t * 11)));
  }

  /* ================= Двор: морф =================
     Один морф ходит по маршрутам: бег прыжками, прыжок на козырёк, гаражи или перекладину качелей, сидит, озирается, уходит.
     Кадры из morph.py: бег 12, прыжок 16, сидит 16, шаг 16. Высоты: козырьки 2.98, гаражи 2.66, качели 2.35. */
  const MF = { bound: [0, 12], leap: [12, 16], perch: [28, 16], walk: [44, 16] }, SNOW = 0.06;
  const ROUTES = [
    { w: 1, at: [-13, 35.6, SNOW], go: [['run', -4.3, 35.1, SNOW], ['leap', -0.5, 37.1, 2.98, 1.3], ['perch', 5.5], ['leap', 2.9, 33.0, SNOW, 1.1], ['run', 15, 29.5, SNOW]] },
    { w: 1, at: [-12, 9.6, SNOW], go: [['run', -2.9, 8.7, SNOW], ['leap', 2.5, 8.3, SNOW, 0.9], ['run', 5.3, 10.9, SNOW], ['leap', 9.6, 14.6, 2.66, 1.1], ['perch', 4.5], ['walk', 13.6, 15.2, 2.66], ['leap', 20, 12.8, SNOW, 1.2]] },
    { w: 1, at: [-13.4, 11.5, SNOW], go: [['run', -12, 19.5, SNOW], ['leap', -13.1, 24.4, 2.98, 1.0], ['perch', 4], ['leap', -8.4, 22.6, SNOW, 0.9], ['run', -5.2, 21.6, SNOW], ['leap', -3.4, 21.05, 2.35, 0.8], ['perch', 3.2], ['leap', 0.9, 24.6, SNOW, 1.0], ['run', 7, 31.5, SNOW]] },
    { w: 0.35, at: [9, 6.3, SNOW], go: [['run', 2.3, 6.4, SNOW], ['leap', -3.6, 6.8, SNOW, 0.95], ['run', -11, 7.2, SNOW]] },
  ];
  const mo = { on: false, x: 0, y: 0, z: 0, dir: 1, n: 'perch', ph: 0, go: null, i: 0, t: 0, wait: 1.2, last: -1, from: null };
  const puffs = new Float32Array([0, 0, 0, -1, 0, 0, 0, -1]); let puffAt = 0;
  function puff(x, y, z) { puffs.set([x, y, z, 0], puffAt * 4); puffAt = (puffAt + 1) % 2; }
  function pick() {
    const ok = ROUTES.map((r, i) => (i === mo.last ? 0 : r.w)), sum = ok.reduce((a, b) => a + b, 0); let r = Math.random() * sum, i = 0;
    while ((r -= ok[i]) > 0) i++;
    const R = ROUTES[i]; mo.last = i; [mo.x, mo.y, mo.z] = R.at; mo.go = R.go; mo.i = -1; mo.on = true; nextStep();
  }
  function nextStep() {
    mo.i++; mo.t = 0; const s = mo.go[mo.i];
    if (!s) { mo.on = false; mo.wait = rand(4, 10); return; }
    mo.from = [mo.x, mo.y, mo.z];
    if (s[0] !== 'perch' && Math.abs(s[1] - mo.x) > 0.05) mo.dir = Math.sign(s[1] - mo.x);
    mo.n = s[0] === 'run' ? 'bound' : s[0]; if (s[0] === 'leap') mo.ph = 0;
  }
  function liveB(dt) {
    for (let k = 0; k < 2; k++) if (puffs[k * 4 + 3] >= 0) puffs[k * 4 + 3] += dt;
    if (!mo.on) { mo.wait -= dt; if (mo.wait <= 0) pick(); return; }
    const s = mo.go[mo.i]; mo.t += dt;
    if (s[0] === 'perch') { mo.ph = (mo.ph + dt / 3.4) % 1; if (mo.t > s[1]) nextStep(); return; }
    const [x0, y0, z0] = mo.from, dx = s[1] - x0, dy = s[2] - y0, d = Math.hypot(dx, dy);
    if (s[0] === 'leap') {
      const T = 0.42 + d * 0.065, u = Math.min(1, mo.t / T), k = clamp((u - 0.12) / 0.76, 0, 1), was = mo.ph;
      mo.ph = u; mo.x = x0 + dx * k; mo.y = y0 + dy * k; mo.z = z0 + (s[3] - z0) * k + s[4] * 4 * k * (1 - k);
      if (was < 0.12 && u >= 0.12 && z0 < 0.2) puff(x0, y0, z0);
      if (u >= 1) { if (s[3] < 0.2) puff(mo.x, mo.y, mo.z); nextStep(); }
      return;
    }
    const [stride, time] = s[0] === 'run' ? [1.7, 0.33] : [0.85, 1.25], v = stride / time, done = Math.min(1, (mo.t * v) / Math.max(d, 1e-3));
    mo.ph = (mo.ph + dt / time) % 1; mo.x = x0 + dx * done; mo.y = y0 + dy * done; mo.z = z0 + (s[3] - z0) * done;
    if (done >= 1) nextStep();
  }
  const az = new Float32Array(MAX);
  function uploadB(u) {
    if (mo.on) {
      const [a, n] = MF[mo.n], f = mo.n === 'leap' ? a + Math.min(n - 1, Math.floor(mo.ph * n)) : a + Math.floor(mo.ph * n) % n;
      data.set([mo.x, mo.y, mo.dir, f], 0); az[0] = mo.z; gl.uniform4fv(u.uA, data); gl.uniform1fv(u.uAz, az);
    }
    gl.uniform1i(u.uN, mo.on ? 1 : 0); gl.uniform4fv(u.uPuff, puffs);
  }
  /* Керосинка в окне дрожит, изредка почти гаснет. */
  function oilLight(t) {
    if (calm.matches) return 1;
    const dip = clamp((Math.sin(t * 0.31) * Math.sin(t * 0.83 + 2) - 0.7) / 0.2, 0, 1);
    return (0.9 + 0.06 * Math.sin(t * 9.3) * Math.sin(t * 4.7 + 1) + 0.04 * Math.sin(t * 2.1)) * (1 - dip * 0.55);
  }
  /* ================= Коллектор: носители =================
     Двое бредут по каналу и замирают, третий стоит за решёткой тоннеля. На резкий звук (капля рядом, клик по сцене) дёргаются:
     выпрямляются, и из затылка высовывается червь. Кадры из host.py: бредёт 16, замер 16, рывок 12. */
  const HF = { wade: [0, 16], listen: [16, 16], react: [32, 12] }, BED = -0.95;          // стоят на иле: вода до колен
  const hosts = [
    { x: -3.2, y: 9.2, z: BED, dir: 1, s: 1, n: 'wade', ph: 0, t: 0, idle: rand(6, 9) },
    { x: 1.1, y: 11.7, z: BED, dir: -1, s: 0.96, n: 'listen', ph: 0.4, t: 0, idle: 4 },
    { x: -7.1, y: 16.18, z: -0.5, dir: 1, s: 1.03, n: 'listen', ph: 0.7, t: 0, idle: 0, fixed: true },
  ];
  const DRIPS = [[-5.2, 8.4, 5.3], [0.9, 10.8, 7.1], [3.6, 7.6, 4.4], [-1.0, 11.9, 9.7]], drips = new Float32Array(16);
  function startle(x, y, r) {
    for (const h of hosts) if (h.n !== 'react' && Math.hypot(h.x - x, h.y - y) < r) { h.n = 'react'; h.t = 0; h.ph = 0; }
  }
  function liveS(dt) {
    DRIPS.forEach(([x, y, per], j) => {
      const was = drips[j * 4 + 2], age = (clock + j * 1.7) % per;
      if (age < was && Math.random() < 0.6) startle(x, y, 2.4);
      drips.set([x, y, age, 0], j * 4);
    });
    for (const h of hosts) {
      if (h.n === 'react') { h.t += dt; h.ph = Math.min(1, h.t / 1.15); if (h.t >= 1.15) { h.n = 'listen'; h.idle = rand(1.5, 3); } continue; }
      if (h.n === 'listen') { h.ph = (h.ph + dt / 3.2) % 1; if (h.fixed || (h.idle -= dt) > 0) continue; h.n = 'wade'; h.idle = rand(5, 10); if (Math.random() < 0.3) h.dir *= -1; continue; }
      h.ph = (h.ph + dt / 1.7) % 1; h.x += h.dir * 0.5 * h.s * dt;
      if ((h.idle -= dt) <= 0) { h.n = 'listen'; h.idle = rand(2, 5); }
      if (h.x * h.dir > 15.5) h.x = -h.dir * 15.5;          // ушёл в боковую арку, вернётся с другой стороны
    }
  }
  function uploadS(u) {
    [...hosts].sort((a, b) => b.y - a.y).forEach((h, i) => {
      const [a, n] = HF[h.n], f = h.n === 'react' ? a + Math.min(n - 1, Math.floor(h.ph * n)) : a + Math.floor(h.ph * n) % n;
      data.set([h.x, h.y, h.s * h.dir, f], i * 4); az[i] = h.z;
    });
    gl.uniform4fv(u.uA, data); gl.uniform1fv(u.uAz, az); gl.uniform1i(u.uN, hosts.length); gl.uniform4fv(u.uDrip, drips);
  }
  /* Рабочая лампа гудит ровно, изредка моргает. */
  function workLight(t) {
    if (calm.matches) return 1;
    const f = Math.sin(t * 0.43) * Math.sin(t * 1.31 + 1), buzz = f > 0.84 ? (Math.sin(t * 47) > 0.2 ? 0.2 : 1) : 1;
    return (0.95 + 0.05 * Math.sin(t * 7.3)) * buzz;
  }
  const P = PLACE === 'blocks' ? { live: liveB, upload: uploadB, light: oilLight, frag: BFRAG, fog: null }
    : PLACE === 'sewer' ? { live: liveS, upload: uploadS, light: workLight, frag: SFRAG, fog: null }
    : { live, upload, light: lampLight, frag: FRAG, fog: FOG };

  /* ================= Камера ================= */
  let W = 1, Hh = 1, tan = 0.3, yaw0 = 0, scale = 1, tw = 0.6, narrow = 0;
  const want = { x: 0, y: 0 }, look = { x: 0, y: 0 };
  let near = 0, nearTo = 0, dive = null, fade = 1, cam = null;
  const ease = (x) => x * x * x * (x * (x * 6 - 15) + 10), mix = (a, b, k) => a + (b - a) * k;
  function size() {
    W = box.clientWidth; Hh = box.clientHeight; const asp = W / Hh; narrow = clamp((1.8 - asp) / 0.6, 0, 1); tan = clamp(0.7 / asp, 0.292, 0.335) + 0.015 * narrow; tw = tan * asp;
    yaw0 = Math.min(0.155, Math.max(0, 0.7 - tw)) * narrow;     // на узком экране смотрим между дверью и доской
    const w = Math.round(Math.min(W * Math.min(devicePixelRatio || 1, 2) * scale, 2200)), h = Math.round(w / asp);
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  }
  function camera() {
    const room = clamp(0.79 - tw, 0.02, 0.11 - 0.06 * narrow), k = ease(near);
    const base = { x: CAM[0] + look.x * 0.1, y: CAM[1], z: CAM[2] + look.y * 0.03, yaw: yaw0 + look.x * room * 0.8, pitch: look.y * 0.022 - 0.024 * (1 - narrow) };
    const b = { x: BOARD.x + look.x * 0.05, y: BOARD.y - Math.max(0.66 / tan, 0.8 / tw), z: BOARD.z + look.y * 0.02, yaw: -look.x * 0.012, pitch: 0 };
    const c = {}; for (const i in base) c[i] = mix(base[i], b[i], k);
    if (dive) { const q = ease(dive.k), [px, pz] = dive.at; c.x = mix(c.x, BOARD.x + px, q); c.z = mix(c.z, BOARD.z + pz + 0.03, q); c.y = mix(c.y, BOARD.y - 0.2 / Math.min(tan, tw), q); }
    return c;
  }
  function toScreen(x, y, z) {
    const c = cam, sy = Math.sin(c.yaw), cy = Math.cos(c.yaw), sp = Math.sin(c.pitch), cp = Math.cos(c.pitch), dx = x - c.x, dy = y - c.y, dz = z - c.z;
    const f = dx * sy * cp + dy * cy * cp + dz * sp, r = dx * cy - dy * sy, u = -dx * sy * sp - dy * cy * sp + dz * cp;
    return [W / 2 + r / f / tan * Hh / 2, Hh / 2 - u / f / tan * Hh / 2];
  }

  /* ================= Доска ================= */
  const open = box.querySelector('.board-open'), label = open.querySelector('span'), back = box.querySelector('.board-back'), picks = [...box.querySelectorAll('.board-pick')];
  function place(el, x, z, w, h, rot = 0) {
    const a = toScreen(x - w / 2, BOARD.y, z), b = toScreen(x + w / 2, BOARD.y, z), c = toScreen(x, BOARD.y, z + h / 2), d = toScreen(x, BOARD.y, z - h / 2);
    el.style.width = `${b[0] - a[0]}px`; el.style.height = `${d[1] - c[1]}px`; el.style.transform = `translate(${a[0]}px, ${c[1]}px) rotate(${-rot}rad)`;
  }
  function layout() {
    if (near < 0.5) {
      place(open, BOARD.x, BOARD.z, BOARD.w, BOARD.h);
      const mid = toScreen(BOARD.x, BOARD.y, BOARD.z)[0], half = label.offsetWidth / 2 + 10;      // надпись не уходит за край экрана
      label.style.marginLeft = `${Math.min(0, W - half - mid)}px`;
    }
    if (near > 0) picks.forEach((el, i) => place(el, BOARD.x + PHOTOS[i][0], BOARD.z + PHOTOS[i][1], PW, PH, PHOTOS[i][2]));
  }
  function step(to, focus) {
    nearTo = to; box.classList.toggle('is-near', !!to); if (calm.matches) near = to;
    if (focus) requestAnimationFrame(() => (to ? picks[0] : open).focus({ preventScroll: true }));
    kick();
  }
  open.addEventListener('click', (e) => step(1, e.detail === 0));
  back.addEventListener('click', (e) => step(0, e.detail === 0));
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && nearTo) step(0, true); });
  canvas.addEventListener('click', () => { if (nearTo && !dive) step(0); else if (!nearTo && PLACE === 'sewer') startle(0, 10, 99); });   // в коллекторе клик = резкий звук
  picks.forEach((el, i) => el.href && el.addEventListener('click', (e) => {   // камера ныряет в снимок, потом открывается статья
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const to = el.getAttribute('href');
    if (to.startsWith('#')) {                                // свой зомби: отходим от доски и листаем к статье
      e.preventDefault(); step(0); document.querySelector(to)?.scrollIntoView({ behavior: calm.matches ? 'auto' : 'smooth' }); return;
    }
    if (calm.matches || dead) return;
    e.preventDefault(); if (dive) return;
    try { sessionStorage.setItem('zn-dive', JSON.stringify({ i, t: Date.now() })); } catch { /* без памяти просто откроется статья */ }
    dive = { k: 0, at: PHOTOS[i] }; setTimeout(() => { location.href = el.href; }, 850); kick();
  }));
  addEventListener('pageshow', (e) => { if (e.persisted) { dive = null; fade = 1; box.classList.remove('is-arriving'); kick(); } });
  /* Пришли сюда нырком в снимок: выныриваем из того же снимка на доске уже здесь, потом отходим от доски. */
  let came = null;
  try { came = JSON.parse(sessionStorage.getItem('zn-dive')); sessionStorage.removeItem('zn-dive'); } catch { came = null; }
  if (came && PHOTOS[came.i] && Date.now() - came.t < 8000 && !calm.matches && !location.hash) {
    near = nearTo = 1; dive = { k: 1, at: PHOTOS[came.i], back: true }; fade = 0; box.classList.add('is-arriving');
  }
  box.addEventListener('pointermove', (e) => {
    const r = box.getBoundingClientRect(); want.x = clamp((e.clientX - r.left) / r.width * 2 - 1, -1, 1); want.y = clamp(1 - (e.clientY - r.top) / r.height * 2, -1, 1); kick();
  }, { passive: true });
  box.addEventListener('pointerleave', () => { want.x = want.y = 0; kick(); });

  /* ================= Цикл ================= */
  let main, fog = null, mist = null, tex, fence = null, busy = false, raf = 0, last = 0, clock = 20, visible = true, dead = false, shown = false, slow = 16, frames = 0, hasBoard = 0;
  let steps = matchMedia('(pointer: coarse)').matches ? 8 : 20;
  async function loadBoard() {
    try { const i = await picture('board'); gl.activeTexture(gl.TEXTURE0); tex.uBoard = texture(i); hasBoard = 1; kick(); } catch { /* останется общий снимок */ }
  }
  function pass(g, w, h, skip) {
    const u = g.u; gl.viewport(0, 0, w, h); gl.useProgram(g.p);
    Object.entries(tex).forEach(([n, t], i) => { if (n === skip) return; gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(u[n], i); });
    gl.uniform2f(u.uRes, w, h); gl.uniform3f(u.uCam, cam.x, cam.y, cam.z); gl.uniform2f(u.uRot, cam.yaw, cam.pitch);
    for (const [n, v] of [['uTan', tan], ['uT', clock % 900], ['uFl', P.light(clock)], ['uNear', ease(near)], ['uFade', fade], ['uHasBoard', hasBoard]]) gl.uniform1f(u[n], v);
    gl.uniform1i(u.uSteps, steps); P.upload(u); gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  function mistSize() {
    const h = 200, w = Math.round(h * W / Hh); if (mist && mist.w === w) return;
    if (mist) { gl.deleteTexture(tex.uFog); gl.deleteFramebuffer(mist.fb); }
    const t = gl.createTexture(), fb = gl.createFramebuffer(); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, t); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, w, h); setTex(gl.LINEAR);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0); mist = { w, h, fb }; tex.uFog = t;
  }
  function draw() {
    cam = camera(); if (fog) mistSize();
    if (fog && near < 1) { gl.activeTexture(gl.TEXTURE0 + Object.keys(tex).indexOf('uFog')); gl.bindTexture(gl.TEXTURE_2D, null); gl.bindFramebuffer(gl.FRAMEBUFFER, mist.fb); pass(fog, mist.w, mist.h, 'uFog'); }
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); pass(main, canvas.width, canvas.height);
    fence = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0); gl.flush(); layout();
  }
  function frame(now) {
    raf = 0; if (dead || !visible || document.hidden) return;
    if (fence) {                                            // видеокарта ещё занята прошлым кадром: не копим очередь
      const s = gl.clientWaitSync(fence, 0, 0);
      if (s === gl.TIMEOUT_EXPIRED) { busy = true; raf = requestAnimationFrame(frame); return; }
      gl.deleteSync(fence); fence = null;
    }
    const gap = now - last; if (gap < 1000 / 62 - 1) { raf = requestAnimationFrame(frame); return; }
    last = now; const dt = Math.min(gap / 1000, 0.05), k = 1 - Math.exp(-dt * 3.2);
    if (!calm.matches) { clock += dt; P.live(dt); look.x += (want.x - look.x) * k; look.y += (want.y - look.y) * k; }
    near += clamp(nearTo - near, -dt / 1.5, dt / 1.5);
    if (dive && dive.back) {                                // выныриваем: сперва из снимка, потом от доски
      if (shown) dive.k = Math.max(0, dive.k - dt / 0.9);
      fade = 1 - clamp((dive.k - 0.55) / 0.4, 0, 1);
      if (!dive.k) { dive = null; box.classList.remove('is-arriving'); step(0); }
    } else if (dive) { dive.k = Math.min(1, dive.k + dt / 0.8); fade = 1 - clamp((dive.k - 0.55) / 0.4, 0, 1); }
    draw();
    if (!shown) { shown = true; box.classList.add('is-live'); if (!hasBoard) setTimeout(loadBoard, 600); }
    if (gap < 3000 && ++frames > 8) {                       // слабая видеокарта: рисуем мельче
      slow = slow * 0.88 + (busy ? Math.min(gap, 160) : 16) * 0.12; busy = false;
      if (slow > 26 && frames > 24 && scale > 0.35) { scale = Math.max(0.35, scale * clamp(Math.sqrt(19 / slow), 0.55, 0.9)); steps = Math.max(8, steps - 4); slow = 16; frames = 0; size(); }
    }
    if (!calm.matches || near !== nearTo || dive) raf = requestAnimationFrame(frame);
  }
  function kick() { if (!raf && tex && !dead) raf = requestAnimationFrame(frame); }

  async function boot() {
    const big = build(P.frag), low = P.fog && build(P.fog), copy = build(COPY), names = { uInL: 'in-lamp', uInR: 'in-rest', uOutL: 'out-lamp', uOutR: 'out-rest', uMask: 'mask', uGeo: 'geo' };
    const pics = Promise.all(Object.values(names).map(picture));
    const [im] = await Promise.all([pics, finish(big), low && finish(low), finish(copy)]);
    const out = { uZ: await zombieSheet(copy), uNoise: noise() };
    Object.keys(names).forEach((n, i) => { out[n] = texture(im[i], n !== 'uGeo'); });
    out.uBoard = texture(new ImageData(1, 1)); main = big; fog = low; tex = out;
    if (dive) await loadBoard();                             // выныриваем прямо у доски: нужен её чёткий снимок
    box.prepend(canvas); size();
    new IntersectionObserver(([e]) => { visible = e.isIntersecting; kick(); }).observe(box);
    new ResizeObserver(() => { size(); kick(); }).observe(box);
    document.addEventListener('visibilitychange', kick); calm.addEventListener('change', kick); kick();
  }
  canvas.addEventListener('webglcontextlost', () => { dead = true; box.classList.remove('is-live', 'is-near', 'is-arriving'); });
  boot().catch((e) => { box.classList.remove('is-arriving', 'is-near'); console.warn('ZombieNotes kiosk:', e); });
})();
