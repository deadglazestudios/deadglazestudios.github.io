# Череп-эмблема Deadglaze: 3D-модель из формул -> рендер Cycles с прозрачным фоном.
#   blender -b --factory-startup -P _src/skull.py -- ПАПКА [размер] [сэмплы] [вид: hero|icon]
# Сантиметры. x вбок, f вперёд (в Blender это -Y), z вверх. Ноль: переносица.
import bpy, sys, math, random, os
import numpy as np
import openvdb
from mathutils import Vector as V, Matrix, noise

A = sys.argv[sys.argv.index('--') + 1:]
OUT = A[0]; SIZE = int(A[1]) if len(A) > 1 else 700; SPP = int(A[2]) if len(A) > 2 else 48
VIEW = A[3] if len(A) > 3 else 'hero'
VOX = .12 if SIZE <= 520 else .07
JAW, HINGE, SLIDE = math.radians(30), V((0, -3.5, -2.6)), V((0, 1.9, -.5))
random.seed(7); rng = np.random.default_rng(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------- поля расстояний ----------
def smin(a, b, k): h = np.maximum(k - np.abs(a - b), 0) / k; return np.minimum(a, b) - h * h * k * .25
def smax(a, b, k): return -smin(-a, -b, k)
class Field:
    def __init__(s, lo, hi):
        s.lo = lo; ax = [np.arange(l, h, VOX, dtype=np.float32) for l, h in zip(lo, hi)]
        s.X, s.F, s.Z = np.meshgrid(*ax, indexing='ij'); s.x = np.abs(s.X); s.d = np.full(s.X.shape, 99, np.float32)
    def ell(s, c, r, rot=0, yaw=0, sym=True):
        x, f, z = (s.x if sym else s.X) - c[0], s.F - c[1], s.Z - c[2]
        if yaw: a = math.radians(yaw); x, f = x * math.cos(a) + f * math.sin(a), -x * math.sin(a) + f * math.cos(a)
        if rot: a = math.radians(rot); x, z = x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)
        k0 = np.sqrt((x / r[0]) ** 2 + (f / r[1]) ** 2 + (z / r[2]) ** 2); k1 = np.sqrt((x / r[0] ** 2) ** 2 + (f / r[1] ** 2) ** 2 + (z / r[2] ** 2) ** 2)
        return k0 * (k0 - 1) / np.maximum(k1, 1e-4)
    def cap(s, a, b, ra, rb=None, sym=True):
        rb = ra if rb is None else rb; b = [q + 1e-5 for q in b]; d = [q - p for p, q in zip(a, b)]; L = sum(q * q for q in d)
        x, f, z = (s.x if sym else s.X) - a[0], s.F - a[1], s.Z - a[2]
        t = np.clip((x * d[0] + f * d[1] + z * d[2]) / L, 0, 1)
        return np.sqrt((x - t * d[0]) ** 2 + (f - t * d[1]) ** 2 + (z - t * d[2]) ** 2) - (ra + (rb - ra) * t)
    def add(s, d, k=.6): s.d = smin(s.d, d, k)
    def cut(s, d, k=.3): s.d = smax(s.d, -d, k)
    def path(s, pts, r, k):
        for i in range(len(pts) - 1): s.add(s.cap(pts[i], pts[i + 1], r[i] if isinstance(r, list) else r, r[i + 1] if isinstance(r, list) else r), k)
    def lumps(s, amp, freq, n=14):
        q = 0
        for _ in range(n):
            w = rng.normal(size=3) * freq; q = q + np.sin(s.X * w[0] + s.F * w[1] + s.Z * w[2] + rng.uniform(0, 6.28)).astype(np.float32)
        s.d += amp * q / math.sqrt(n)
    def mesh(s, name):
        g = openvdb.FloatGrid(9.); g.copyFromArray(s.d.astype(np.float32)); p, q = g.convertToQuads(0.)
        p = np.asarray(p) * VOX + np.array(s.lo)
        return obj(name, [(a, -b, c) for a, b, c in p.tolist()], [tuple(reversed(f)) for f in np.asarray(q).tolist()])

