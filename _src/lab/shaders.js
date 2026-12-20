// Шейдеры лаборатории ZombieNotes: вся геометрия, материалы и свет описаны формулами.
// Их просчитывает _src/render-lab.mjs, на сайт эти файлы не попадают.
export const COMMON = `#version 300 es
  precision highp float;
  precision highp int;
  uniform sampler2D uNoise;
  uniform vec2 uRes;
  out vec4 outColor;
  #define ZERO min(0, int(uRes.x))
  #define sat(x) clamp(x, 0., 1.)
  const vec3 CAM = vec3(0., 1.1, 3.1);
  const float TAN = .385, SHIFT = -.04;
  const vec3 LAMP = vec3(-.52, 2.12, -.95);
  vec3 rayDir(vec2 px){
    vec2 uv = (px * 2. - uRes) / uRes.y;
    return normalize(vec3(uv.x * TAN, uv.y * TAN + SHIFT, -1.));
  }
  float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  float smin(float a, float b, float k){ float h = max(k - abs(a - b), 0.) / k; return min(a, b) - h * h * k * .25; }
  float smax(float a, float b, float k){ return -smin(-a, -b, k); }
  mat2 rot(float a){ float c = cos(a), s = sin(a); return mat2(c, -s, s, c); }
  float ell(vec3 p, vec3 r){ float k0 = length(p / r), k1 = length(p / (r * r)); return k0 * (k0 - 1.) / max(k1, 1e-4); }
  float cap(vec3 p, vec3 a, vec3 b, float ra, float rb){
    vec3 pa = p - a, ba = b - a; float h = sat(dot(pa, ba) / dot(ba, ba));
    return length(pa - ba * h) - mix(ra, rb, h);
  }
  float bx(vec3 p, vec3 b, float r){ vec3 q = abs(p) - b + r; return length(max(q, 0.)) + min(max(q.x, max(q.y, q.z)), 0.) - r; }
  float cyl(vec3 p, float r, float h){ vec2 d = abs(vec2(length(p.xz), p.y)) - vec2(r, h); return min(max(d.x, d.y), 0.) + length(max(d, 0.)); }
  vec4 tri(vec3 p, vec3 n, float s){
    vec3 w = pow(abs(n), vec3(4.)); w /= w.x + w.y + w.z;
    p *= s;
    return texture(uNoise, p.zy) * w.x + texture(uNoise, p.xz) * w.y + texture(uNoise, p.xy) * w.z;
  }
  vec3 enc(vec3 c){ return sqrt(sat(c / 4.)); }
  vec3 dec(vec3 c){ return c * c * 4.; }
  `;