def obj(name, v, f, smooth=True):
    m = bpy.data.meshes.new(name); m.from_pydata(v, [], f); m.validate(); m.update()
    m.polygons.foreach_set('use_smooth', [smooth] * len(m.polygons)); o = bpy.data.objects.new(name, m); sc.collection.objects.link(o)
    return o

# ---------- череп без челюсти ----------
def cranium():
    s = Field((-8.6, -15, -8), (8.6, 7, 12.6))
    s.d = s.ell((0, -6, 4.4), (7.2, 8.4, 7.1))                                    # мозговая коробка
    s.add(s.ell((0, -1.6, 3.7), (5.5, 5.2, 5.6)), 2.)                              # лоб
    s.add(s.ell((0, -2.2, -3), (3.1, 4, 2.6)), 1.5); s.add(s.ell((3.9, -2.0, -.6), (2.2, 1.7, 2.9)), .8); s.add(s.cap((5.3, .3, 1.8), (5.2, .1, -2.2), .75), .8)                                # основание
    s.add(s.ell((0, .7, -3.9), (3.2, 3.3, 3.2)), 1.)                               # верхняя челюсть
    s.path([(.5, 3.95, .2), (2.3, 4.3, 1.15), (4.3, 3.45, 2.3), (5.5, 1.7, 2.3)], [.7, .95, .85, .6], 2.1)      # злая бровь
    s.path([(5.5, 1.6, 2.2), (5.75, 1.1, -.2), (5.5, 1.5, -2.2)], [.6, .5, .85], .6)                          # край глазницы
    s.path([(5.5, 1.5, -2.2), (4.3, 2.7, -3.0), (2.9, 3.0, -2.9), (1.5, 3.3, -1.6)], [.95, .85, .6, .5], .7)   # скула
    s.path([(5.4, 1.4, -2.4), (6.3, -.6, -2.55), (6.75, -3., -2.4), (6.6, -5.6, -2.)], [.75, .5, .45, .6], .6)                        # скуловая дуга
    s.add(s.cap((3.9, 2.2, -3.4), (2.9, 1.3, -5.6), .8, .6), .9)
    arch = [(2.95 * math.sin(t), .1 + 3.6 * math.cos(t), -5.05) for t in np.linspace(0, 1.75, 7)]
    s.path(arch, .78, .7)                                                          # лунки зубов
    s.cut(s.ell((3.15, 3.0, -.62), (2.05, 3.7, 1.72), rot=19, yaw=-14), .35)        # глазницы
    s.add(s.cap((0, 3.3, .2), (0, 4.25, -1.25), .75, .6), 1.); s.path([(.55, 3.7, -.9), (1.35, 3.3, -2.), (1.7, 3.2, -3.4)], [.5, .45, .4], .7)                     # носовые кости
    nose = smin(s.ell((.68, 4.2, -3.3), (.82, 3.2, .95), rot=-16), s.cap((0, 1., -2.25), (0, 7., -2.45), .74), .9)
    s.cut(nose, .25)
    s.add(s.cap((0, 1.2, -2.2), (.05, 2.9, -4.1), .1), .15)                        # перегородка
    s.cut(s.ell((3.05, 4.5, -4.35), (.95, 1.25, 1.1)), .8)                         # впадина под скулой
    s.cut(s.ell((0, -.9, -6.5), (2.15, 3.8, 1.9)), .5)                             # нёбо
    s.cut(s.ell((6.9, .2, 2.4), (1.2, 3., 2.6)), 1.4)                              # висок
    for x in (.55, 1.55, 2.38, 2.8):                                                # корни зубов проступают валиками
        f = .1 + 3.6 * math.sqrt(max(0, 1 - (x / 2.95) ** 2)); s.add(s.cap((x, f + .62, -5.5), (x * .96, f + .4, -4.2), .27, .1), .4)
    s.lumps(.05, .8); s.lumps(.022, 3.)
    # трещина на лбу: та же ломаная, что была на старой эмблеме
    pts = [(.35, 11.6), (.55, 9.2), (-.55, 7.4), (.75, 5.7), (-.1, 4.3), (.25, 3.1)]; w = [.3, .24, .2, .17, .11, .03]
    d = 99
    def seg(a, b, wa, wb):
        ux, uz = b[0] - a[0], b[1] - a[1]; t = np.clip(((s.X - a[0]) * ux + (s.Z - a[1]) * uz) / (ux * ux + uz * uz), 0, 1)
        return np.hypot(s.X - a[0] - t * ux, s.Z - a[1] - t * uz) - (wa + (wb - wa) * t)
    for i in range(5): d = np.minimum(d, seg(pts[i], pts[i + 1], w[i], w[i + 1]))
    for a, b, c in (((-.55, 7.4), (-2.1, 6.7), .15), ((.75, 5.7), (2.0, 5.2), .14), ((.55, 9.2), (2.1, 8.6), .15)): d = np.minimum(d, seg(a, b, c, .04))
    d = np.maximum(d, -(s.F + 5)); s.cut(np.maximum(d, -(s.d + .9)), .1)
    return s.mesh('bone')

def jawbone():
    s = Field((-7, -6, -12), (7, 6, -1))
    al = [(2.75 * math.sin(t), .1 + 3.1 * math.cos(t), -8.1) for t in np.linspace(0, 1.6, 6)]
    lo = [(0, 3.35, -9.7), (1.5, 3.1, -9.75), (3.1, 1.6, -9.4), (4.3, -.6, -8.8), (5.0, -2.8, -8.0)]
    s.path(al, .62, .5); s.path(lo, [.75, .85, .75, .7, .7], .6)
    for a, b in zip([(0, 3.1, -8.9), (1.5, 2.7, -8.9), (2.8, 1.2, -8.7), (3.6, -.7, -8.3)], [(1.5, 2.7, -8.9), (2.8, 1.2, -8.7), (3.6, -.7, -8.3), (4.8, -2.6, -7.2)]): s.add(s.cap(a, b, .55), .7)
    s.path([(5.0, -2.8, -8.), (5.25, -3.4, -5.4), (5.3, -3.5, -2.8)], [.7, .5, .6], .6)
    s.path([(4.6, -1.3, -7.7), (5.0, -1.4, -5.2), (5.05, -1.1, -2.9)], [.6, .45, .3], .6)
    s.add(s.cap((4.8, -2.2, -7.4), (5.1, -2.4, -4.9), .5), .7)
    s.add(s.ell((.75, 3.75, -9.85), (.9, .6, .6)), .7)                              # подбородок
    s.cut(s.ell((0, 4.5, -8.95), (1.5, .75, .4)), .6); s.cut(s.ell((2.25, 3.1, -9.05), (.2, .7, .2)), .15)
    for x in (.35, 1.05, 1.8, 2.3):
        f = .1 + 3. * math.sqrt(max(0, 1 - (x / 2.55) ** 2)); s.add(s.cap((x, f + .42, -7.8), (x, f + .3, -8.8), .24, .08), .3)
    s.lumps(.045, .9); s.lumps(.02, 3.)
    return s.mesh('jaw')