export const ROOM = COMMON + `
  uniform vec2 uJit;
  #define WX 1.36
  #define WZ -1.95
  float gMat;
  void U(inout float d, float e, float m){ if (e < d) { d = e; gMat = m; } }

  float glass(vec3 p){            // посуда и банки на столах
    float d = 1e3;
    if (p.y > .8 && p.y < 1.4) {
      float s = sign(p.x);
      for (int i = ZERO; i < 6; i++) {
        float f = float(i), h1 = hash(vec2(f, s + 3.)), h2 = hash(vec2(f + 9., s));
        vec3 c = vec3(s * (.98 + .22 * h1), .9, -1.62 + f * .25 + .08 * h2);
        vec3 q = p - c;
        float hh = .06 + .07 * h2, r = .04 + .025 * h1;
        float e;
        if (mod(f + s, 3.) < 1.) {  // колба
          e = smin(length(q - vec3(0., .062, 0.)) - .062, cyl(q - vec3(0., .15, 0.), .016, .05), .03);
          e = min(e, cyl(q - vec3(0., .2, 0.), .022, .005));
        } else {                    // банка с крышкой
          e = cyl(q - vec3(0., hh, 0.), r, hh) - .006;
        }
        d = min(d, e);
      }
    }
    return d;
  }

  float map(vec3 p){
    float d = 1e3; gMat = 0.;
    float n = textureLod(uNoise, p.zy * .22 + p.x * .13, 0.).r;
    U(d, p.y, 1.);                                            // пол
    U(d, p.z - WZ, 2.);                                       // задняя стена
    U(d, WX - abs(p.x), 2.);                                  // боковые
    U(d, 2.85 - p.y, 3.);                                     // потолок
    // окно наблюдения
    vec3 w = p - vec3(.0, 1.62, WZ);
    float fr = max(bx(w, vec3(.8, .47, .06), .012), -bx(w, vec3(.72, .39, .2), .01));
    fr = min(fr, bx(w - vec3(.26, 0., 0.), vec3(.018, .42, .04), .006));
    U(d, fr, 4.);
    U(d, bx(w, vec3(.74, .41, .012), .002), 5.);
    // столы
    vec3 b = vec3(abs(p.x), p.yz);
    U(d, bx(b - vec3(1.12, .875, -.95), vec3(.27, .02, 1.02), .006), 6.);
    float cab = bx(b - vec3(1.17, .45, -.95), vec3(.21, .37, .97), .01);
    float seam = abs(mod(p.z + .95, .48) - .24);
    cab = max(cab, -bx(vec3(b.x - .95, p.y - .45, seam - .24), vec3(.02, .34, .006), .001));
    U(d, cab, 7.);
    U(d, cap(vec3(b.x - .945, p.y - .72, seam), vec3(0., 0., -.05), vec3(0., 0., .05), .008, .008), 6.);
    // монитор
    vec3 m = p - vec3(-1.06, 1.07, -.42); m.xz = rot(-.75) * m.xz;
    float mon = bx(m, vec3(.15, .125, .12), .02);
    mon = max(mon, -bx(m - vec3(0., .01, .125), vec3(.115, .085, .02), .015));
    U(d, mon, 8.);
    // посуда
    U(d, glass(p), 9.);
    // трубы
    U(d, cap(p, vec3(-2., 2.3, -1.84), vec3(2., 2.3, -1.84), .05, .05), 10.);
    U(d, cap(p, vec3(-2., 2.43, -1.86), vec3(2., 2.43, -1.86), .028, .028), 10.);
    U(d, cap(p, vec3(1.07, 0., -1.86), vec3(1.07, 2.9, -1.86), .04, .04), 10.);
    float fl = abs(mod(p.x + .3, .9) - .45);
    U(d, cap(vec3(fl, p.yz), vec3(0., 2.3, -1.84), vec3(.025, 2.3, -1.84), .064, .064), 10.);
    // провода
    float wy = .16 * (p.x * p.x) ;
    U(d, (length(vec2(p.y - 2.22 - wy + .05 * sin(p.x * 3.), p.z + 1.35)) - .011) * .8, 11.);
    U(d, (length(vec2(p.y - 2.12 - wy * 1.6 + .06 * sin(p.x * 2. + 1.), p.z + 1.2)) - .008) * .75, 11.);
    U(d, cap(p, vec3(.74, 3., -1.1), vec3(.78 , 1.72, -1.08), .009, .007), 11.);
    // лампа
    vec3 l = p - LAMP;
    U(d, cap(l, vec3(0., .12, 0.), vec3(0., 1., 0.), .008, .008), 11.);
    float ll = length(l.xz);
    U(d, max(abs(length(l - vec3(0., -.02, 0.)) - .15) - .006, -l.y + .035), 12.);
    U(d, length(l - vec3(0., .035, 0.)) - .04, 13.);
    // грибница: угол справа и пол у стен
    float g = textureLod(uNoise, p.xy * .35 + p.zz * .2, 0.).r, g2 = textureLod(uNoise, p.zy * 1.1 + p.x * .3, 0.).b;
    float corner = length(vec2(WX - p.x, p.z - WZ) * vec2(1., .8)) - .34 * (1.25 - .38 * p.y) * (.5 + g) ;
    corner += .05 * g2;
    U(d, corner * .55, 14.);
    float left = length(vec3(p.x + WX, (p.y - 2.5) * .6, (p.z + 1.6) * .7)) - .42 * (.45 + g) + .05 * g2;
    U(d, left * .55, 14.);
    // полки гриба
    for (int i = ZERO; i < 6; i++) {
      float f = float(i), h = hash(vec2(f, 2.));
      vec3 q = p - vec3(1.12 - .1 * h, .98 + f * .2, -1.68 + .14 * h);
      q.y += .25 * length(q.xz) * length(q.xz) / .2;
      U(d, ell(q, vec3(.17 + .06 * h, .03, .15)) * .7, 15.);
    }
    return d;
  }
  // грубая фигура: только для тени на полу
  float body(vec3 p){
    p.x = abs(p.x);
    float d = cap(p, vec3(.16, .05, 0.), vec3(.1, .95, 0.), .09, .11);
    d = min(d, cap(p, vec3(0., 1., 0.), vec3(0., 1.35, 0.), .18, .2));
    d = min(d, cap(p, vec3(.2, 1.4, 0.), vec3(.33, .8, .05), .07, .05));
    return min(d, length(p - vec3(0., 1.7, .05)) - .13);
  }
  float shadow(vec3 o, vec3 l, float mx, float k){
    float r = 1., t = .03;
    for (int i = ZERO; i < 40; i++) {
      vec3 q = o + l * t; float d = min(map(q), body(q));
      r = min(r, k * d / t); t += clamp(d, .015, .2);
      if (r < .005 || t > mx) break;
    }
    r = sat(r); return r * r * (3. - 2. * r);
  }
  vec3 nrm(vec3 p, float e){
    vec3 n = vec3(0.);
    for (int i = ZERO; i < 4; i++) { vec3 s = .5773 * (2. * vec3(((i + 3) >> 1) & 1, (i >> 1) & 1, i & 1) - 1.); n += s * map(p + s * e); }
    return normalize(n);
  }
  float march(vec3 o, vec3 d, float mx){
    float t = .01;
    for (int i = ZERO; i < 150; i++) { float h = map(o + d * t); if (h < .0006 * t + .0003 || t > mx) break; t += h * .85; }
    return t;
  }
  vec3 lampC = vec3(1., .52, .2);

  vec3 shade(vec3 p, vec3 rd, float t, out float wet){
    wet = 0.;
    map(p); float m = gMat;
    vec3 n = nrm(p, .0015);
    vec4 a = tri(p, n, .45), c = tri(p + 3.1, n, 1.9), f = tri(p, n, 6.);
    vec3 alb = vec3(.2); float rough = .7, spec = .04; vec3 emi = vec3(0.); float bump = .25;
    float grime = sat(a.r * 1.5 - .35 + .5 * exp(-p.y * 2.2));
    if (m == 1.) {                                   // бетонный пол
      alb = mix(vec3(.12, .1, .078), vec3(.052, .043, .034), a.r * .8 + c.r * .4);
      alb *= .75 + .5 * f.a;
      float crack = smoothstep(.06, .0, abs(a.g - .5)) * .6; alb *= 1. - crack * .7;
      wet = smoothstep(.42, .62, a.r * .75 + c.r * .25);
      alb *= mix(1., .45, wet); rough = mix(.55, .07, wet); spec = mix(.03, .06, wet); bump = mix(.35, .02, wet);
    } else if (m == 2.) {                            // плитка
      vec2 uv = abs(n.x) > .5 ? p.zy : p.xy; vec2 g = uv / vec2(.2, .1);
      g.x += .5 * mod(floor(g.y), 2.);
      vec2 id = floor(g), q = abs(fract(g) - .5); float h = hash(id + 7.);
      float e = min((.5 - q.x) * 2., (.5 - q.y)) ;
      float tile = smoothstep(.03, .075, e);
      float lost = step(.955 - .1 * a.r, h) ;
      tile *= 1. - lost;
      vec3 tc = vec3(.33, .3, .235) * (.8 + .35 * hash(id));
      tc = mix(tc, vec3(.1, .062, .032), sat(grime * 1.05 + .35 * c.r * a.b));
      float drip = texture(uNoise, vec2(uv.x * 1.7, uv.y * .12)).r;
      tc *= 1. - .65 * smoothstep(.5, .72, drip);
      tc *= 1. - .75 * smoothstep(.035, .0, abs(c.g - .5)) * step(.72, hash(id + 3.));
      alb = mix(vec3(.04, .032, .024) * (.6 + c.r), tc, tile);
      rough = mix(.9, .2 + .5 * grime, tile); bump = mix(.5, .05, tile);
      vec2 tl = (hash(id + 1.) - .5) * vec2(.04, -.03) * tile;
      if (abs(n.x) > .5) n.zy += tl; else n.xy += tl; n = normalize(n);
    } else if (m == 3.) { alb = vec3(.08, .065, .05) * (.5 + a.r); rough = .9;
    } else if (m == 4.) { alb = mix(vec3(.1, .085, .066), vec3(.12, .055, .026), smoothstep(.45, .65, c.r)); rough = .55; spec = .12; bump = .07;
    } else if (m == 5.) {                            // грязное стекло, за ним тёплый свет
      vec2 u = (p.xy - vec2(0., 1.62)) / vec2(.74, .41);
      float gl = exp(-1.5 * length((u - vec2(-.1, -.1)) * vec2(.75, .9)));
      float dirt = sat(.25 + 1.25 * a.r * (.45 + c.r));
      float drip = texture(uNoise, vec2(p.x * 2.6, p.y * .16)).r;
      dirt *= 1. - .6 * smoothstep(.5, .7, drip);
      float growth = smoothstep(.1, .5, length(u * vec2(.62, .72)) - .95 + .8 * a.r);
      vec2 k = p.xy - vec2(.5, 1.75); float an = atan(k.y, k.x), kr = length(k);
      float ck = smoothstep(.0035 , .0, abs(fract(an * 1.43 + .3 * a.r + kr * .4) - .5) * kr) * smoothstep(.42, .05, kr);
      ck += smoothstep(.004, 0., abs(kr - .09 - .05 * c.r)) * .6;
      emi = vec3(.86, .38, .12) * gl * dirt * .8 * (1. - .95 * growth) + vec3(.5, .28, .12) * ck * .22;
      alb = vec3(.03, .022, .015); rough = .3; spec = .02; bump = .0;
    } else if (m == 6.) { alb = vec3(.2, .175, .14) * (.55 + .7 * c.r); rough = .28 + .4 * a.r; spec = .4; bump = .08;
    } else if (m == 7.) { alb = mix(vec3(.15, .135, .1), vec3(.1, .046, .022), smoothstep(.46, .72, c.r * .6 + a.r * .45 + .12 * exp(-p.y * 6.))); rough = .5; spec = .06; bump = .12;
    } else if (m == 8.) {                            // монитор с ровной линией
      alb = vec3(.13, .115, .085) * (.6 + .6 * c.r); rough = .55;
      vec3 q = p - vec3(-1.06, 1.07, -.42); q.xz = rot(-.75) * q.xz;
      if (q.z > .085 && abs(q.x) < .115 && abs(q.y - .01) < .085) {
        float x = q.x * 34.; float y = .012 * exp(-pow(x - 1., 2.) * 4.) * 3.4 - .02 * exp(-pow(x - 1.6, 2.) * 9.);
        float ln = smoothstep(.006, .0, abs(q.y - y)) + .35 * smoothstep(.03, 0., abs(q.y - y));
        float gr = .06 * (smoothstep(.06, 0., abs(fract(q.x * 45.) - .5)) + smoothstep(.06, 0., abs(fract(q.y * 45.) - .5)));
        emi = vec3(1., .56, .16) * (ln * 1.3 + gr + .035) * (.75 + .25 * sin(q.y * 1400.)); alb = vec3(.01); rough = .15;
      }
    } else if (m == 9.) {                            // стекло с мутной жидкостью
      float h1 = hash(floor(p.xz * 4.)); float lv = smoothstep(.0, .008, .985 + .04 * h1 - p.y);
      float fres = pow(1. - sat(dot(-rd, n)), 3.);
      vec3 liq = mix(vec3(.42, .17, .035), vec3(.2, .19, .05), step(.6, h1));
      alb = mix(vec3(.05, .045, .036), liq * .5, lv);
      emi = liq * lv * .12 * (.4 + c.r) + vec3(.6, .36, .17) * fres * .16;
      rough = .06; spec = .1; bump = .0;
    } else if (m == 10.) { alb = mix(vec3(.12, .09, .065), vec3(.14, .06, .026), smoothstep(.4, .7, c.r)); rough = .5; spec = .12; bump = .1;
    } else if (m == 11.) { alb = vec3(.018); rough = .5;
    } else if (m == 12.) { alb = vec3(.09, .06, .035); rough = .4; spec = .3;
    } else if (m == 13.) { emi = vec3(1., .62, .27) * 14.;
    } else {                                         // гриб
      float ring = .5 + .5 * sin(length(p.xz - vec2(1.2, -1.7)) * 95. + c.r * 6.);
      alb = mix(vec3(.07, .036, .018), vec3(.18, .125, .072), sat(c.b * .9 + a.r * .35 - .25));
      if (m == 15.) alb = mix(alb, vec3(.36, .2, .085), .35 + .35 * ring);
      alb *= .55 + .75 * f.r; rough = .75; bump = .9;
    }
    float ex = .004;
    vec4 bx1 = tri(p + vec3(ex, 0., 0.), n, 1.9 * 1.7), by1 = tri(p + vec3(0., ex, 0.), n, 1.9 * 1.7), bz1 = tri(p + vec3(0., 0., ex), n, 1.9 * 1.7), b0 = tri(p, n, 1.9 * 1.7);
    vec3 gr = vec3(bx1.r - b0.r, by1.r - b0.r, bz1.r - b0.r) / ex * .06;
    n = normalize(n - (gr - n * dot(gr, n)) * bump * 2.);

    float ao = 0., s = 1.;
    for (int i = ZERO; i < 5; i++) { float h = .015 + .07 * float(i); ao += (h - min(map(p + n * h), body(p + n * h) + .02)) * s; s *= .72; }
    ao = sat(1. - 2.1 * ao);
    vec3 col = emi;
    // лампа
    vec3 L = LAMP - vec3(0., .05, 0.) - p; float d2 = dot(L, L); L = normalize(L);
    float cone = mix(.25, 1., smoothstep(-.1, .45, L.y));
    float nl = sat(dot(n, L));
    if (m != 12. && m != 13.) {
      float sh = nl > 0. ? shadow(p + n * .004, L, sqrt(d2) - .2, 11.) : 0.;
      vec3 H = normalize(L - rd); float a2 = pow(max(rough, .05), 4.); float nh = sat(dot(n, H));
      float D = a2 / (3.14 * pow(nh * nh * (a2 - 1.) + 1., 2.));
      col += lampC * (alb + spec * min(D, 60.)) * nl * sh * cone * 1.25 / (d2 + .3);
    }
    // окно как мягкий источник
    vec3 W = vec3(clamp(p.x, -.6, .6), 1.55, WZ + .1) - p; float w2 = dot(W, W); W = normalize(W);
    col += vec3(.9, .42, .15) * alb * sat(dot(n, W) * .6 + .4) * sat(W.z * -1. + .25) * .22 / (w2 + .2) * ao;
    // слабый свет со стороны камеры
    vec3 K = vec3(-.9, 2.3, 2.3) - p; float k2 = dot(K, K); K = normalize(K);
    col += vec3(.95, .7, .42) * alb * sat(dot(n, K)) * .42 / (k2 + .4) * ao;
    col += alb * vec3(.055, .042, .03) * ao * (.5 + .5 * n.y + .3);
    return col;
  }
  void main(){
    vec3 col = vec3(0.); float fl = 0.;
    vec3 rd = rayDir(gl_FragCoord.xy + uJit);
    float t = march(CAM, rd, 9.); vec3 p = CAM + rd * t;
    float wet; col = shade(p, rd, t, wet);
    if (p.y < .004 && wet > .0) {
      vec3 n = vec3(0., 1., 0.); vec4 c = texture(uNoise, p.xz * 1.3);
      n.xz += (c.ra - .5) * .035; n = normalize(n);
      vec3 r = reflect(rd, n); float t2 = march(p + n * .004, r, 7.); float w2;
      vec3 rc = shade(p + r * t2, r, t2, w2);
      float F = .05 + .95 * pow(1. - sat(dot(-rd, n)), 5.);
      col = mix(col, rc, sat(F * 1.7) * wet); fl = wet;
    }
    outColor = vec4(enc(col), p.y < .004 ? .5 + .5 * fl : 0.);
  }`;