# ---------- зубы ----------
def tooth(c, ang, w, h, dep, up, point):
    """c: точка у десны, ang: поворот по дуге, up: +1 нижний зуб, -1 верхний. Коронка расширяется от шейки и стирается к краю."""
    n, m, v, f = 28, 22, [], []; tw = random.uniform(-7, 7); lean = random.uniform(-.06, .06); chip = random.uniform(-1, 1), random.uniform(0, .14)
    def pw(q, e): return math.copysign(abs(q) ** e, q)
    for j in range(m + 1):
        t = j / m; ph = -math.pi / 2 + math.pi * t
        for i in range(n):
            a = 2 * math.pi * i / n; cz = pw(math.sin(ph), .55); cr = pw(math.cos(ph), .5); q = (cz + 1) / 2
            wide = .74 + .32 * math.sin(min(q * 1.25, 1) * math.pi * .62) ; tip = max(0, (q - .3) / .7)
            sx = wide * (1 - point * .93 * tip ** 1.25); sy = (1 - .3 * tip) * (1 - .55 * point * tip) if dep < .75 else 1 - .1 * tip
            x = pw(math.cos(a), .72) * cr * w / 2 * sx + lean * q * h; y = pw(math.sin(a), .8) * cr * dep / 2 * sy + .1 * h * q * q * -.6
            z = q * h - chip[1] * h * max(0, tip) * (1 + chip[0] * x / w * 2) * (1 - point)
            v.append(V((x, y, z * up)))
        if j: f += [((j - 1) * n + i, (j - 1) * n + (i + 1) % n, j * n + (i + 1) % n, j * n + i) for i in range(n)]
    P = [(p.x + c[0], p.y - c[1], p.z + c[2]) for p in (Matrix.Rotation(ang + math.radians(tw), 3, 'Z') @ q for q in v)]
    o = obj('tooth', P, f if up > 0 else [tuple(reversed(q)) for q in f]); g = o.data.attributes.new('gum', 'FLOAT', 'POINT')
    g.data.foreach_set('value', [min(1, abs(q.z) / h) for q in v]); return o

def row(ax, af, z, up, spec):
    """расставляет зубы по дуге вплотную, в обе стороны от середины"""
    out = []; ts = np.linspace(0, 2.2, 800); xs = ax * np.sin(ts); fs = .1 + af * np.cos(ts); L = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xs), np.diff(fs)))])
    for side in (1, -1):
        at = 0.
        for w, h, dep, pt in spec:
            t = float(np.interp(at + w / 2, L, ts)); at += w * .985
            nx, nf = math.sin(t) / ax, math.cos(t) / af; ang = math.atan2(nx, nf) * side
            k = random.uniform(.95, 1.05); out.append(tooth((side * ax * math.sin(t), .1 + af * math.cos(t), z + random.uniform(-.05, .05)), ang, w * 1.0, h * k, dep, up, pt))
    return out

# ---------- язык ----------
def tongue():
    ctl = [(0, -4.2, -6.8), (0, -2., -7.4), (.02, .6, -8.3), (.06, 2.9, -9.3), (.15, 4.3, -10.7), (.1, 4.9, -12.3), (.35, 5.7, -13.7), (.85, 7.1, -14.4), (1.15, 8.6, -14.0)]
    wid = [1.3, 1.4, 1.4, 1.42, 1.5, 1.55, 1.45, 1.2, .55]; th = [.7, .75, .72, .66, .62, .58, .54, .46, .25]
    def cr(a, t):
        i = min(int(t), len(a) - 2); u = t - i; p = [np.array(a[max(0, min(len(a) - 1, i + k))], float) for k in (-1, 0, 1, 2)]
        return .5 * (2 * p[1] + (p[2] - p[0]) * u + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * u * u + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * u ** 3)
    N, M, v, f = 260, 96, [], []; T = len(ctl) - 1
    for j in range(N + 1):
        t = T * j / N; c = cr(ctl, t); d = cr(ctl, min(T, t + .02)) - cr(ctl, max(0, t - .02)); d /= np.linalg.norm(d)
        w, h = float(cr(wid, t)), float(cr(th, t))
        if t > T - 1: q = t - (T - 1); w = 1.2 * math.sqrt(max(0, 1 - q ** 2.4)) + .001; h = .46 * math.sqrt(max(0, 1 - q ** 3)) + .001
        side = np.array([1., 0, 0]); side -= d * side.dot(d); side /= np.linalg.norm(side); nor = np.cross(side, d)
        if nor[1] * 1. + nor[2] * .6 < 0: nor = -nor
        for i in range(M):
            a = 2 * math.pi * i / M; x, y = math.cos(a), math.sin(a); u = math.copysign(abs(x) ** .85, x)
            up = max(0, y); yy = y * h * (1 if y > 0 else .8)
            yy -= .36 * h / .6 * math.exp(-(u / .16) ** 2) * up * min(1, t / 2) * min(1, (T - t) * 1.1)      # бороздка
            yy += .28 * abs(u) ** 2.2 * w / 2 * min(1, max(0, t - 1.5))                                           # края чуть вверх, ложкой
            p = c + side * u * w * (1 + .035 * math.sin(t * 5.1 + (0 if x > 0 else 2))) + nor * yy
            n = noise.noise(V(p.tolist()) * 1.1) * .07 + noise.noise(V(p.tolist()) * 3.2) * .03; p = p + nor * n
            v.append((p[0], -p[1], p[2]))
        if j: f += [((j - 1) * M + i, (j - 1) * M + (i + 1) % M, j * M + (i + 1) % M, j * M + i) for i in range(M)]
    o = obj('tongue', v, f); return o

# ---------- материалы ----------
def mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    def N(t, **k):
        n = nt.nodes.new(t)
        for a, q in k.items():
            if a.startswith('_'): n.inputs[a[1:].replace('_', ' ')].default_value = q
            else: setattr(n, a, q)
        return n
    def ramp(src, stops):
        r = N('ShaderNodeValToRGB'); e = r.color_ramp.elements
        while len(e) < len(stops): e.new(.5)
        for q, (p, c) in zip(e, stops): q.position = p; q.color = (*c, 1)
        nt.links.new(src, r.inputs[0]); return r.outputs[0]
    def mix(a, c, fac=1., mode='MULTIPLY'):
        x = N('ShaderNodeMix', data_type='RGBA', blend_type=mode)
        if isinstance(fac, float): x.inputs[0].default_value = fac
        else: nt.links.new(fac, x.inputs[0])
        nt.links.new(a, x.inputs[6]); nt.links.new(c, x.inputs[7]); return x.outputs[2]
    return m, nt, b, N, ramp, mix
def lin(h): return tuple(((int(h[i:i + 2], 16) / 255 + .055) / 1.055) ** 2.4 for i in (0, 2, 4))

def bone_mat():
    m, nt, b, N, ramp, mix = mat('bone'); tc = N('ShaderNodeTexCoord').outputs['Object']
    n1 = N('ShaderNodeTexNoise', _Scale=.45, _Detail=6., _Roughness=.6); n2 = N('ShaderNodeTexNoise', _Scale=2.6, _Detail=9., _Roughness=.6); nt.links.new(tc, n1.inputs[0]); nt.links.new(tc, n2.inputs[0])
    col = ramp(n1.outputs[0], [(.3, lin('c9b78f')), (.5, lin('e6dabd')), (.72, lin('f1e9d6'))])
    col = mix(col, ramp(n2.outputs[0], [(.3, lin('b39b72')), (.55, (1, 1, 1))]), .35)
    ao = N('ShaderNodeAmbientOcclusion', _Distance=1.6, samples=8); col = mix(col, ramp(ao.outputs['AO'], [(.15, lin('1a0f09')), (.45, lin('8a6840')), (.85, (1, 1, 1))]))
    nt.links.new(col, b.inputs['Base Color']); b.inputs['Roughness'].default_value = .58; b.inputs['Specular IOR Level'].default_value = .35
    v = N('ShaderNodeTexVoronoi', _Scale=5.5); nt.links.new(tc, v.inputs[0]); pit = ramp(v.outputs[0], [(.05, (0, 0, 0)), (.2, (1, 1, 1))])
    h = mix(n2.outputs[0], pit, .35); bu = N('ShaderNodeBump', _Strength=.5, _Distance=.1); nt.links.new(h, bu.inputs['Height']); nt.links.new(bu.outputs[0], b.inputs['Normal'])
    return m