export const ZOMBIE = COMMON + `
  uniform vec4 uHead;      // yaw, pitch, roll, дыхание
  uniform vec4 uEye;       // взгляд yaw, pitch, веки, рот
  uniform vec2 uJit; uniform vec4 uCell; uniform int uPart, uOut; // слой: 0 всё, 1 тело, 2 голова; выход: 0 цвет, 1 глубина
  bool gNoHead = false; float gHead;
  uniform vec4 uBody;      // поворот корпуса, наклон, качание, мерцание
  mat3 gHR; vec3 gHP; float gM;
  const float HS = .128;

  mat3 ry(float a){ float c = cos(a), s = sin(a); return mat3(c, 0., -s, 0., 1., 0., s, 0., c); }
  mat3 rx(float a){ float c = cos(a), s = sin(a); return mat3(1., 0., 0., 0., c, s, 0., -s, c); }
  mat3 rz(float a){ float c = cos(a), s = sin(a); return mat3(c, s, 0., -s, c, 0., 0., 0., 1.); }
  void U(inout float d, float e, float m){ if (e < d) { d = e; gM = m; } }

  vec3 toBody(vec3 p){       // ступни стоят, корпус поворачивается и качается
    float k = smoothstep(.15, 1.4, p.y);
    p.x -= uBody.z * k; p.z -= uBody.y * k * k * .16;
    p.xz = rot(uBody.x * k) * p.xz; return p;
  }

  const vec3 EYE = vec3(.315, -.02, .6);
  float stalks(vec3 q){
    float d = length(q - vec3(0., 1.6, -.2)) - 1.75; if (d > .4) return d;
    d = 1e3;
    for (int i = ZERO; i < 13; i++) {
      float f = float(i), h = hash(vec2(f, 4.)), h2 = hash(vec2(f, 8.));
      float a = f * 2.4 + .4; float r = .16 + .42 * sqrt(f / 13.);
      vec3 A = vec3(cos(a) * r, .98 - r * .45, sin(a) * r * .9 - .22);
      vec3 D = normalize(vec3(cos(a) * (.35 + .55 * r), 1., sin(a) * .55 * r - .1));
      float L = .5 + .95 * h;
      vec3 B = A + D * L * .55 + vec3(0., 0., -.04);
      vec3 C = B + normalize(D + vec3(cos(a) * .9 * h2 - .15, .1, sin(a) * .4)) * L * .55;
      float e = cap(q, A - D * .15, B, .095, .042);
      e = smin(e, cap(q, B, C, .042, .036), .05);
      vec3 ax = normalize(C - B); vec3 t = q - C - ax * .06;      // булава на конце
      float al = dot(t, ax); float ra = length(t - ax * al);
      e = smin(e, (length(vec2(ra, al * .46)) - .07 - .045 * h2) * .8, .07);
      d = min(d, e);
    }
    return d + .03 * (textureLod(uNoise, q.xy * vec2(1.3, .5) + q.z * .4, 0.).b - .5);
  }
  float headSkin(vec3 q){
    vec3 s = vec3(abs(q.x), q.yz);
    float d = ell(q - vec3(0., .36, -.16), vec3(.76, .8, .93));
    d = smin(d, ell(q - vec3(0., -.42, .16), vec3(.56, .72, .62)), .3);
    d = smin(d, ell(q - vec3(0., -.93 - uEye.w * .12, .5), vec3(.27, .2, .23)), .28);                 // подбородок
    d = smin(d, cap(s, vec3(.6, -.45, -.02), vec3(.22, -.95 - uEye.w * .1, .5), .1, .1), .22);         // челюсть
    d = smin(d, ell(s - vec3(.47, -.21, .5), vec3(.19, .12, .2)), .17);                                // скулы
    d = smin(d, cap(s, vec3(.085, .115, .85), vec3(.5, .235, .6), .08, .085), .13);                         // брови
    d = smax(d, -ell(s - vec3(.5, -.53, .68), vec3(.155, .27, .26)), .22);                              // впалые щёки
    d = smax(d, -ell(s - vec3(.69, .12, .48), vec3(.1, .22, .22)), .2);                                // виски
    d = smax(d, -ell(s - vec3(.315, -.03, .93), vec3(.225, .16, .29)), .12);                           // глазницы
    d = smin(d, cap(q, vec3(0., .1, .82), vec3(.012, -.27, .98), .062, .088), .12);                    // нос
    d = smin(d, ell(s - vec3(.085, -.29, .89), vec3(.065, .055, .085)), .06);
    d = smax(d, -ell(s - vec3(.05, -.35, .95), vec3(.03, .035, .05)), .03);
    d = smax(d, -cap(s, vec3(.15, -.25, .93), vec3(.33, -.62, .74), .018, .03), .09);                  // носогубные складки
    d = smax(d, -cap(s, vec3(.16, -.2, .9), vec3(.46, -.22, .74), .012, .012), .07);
    float mo = .035 + .07 * uEye.w; q.y += .16 * q.x;
    d = smin(d, ell(q - vec3(0., -.64, .6), vec3(.3, .2, .22)), .14);
    float lips = length(vec2(length((q.xy - vec2(0., -.63 - mo * .35)) / vec2(1.12, .3 + uEye.w * .28)) - .225, (q.z - .79 + q.x * q.x * .9) * .9)) - .048;
    d = smin(d, lips * .6, .07);
    d = smax(d, -ell(q - vec3(.0, -.63 - mo * .35, .8), vec3(.235, mo, .3)), .03);
    d = smin(d, max(ell(s - vec3(.77, -.06, -.1), vec3(.07, .23, .15)), -ell(s - vec3(.83, -.04, -.04), vec3(.05, .14, .08))), .07);
    q.y -= .16 * q.x;
    float wr = textureLod(uNoise, vec2(q.x * .5, q.y * 1.5 + q.x * q.x * .6), 0.).g;
    d += .0055 * smoothstep(.16, 0., abs(wr - .5)) * smoothstep(-.1, .3, abs(q.y + .2) + .4 * abs(q.x) - .1);                                                      // морщины
    // прорастания над левым глазом и по черепу
    float g = textureLod(uNoise, q.xy * .42 + q.z * .31, 0.).b;
    float zone = smoothstep(.1, .85, q.y + .35 * q.x - .12);
    d -= zone * (.075 * g + .03);
    d -= .012 * (textureLod(uNoise, q.xy * .6 + vec2(0., q.z * .5), 0.).r - .5);
    return d;
  }
  float plates(vec3 q){        // пластины гриба, рвущие лоб
    float d = length(q - vec3(.45, .5, .35)) - .75; if (d > .3) return d;
    d = 1e3;
    for (int i = ZERO; i < 7; i++) {
      float f = float(i), h = hash(vec2(f, 1.)), k = f / 6.;
      vec3 c = vec3(.2 + .55 * k, .62 - .62 * k * k + .12 * h, .7 - .62 * k);
      vec3 v = q - c; v.xz = rot(-.75 * k - .2) * v.xz; v.yz = rot(-.35 + .5 * h) * v.yz;
      v.y += .6 * dot(v.xz, v.xz);
      d = min(d, ell(v, vec3(.21 + .06 * h, .035, .2 + .05 * h)) * .75);
    }
    return d;
  }
  float headAll(vec3 q){
    float d = 1e3;
    U(d, headSkin(q), 0.);
    U(d, stalks(q), 5.);
    U(d, plates(q), 6.);
    vec3 s = vec3(abs(q.x), q.yz);
    // глаз и веки
    float e = length(s - EYE) - .2; U(d, e, 7.);
    vec3 v = s - EYE; float lid = length(v) - .222;
    float op = uEye.z; float up = uEye.y * .12;
    float cut = max(v.y - (.06 * op + up + .17 * v.x - 1.1 * v.x * v.x), -(v.y + .078 * op - up * .5 - .9 * v.x * v.x));
    U(d, smax(lid, -max(cut, .02 - v.z) , .02), 0.);
    // зубы
    float mo = .035 + .07 * uEye.w;
    if (abs(q.x) < .17 && q.y > -1.) {
      vec3 t = q - vec3(0., -.6 - .16 * q.x, .735 - q.x * q.x * 1.3); float id = floor(t.x / .062);
      t.x = (fract(t.x / .062) - .5) * .062;
      float mis = step(.82, hash(vec2(id, 3.)));
      U(d, bx(t - vec3(0., .012 + .03 * mis, 0.), vec3(.027, .04, .03), .014), 8.);
      t.y += .075 + mo * 1.2;
      U(d, bx(t + vec3(0., .02 * hash(vec2(id, 5.)), .02), vec3(.026, .035, .03), .014), 8.);
    }
    return d;
  }

  float arm(vec3 p, float s, out float sleeve){
    vec3 S = vec3(.2, 1.385 - .022 * s, 0.), E = vec3(.315 + .012 * s, 1.115, -.045), W = vec3(.318 - .02 * s, .865, .085 + .03 * s);
    p.x *= s;
    float fold = .006 * sin(p.y * 62. + p.x * 40. + sin(p.y * 23.) * 2.) * smoothstep(.2, .0, abs(p.y - 1.12)) ;
    float n = textureLod(uNoise, p.yz * 1.1 + s, 0.).r;
    sleeve = smin(cap(p, S, E, .07, .054), cap(p, E, mix(E, W, .86), .054, .054), .04) + fold + .022 * (n - .5);
    sleeve += .012 * smoothstep(.16, 0., abs(textureLod(uNoise, vec2(p.y * 1.3 + p.x, p.z * 1.1 + p.x * 1.6 + s), 0.).g - .5));
    float edge = dot(p - mix(E, W, .8 + .1 * s), normalize(W - E));
    sleeve = smax(sleeve, edge - .05 * (n - .4), .006);
    // предплечье и кисть
    float d = cap(p, E, W, .042, .027);
    vec3 h = p - W; h.yz = rot(-.18) * h.yz; h.xz = rot(.35) * h.xz;
    if (length(h - vec3(0., -.1, .02)) < .2) {
      d = smin(d, bx(h - vec3(0., -.05, .004), vec3(.017, .046, .04), .016), .03);
      for (int i = ZERO; i < 4; i++) {
        float f = float(i); float z = (f - 1.5) * .0215; float l = 1. - .13 * abs(f - 1.4);
        vec3 a = vec3(0., -.09, z), b = a + vec3(-.004 - .004 * f, -.042 * l, z * .3), c = b + vec3(-.024, -.032 * l, z * .1 + .004), e = c + vec3(-.022, -.016 * l, .002);
        float g = smin(cap(h, a, b, .0098, .0092), cap(h, b, c, .0098, .008), .006);
        g = smin(g, cap(h, c, e, .008, .0055), .004);
        d = smin(d, g, .009);
      }
      vec3 a = vec3(-.002, -.025, .035), b = vec3(-.018, -.062, .062), c = vec3(-.03, -.095, .062);
      d = smin(d, smin(cap(h, a, b, .014, .0105), cap(h, b, c, .0105, .007), .006), .014);
    }
    return d;
  }

  float map(vec3 w){
    gM = 0.; float d = 1e3;
    vec3 p = toBody(w);
    vec3 s = vec3(abs(p.x), p.yz);
    float br = uHead.w;
    float n = textureLod(uNoise, p.xy * .55 + p.z * .4, 0.).r;
    // голова
    vec3 q = (gHR * (p - gHP)) / HS;
    float hb = length(q - vec3(0., .55, 0.)) - 2.3;
    if (gNoHead) d = 1e3; else if (hb < .4) { float h = headAll(q) * HS; d = h; } else d = hb * HS;
    if (p.y > 1.28) {
      float nk = cap(p, vec3(0., 1.4, -.03), gHP + vec3(0., -.06, -.03), .062, .058);
      nk = smin(nk, cap(s, vec3(.02, 1.42, .035), gHP + vec3(.052, -.07, -.03), .012, .014), .02);   // жилы шеи
      if (gM == 0.) d = smin(d, nk, .03); else U(d, nk, 0.);
    }
    gHead = d;
    // торс под одеждой (рубашка)
    if (p.y > .5) {
      float ch = ell(p - vec3(0., 1.25, -.005), vec3(.175, .25, .115 + .007 * br));
      ch = smin(ch, cap(s, vec3(0., 1.4, -.02), vec3(.18, 1.405 , -.015), .068, .06), .09);
      float to = smin(ch, ell(p - vec3(0., .97, 0.), vec3(.15, .15, .105)), .12);
      float tf = .006 * sin(p.y * 48. + p.x * 22. + n * 9.) * smoothstep(1.35, 1., p.y);
      U(d, to + tf, 2.);
      // халат
      float r = smoothstep(1., .5, p.y);
      float sk = (length(p.xz * vec2(1., 1.28) - vec2(0., -.015)) - (.183 + .095 * r + .012 * r * sin(atan(p.z, p.x) * 9. + n * 5.))) * .75;
      float co = mix(to - .022, sk, smoothstep(1.06, .92, p.y));
      float cr = textureLod(uNoise, vec2(atan(p.z, p.x) * .42 + p.y * .35, p.y * .55), 0.).g;
      co += .014 * (n - .5) + .016 * smoothstep(.2, .0, abs(cr - .5)) - .005;
      co = max(co, -(co + .013));                                             // тонкая ткань
      co = smax(co, -(p.y - .575 - .14 * textureLod(uNoise, vec2(atan(p.z, p.x) * .35, .3), 0.).r - .05 * sin(p.x * 17.)), .006);
      float ow = .05 + .05 * smoothstep(1.2, 1.42, p.y) + .075 * smoothstep(1.02, .6, p.y);
      float op = max(abs(p.x + .012 - .03 * (n - .5)) - ow, -p.z);
      co = smax(co, -op, .008);
      vec3 hole = p - vec3(.135, 1.13, .12);
      co = smax(co, -(length(hole * vec3(1., .62, .6)) - .042 - .035 * (n - .5)), .006);
      co = smax(co, p.y - 1.475 - .25 * max(.0, .09 - abs(p.x)), .01);
      U(d, co * .85, 1.);
      float sl; float a = arm(p, p.x < 0. ? -1. : 1., sl);
      U(d, a, 0.); if (gM == 1.) d = smin(d, sl, .035); else U(d, sl, 1.);
    }
    // ноги
    if (p.y < 1.1) {
      vec3 H = vec3(.085, .95, 0.), K = vec3(.125, .51, .035), A = vec3(.15, .1, -.02);
      float k = p.x < 0. ? 1. : -1.;
      K.z += .02 * k; A.z += .045 * k;
      float l = smin(cap(s, H, K, .098, .07), cap(s, K, A, .072, .063), .05);
      l += .011 * smoothstep(.2, 0., abs(textureLod(uNoise, vec2(p.x * 1.1 + p.z, p.y * 1.5 + p.x * .8), 0.).g - .5)) + .003 * sin(p.y * 58. + p.x * 25. + n * 8.) * (smoothstep(.22, .0, abs(p.y - .5)) + smoothstep(.3, .1, p.y)) + .012 * (n - .5);
      l = smax(l, .085 + .05 * n - p.y, .008);
      U(d, l, 3.);
      vec3 b = s - vec3(.152, 0., A.z); b.xz = rot(-.22) * b.xz;
      float bt = cap(b, vec3(0., .07, -.005), vec3(0., .2, -.01), .058, .056);
      bt = smin(bt, ell(b - vec3(0., .045, .085), vec3(.055, .055, .115)), .05);
      bt = smin(bt, ell(b - vec3(0., .04, -.02), vec3(.05, .05, .065)), .03);
      bt = smax(bt, -(b.y - .004), .01);
      float so = max(length(vec2(b.x * 1.9, b.z - .05)) - .155, abs(b.y - .012) - .012) * .6;
      U(d, min(bt, so), 4.);
    }
    // грибные полки: плечо и шея
    vec3 sh = p - vec3(.175, 1.475, 0.);
    float sb = length(sh) - .25;
    if (sb < .05) {
      for (int i = ZERO; i < 8; i++) {
        float f = float(i), h = hash(vec2(f, 6.)), h2 = hash(vec2(f, 11.));
        float an = f * .2 - .55; vec3 c = vec3(sin(an) * .1 - .01, cos(an) * .1 - .115 - .02 * step(5., f) * (f - 4.), .06 * h2 + .015 * mod(f, 2.));
        vec3 v = sh - c; v.xy = rot(.2 * f - .5) * v.xy; v.yz = rot(-.35 + .4 * h2) * v.yz;
        v.y += 3.5 * dot(v.xz, v.xz);
        U(d, ell(v, vec3(.048 + .025 * h, .0075, .05 + .025 * h2)) * .7, 6.);
      }
    } else d = min(d, sb + .02);
    return d;
  }
  float occl(vec3 o, vec3 l, float mx, float k, int N){
    float r = 1., t = .012;
    for (int i = ZERO; i < N; i++) { float d = map(o + l * t); r = min(r, k * d / t); t += clamp(d, .012, .09); if (r < .01 || t > mx) break; }
    r = sat(r); return r * r * (3. - 2. * r);
  }
  float ggx(vec3 n, vec3 l, vec3 v, float r){
    vec3 h = normalize(l + v); float a = r * r, a2 = a * a, nh = sat(dot(n, h)); float D = a2 / (3.14 * pow(nh * nh * (a2 - 1.) + 1., 2.));
    float k = a * .5; float nv = sat(dot(n, v)), nl = sat(dot(n, l));
    float F = .04 + .96 * pow(1. - sat(dot(h, v)), 5.);
    return D * F * .25 / ((nl * (1. - k) + k) * (nv * (1. - k) + k) + .02) * nl;
  }
  void main(){
    vec3 rd = rayDir(gl_FragCoord.xy - uCell.zw + uCell.xy + uJit); gNoHead = uPart == 1;
    gHP = vec3(.004, 1.638, .065);
    gHR = transpose(ry(uHead.x) * rx(-uHead.y) * rz(uHead.z));
    float t = 2.3, px = 2. * TAN / uRes.y, cov = 0., best = 1e3, bt = t; bool hit = false;
    // грубая отсечка по силуэту
    vec3 pl = CAM + rd * (3.1 / -rd.z);
    if (abs(pl.x) > .62) { outColor = vec4(0.); return; }
    for (int i = ZERO; i < 170; i++) {
      float h = map(CAM + rd * t);
      float q = h / (px * t); if (q < best) { best = q; bt = t; }
      if (q < .35) { hit = true; break; }
      t += h * .6; if (t > 3.9) break;
    }
    if (!hit) { if (best > 1.2) { outColor = vec4(0.); return; } t = bt; cov = sat(1.2 - best); } else cov = 1.;
    vec3 p = CAM + rd * t; float dm = map(p); float m = gM; bool hp = gHead <= dm + 1e-6;
    if (uPart == 1 && hp && p.y > 1.52) { outColor = vec4(0.); return; }
    if (uPart == 2 && !hp) { outColor = vec4(0.); return; }
    if (uOut == 1) { outColor = vec4(sat((p.z + .4) / .9), m == 7. ? 1. : 0., 0., 1.); return; }
    vec3 n = vec3(0.);
    for (int i = ZERO; i < 4; i++) { vec3 s = .5773 * (2. * vec3(((i + 3) >> 1) & 1, (i >> 1) & 1, i & 1) - 1.); n += s * map(p + s * .0011); }
    n = normalize(n);
    vec3 b = toBody(p), q = (gHR * (b - gHP)) / HS;
    bool isHead = b.y > 1.5 && length(q) < 2.8;
    vec3 tp = isHead ? q * HS : b, tn = isHead ? gHR * n : n;
    vec4 a = tri(tp, tn, 2.2), c = tri(tp + 1.7, tn, 7.), f = tri(tp, tn, 24.);

    vec3 alb, sss = vec3(0.), emi = vec3(0.); float rough = .6, bump = .5, bs = 9., sp = 1.;
    if (m == 0.) {                                          // кожа
      alb = mix(vec3(.35, .315, .235), vec3(.2, .185, .14), a.r);
      alb = mix(alb, vec3(.19, .105, .075), smoothstep(.48, .74, c.r) * .6);                         // пятна
      float vein = smoothstep(.06, .0, abs(a.g - .5)) * (.35 + .65 * c.r); alb = mix(alb, vec3(.09, .07, .062), vein * .75);
      alb *= .78 + .4 * f.r; sss = vec3(.15, .06, .03); rough = .4 + .25 * c.r; bump = .6;
      if (isHead) {
        vec3 s = vec3(abs(q.x), q.yz);
        float so = exp(-dot((s - vec3(.315, -.05, .8)) * vec3(1., 1.35, .6), (s - vec3(.315, -.05, .8)) * vec3(1., 1.35, .6)) * 11.);
        alb = mix(alb, vec3(.05, .026, .02), so * .9);                                                // тёмные глазницы
        float mth = exp(-dot((q - vec3(0., -.66, .82)) * vec3(.75, 1.5, .8), (q - vec3(0., -.66, .82)) * vec3(.75, 1.5, .8)) * 10.);
        alb = mix(alb, vec3(.06, .024, .017), mth * .85); rough = mix(rough, .28, mth * .7);
        float dr = texture(uNoise, vec2(q.x * .8, q.y * .09)).r; alb *= 1. - .55 * smoothstep(.5, .68, dr) * smoothstep(-.4, -.8, q.y) * step(.4, q.z);
        float zone = smoothstep(.08, .62, q.y + .35 * q.x - .1 + .5 * (a.r - .5));
        alb = mix(alb, mix(vec3(.06, .038, .024), vec3(.23, .165, .095), c.b), zone * .9); rough = mix(rough, .75, zone); bump += zone * .8;
        float my = smoothstep(.05, .0, abs(c.g - .5)) * smoothstep(-.5, .3, q.y + .5 * q.x); alb = mix(alb, vec3(.5, .4, .25), my * .35);
        if (q.y > -.85 && q.y < -.4 && abs(q.x) < .22 && q.z < .6) alb = vec3(.03, .01, .008);
      } else if (b.y < 1.) { alb = mix(alb, vec3(.075, .045, .032), smoothstep(.86, .72, b.y) * .75); }
    } else if (m == 1.) {                                   // халат
      alb = mix(vec3(.31, .285, .225), vec3(.17, .145, .105), a.r);
      alb = mix(alb, vec3(.085, .055, .034), smoothstep(.4, .8, a.r * .6 + c.r * .28 + .22 * smoothstep(.95, .55, b.y)));
      alb = mix(alb, vec3(.06, .026, .017), smoothstep(.54, .74, texture(uNoise, b.xy * 1.15 + .37).r * .8 + c.r * .25) * .85);
      alb *= .8 + .35 * f.a;
      alb *= 1. - .6 * smoothstep(.0025, .0, abs(abs(b.x - .105) - .048)) * step(1.2, b.y) * step(b.y, 1.29) * step(0., b.z);
      alb *= 1. - .6 * smoothstep(.0025, .0, abs(b.y - 1.285)) * step(abs(b.x - .105), .048) * step(0., b.z);
      rough = .9; sp = .35; bump = .9; bs = 5.; sss = vec3(.08, .05, .028);
    } else if (m == 2.) {
      alb = mix(vec3(.16, .135, .1), vec3(.075, .05, .032), sat(a.r * 1.4 - .2)); alb = mix(alb, vec3(.07, .022, .014), smoothstep(.5, .6, c.r * .4 + a.r * .65));
      rough = .8; sp = .5; bump = .7;
    } else if (m == 3.) {
      alb = mix(vec3(.088, .075, .056), vec3(.04, .031, .023), a.r); alb = mix(alb, vec3(.13, .085, .05), smoothstep(.45, .7, c.r) * smoothstep(.7, .1, b.y)); alb *= .8 + .4 * f.r;
      rough = .85; sp = .5; bump = .6;
    } else if (m == 4.) { alb = mix(vec3(.05, .034, .022), vec3(.12, .08, .048), smoothstep(.42, .68, c.r)); rough = .42 + .4 * a.r; bump = .5;
    } else if (m == 5.) {                                   // стебли
      float hh = smoothstep(1.3, 2.3, q.y);
      alb = mix(vec3(.05, .032, .02), vec3(.17, .115, .065), hh * .7 + .3 * c.r); alb *= .45 + .9 * c.b; sss = vec3(.3, .14, .05) * (.15 + .6 * hh); rough = .55; bump = .8;
    } else if (m == 6.) {                                   // пластины
      vec3 o = isHead ? (q - vec3(.35, .3, .3)) * .5 : (b - vec3(.17, 1.45, 0.)) * 5.;
      float ring = .5 + .5 * sin(length(o) * 46. + a.r * 8.);
      alb = mix(vec3(.12, .058, .026), vec3(.3, .205, .11), ring * .55 + .35 * c.r); alb *= .55 + .7 * f.r; sss = vec3(.4, .17, .06); rough = .6; bump = .6;
    } else if (m == 7.) {                                   // глаз
      float sx = sign(q.x); vec3 v = normalize(vec3(abs(q.x), q.yz) - EYE); v.x *= sx;
      vec3 gd = normalize(vec3(sin(uEye.x) * cos(uEye.y), sin(uEye.y), cos(uEye.x) * cos(uEye.y)));
      float ca = acos(clamp(dot(v, gd), -1., 1.));
      vec3 tv = normalize(v - gd * dot(v, gd) + 1e-4); float an = atan(tv.y, tv.x);
      float fib = texture(uNoise, vec2(an * .95, ca * .25)).a;
      vec3 sc = mix(vec3(.36, .31, .23), vec3(.27, .09, .05), smoothstep(.07, .0, abs(texture(uNoise, v.xy * .75).g - .5)) * .6 + .35 * smoothstep(.65, 1.25, ca));
      vec3 ir = mix(vec3(.75, .56, .27), vec3(.3, .17, .06), smoothstep(.12, .4, ca)) * (.45 + 1.1 * fib);
      alb = mix(ir, sc, smoothstep(.39, .46, ca)); alb *= 1. - .75 * smoothstep(.07, 0., abs(ca - .42));
      alb *= smoothstep(.12, .165, ca); emi = ir * smoothstep(.46, .36, ca) * smoothstep(.1, .15, ca) * .22;
      rough = .12; bump = 0.; sss = vec3(.15, .06, .03);
    } else { alb = vec3(.36, .27, .14) * (.5 + .7 * c.r); rough = .3; bump = .1; }

    float e = .0013; float h0 = tri(tp, tn, bs).r + .35 * tri(tp, tn, bs * 3.1).a;
    vec3 g = vec3(0.);
    for (int i = ZERO; i < 3; i++) { vec3 o = vec3(i == 0, i == 1, i == 2) * e; g[i] = tri(tp + o, tn, bs).r + .35 * tri(tp + o, tn, bs * 3.1).a - h0; }
    g *= .0052 / e; if (isHead) g = transpose(gHR) * g;
    n = normalize(n - (g - n * dot(g, n)) * bump);

    gNoHead = false; if (m == 7. && uPart > 0) { alb = vec3(.3); emi = vec3(0.); }   // глаз дорисует lab.js
    vec3 v = -rd, col = emi;
    float ao = 0., s = 1.;
    for (int i = ZERO; i < 5; i++) { float h = .006 + .022 * float(i); ao += (h - map(p + n * h)) * s; s *= .8; }
    ao = sat(1. - 5.5 * ao);
    float fl = uBody.w;
    // основной свет: спереди сверху слева
    vec3 kp = vec3(-.95, 2.45, 1.9) - p; float kd = dot(kp, kp); vec3 K = normalize(kp);
    float nk = dot(n, K), ks = nk > -.25 ? occl(p + n * .004, K, .7, 9., 22) : 0.;
    vec3 kc = vec3(1., .8, .55) * 2.35 / (kd + .3);
    col += kc * ks * (alb * sat(nk) + sp * ggx(n, K, v, rough));
    col += kc * sss * alb * sat(.35 + nk * .65) * sat(.4 - nk * .4 + .25) * (.3 + .7 * ks) * .9;
    // лампа сзади: контур
    vec3 lp = LAMP - p; float ld = dot(lp, lp); vec3 L = normalize(lp);
    float nl = dot(n, L), ls = nl > -.35 ? occl(p + n * .006, L, .6, 12., 14) : 0.;
    vec3 lc = vec3(1., .52, .2) * 4.6 * fl / (ld + .2);
    col += lc * ls * (alb * sat(nl) + sp * ggx(n, L, v, max(rough, .3)) * 1.4);
    col += lc * sss * alb * pow(sat(dot(rd, L)), 3.) * .5;
    // свет окна сзади справа
    vec3 R = normalize(vec3(.75, .18, -.75)); float nr = sat(dot(n, R));
    col += vec3(1., .42, .13) * (alb * nr * .3 + pow(1. - sat(dot(n, v)), 3.5) * sat(n.x * .6 + .35 - n.z * .4) * .12) * ao;
    // рассеянный
    col += alb * mix(vec3(.035, .024, .016), vec3(.08, .063, .046), n.y * .5 + .5) * ao;
    col *= mix(.45, 1., ao);
    col *= mix(.5, 1., smoothstep(-.1, .95, p.y));       // низ уходит в темноту
    outColor = vec4(enc(col), cov);
  }`;