def tooth_mat():
    m, nt, b, N, ramp, mix = mat('tooth'); a = N('ShaderNodeAttribute', attribute_name='gum'); tc = N('ShaderNodeTexCoord').outputs['Object']
    col = ramp(a.outputs['Fac'], [(.0, lin('3b2412')), (.2, lin('a67c40')), (.5, lin('e3d2a2')), (1., lin('f5edd8'))])
    n = N('ShaderNodeTexNoise', _Scale=2.5, _Detail=4.); nt.links.new(tc, n.inputs[0]); col = mix(col, ramp(n.outputs[0], [(.35, lin('b99a62')), (.55, (1, 1, 1))]), .5)
    ao = N('ShaderNodeAmbientOcclusion', _Distance=.7, samples=8); col = mix(col, ramp(ao.outputs['AO'], [(.1, lin('2a1408')), (.6, (1, 1, 1))]))
    nt.links.new(col, b.inputs['Base Color']); b.inputs['Roughness'].default_value = .27
    bu = N('ShaderNodeBump', _Strength=.2, _Distance=.05); nt.links.new(n.outputs[0], bu.inputs['Height']); nt.links.new(bu.outputs[0], b.inputs['Normal']); return m
def tongue_mat():
    m, nt, b, N, ramp, mix = mat('tongue'); tc = N('ShaderNodeTexCoord').outputs['Object']
    n = N('ShaderNodeTexNoise', _Scale=1.1, _Detail=5.); nt.links.new(tc, n.inputs[0]); col = ramp(n.outputs[0], [(.3, lin('7d2024')), (.55, lin('a8383a')), (.75, lin('c0605a'))])
    ao = N('ShaderNodeAmbientOcclusion', _Distance=1.3, samples=8); col = mix(col, ramp(ao.outputs['AO'], [(.1, lin('3a0508')), (.7, (1, 1, 1))]))
    nt.links.new(col, b.inputs['Base Color']); b.inputs['Roughness'].default_value = .36; b.inputs['Subsurface Weight'].default_value = .12; b.inputs['Subsurface Radius'].default_value = (.5, .12, .08)
    v = N('ShaderNodeTexVoronoi', _Scale=9., feature='SMOOTH_F1'); nt.links.new(tc, v.inputs[0]); bu = N('ShaderNodeBump', _Strength=.32, _Distance=.05, invert=True); nt.links.new(v.outputs[0], bu.inputs['Height']); nt.links.new(bu.outputs[0], b.inputs['Normal']); return m
def eye_mat():
    m, nt, b, N, ramp, mix = mat('eye'); a = N('ShaderNodeAttribute', attribute_name='ring')
    K, W, R, D = lin('0b0605'), lin('e2d3b0'), lin('b3222a'), lin('6e0f14')
    r = ramp(a.outputs['Fac'], [(0., K), (.115, K), (.135, R), (.27, R), (.3, D), (.325, W), (.42, W), (.6, lin('d9b99a')), (1., lin('7c2b22'))])
    nt.links.new(r, b.inputs['Base Color']); b.inputs['Roughness'].default_value = .12; return m

def eye(side, look):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=1.36, location=(side * 3.0, -1.75, -.72)); o = bpy.context.object
    d = (look - o.location).normalized(); g = o.data.attributes.new('ring', 'FLOAT', 'POINT')
    g.data.foreach_set('value', [math.acos(max(-1, min(1, q.co.normalized().dot(d)))) / (math.pi / 2) for q in o.data.vertices])
    for p in o.data.polygons: p.use_smooth = True
    return o

# ---------- сборка ----------
CAM = V((-4.2, -29, -12.5)) if VIEW == 'hero' else V((-1.5, -29, -10))
BONE, TOOTH = bone_mat(), tooth_mat(); up = cranium(); lo = jawbone()
UP = [(1.06, 1.95, .7, 0.), (.86, 1.7, .62, .25), (1.05, 3.0, .95, .92), (.88, 1.7, .9, .5), (.84, 1.45, .95, .3), (1.05, 1.2, 1., 0.), (1., 1., 1., 0.)]
LO = [(.7, 1.55, .55, 0.), (.74, 1.6, .58, .2), (.98, 2.9, .9, .92), (.84, 1.55, .85, .45), (.84, 1.35, .9, .25), (1.1, 1.1, 1., 0.), (1., 1., 1., 0.)]
tu, tl = row(3.02, 4.0, -5.45, -1, UP), row(2.75, 3.4, -7.75, 1, LO)
low = [lo] + tl; H = V((0, 3.5, -2.6)); Mj = Matrix.Translation(H + V((0, -SLIDE.y, SLIDE.z))) @ Matrix.Rotation(JAW, 4, 'X') @ Matrix.Translation(-H)
for o in low: o.data.transform(Mj); o.data.update()
for o in (up, lo): o.data.materials.append(BONE)
for o in tu + tl: o.data.materials.append(TOOTH)
tg = tongue(); tg.data.materials.append(tongue_mat()); E = eye_mat()
es = [eye(s, CAM) for s in (1, -1)]
for o in es: o.data.materials.append(E)

# ---------- свет и камера ----------
def light(loc, at, size, power, col):
    l = bpy.data.lights.new('l', 'AREA'); l.size = size; l.energy = power; l.color = col; o = bpy.data.objects.new('l', l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (V(at) - V(loc)).to_track_quat('-Z', 'Y').to_euler()
light((-19, -23, 34), (0, 0, -1), 6, 34000, (1, .93, .82))        # ключевой, жёсткий, сверху слева
light((26, 8, 10), (0, 0, 0), 9, 16000, (1, .8, .62))             # контровой справа
light((-20, 16, 2), (0, 0, 0), 9, 6000, (.8, .88, 1))             # контровой слева
light((14, -34, -14), (0, 0, -7), 22, 1500, (1, .86, .74))        # слабая подсветка снизу
# блик в глазах: светит только на глазные яблоки
light(CAM + V((-3, 0, 6)), (0, -2, -1), 5, 3000, (1, .95, .88)); gc = bpy.data.collections.new('eyes')
for o in es: gc.objects.link(o)
[o for o in sc.objects if o.type == 'LIGHT'][-1].name = 'eyelight'; bpy.data.objects['eyelight'].light_linking.receiver_collection = gc
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[1].default_value = .0
cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
co.location = CAM; at = V((.2, 0, -2.4)); q = (at - CAM).to_track_quat('-Z', 'Y'); co.rotation_euler = (q.to_matrix().to_4x4() @ Matrix.Rotation(math.radians(-5 if VIEW == 'hero' else 0), 4, 'Z')).to_euler()
cam.angle = math.radians(52)
r = sc.render; r.engine = 'CYCLES'; r.film_transparent = True; r.resolution_x = r.resolution_y = SIZE; r.image_settings.color_mode = 'RGBA'; r.image_settings.color_depth = '8'
sc.cycles.samples = SPP; sc.cycles.use_denoising = True; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - High Contrast'
pr = bpy.context.preferences.addons['cycles'].preferences
try:
    pr.compute_device_type = 'OPTIX'; pr.get_devices()
    for d in pr.devices: d.use = d.type == 'OPTIX'
    sc.cycles.device = 'GPU'
except Exception as e: print('GPU нет:', e)
os.makedirs(OUT, exist_ok=True); r.filepath = os.path.join(OUT, f'skull-{VIEW}.png'); bpy.ops.render.render(write_still=True)
# обрезка по силуэту в квадрат с полями 2%
im = bpy.data.images.load(r.filepath)
px = np.empty(SIZE * SIZE * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(SIZE, SIZE, 4); ys, xs = np.where(px[..., 3] > .02)
cut = min(xs.min(), ys.min(), SIZE - 1 - xs.max(), SIZE - 1 - ys.max()); print('EDGE', cut)      # 0 = силуэт упёрся в край кадра
w, h = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1; n = int(max(w, h) * 1.04); sq = np.zeros((n, n, 4), np.float32); ox, oy = (n - w) // 2, (n - h) // 2
sq[oy:oy + h, ox:ox + w] = px[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; o2 = bpy.data.images.new('sq', n, n, alpha=True); o2.pixels.foreach_set(sq.ravel())
o2.filepath_raw = os.path.join(OUT, f'skull-{VIEW}-square.png'); o2.file_format = 'PNG'; o2.save(); print('SQUARE', n)
if len(A) > 4: bpy.ops.wm.save_as_mainfile(filepath=A[4])
print('POLY', sum(len(o.data.polygons) for o in sc.objects if o.type == 'MESH'))
