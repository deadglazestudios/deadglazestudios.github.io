# Морф (Feeding Dead) для киоска у девятиэтажек: суставы -> тело -> кадры в атлас.
#   blender -b --factory-startup -P _src/kiosk/morph.py -- ПАПКА [test|full]
# Бывший человек: ходит на кулаках, как бабуин, в ноге третий сустав, передвигается прыжками.
# Лицо почти человеческое, только рот раскрывается до ушей. На теле обрывки треников и рубашки, часы, цепочка.
# На кадр четыре серых слоя: свет сверху (небо), спереди (из киоска), сзади (контровой) и маска. Свет смешивает kiosk.js.
# portrait.py берёт отсюда тело (MORPH_LIB = True перед exec), ничего не считая.
import bpy, sys, math, os
import numpy as np
from mathutils import Vector as V, Matrix, noise
S, C, PI = math.sin, math.cos, math.pi
CW, CH, COLS = 384, 256, 10                      # ячейка атласа в пикселях
SPAN = 3.0                                       # ширина ячейки в метрах, высота SPAN * CH / CW = 2 м
FOOT = .1                                        # земля на 0.1 м выше низа ячейки; центр ячейки по x = опорная точка

# ---------- материалы ----------
def mat(name, a, b, scale, rough=.8, bump=.5, metal=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; p = t.nodes['Principled BSDF']
    at = t.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'rest'
    n = t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 8; n.inputs['Roughness'].default_value = .65; t.links.new(at.outputs['Vector'], n.inputs['Vector'])
    r = t.nodes.new('ShaderNodeValToRGB'); e = r.color_ramp.elements; e[0].position = .36; e[1].position = .66; e[0].color = (a, a, a, 1); e[1].color = (b, b, b, 1)
    t.links.new(n.outputs['Fac'], r.inputs[0]); t.links.new(r.outputs[0], p.inputs['Base Color']); p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal
    w = t.nodes.new('ShaderNodeTexNoise'); w.inputs['Scale'].default_value = scale * 2.5; w.inputs['Detail'].default_value = 5; w.inputs['Distortion'].default_value = 1.2; t.links.new(at.outputs['Vector'], w.inputs['Vector'])
    u = t.nodes.new('ShaderNodeBump'); u.inputs['Strength'].default_value = bump; u.inputs['Distance'].default_value = .015; t.links.new(w.outputs['Fac'], u.inputs['Height']); t.links.new(u.outputs[0], p.inputs['Normal']); return m
def materials():
    return dict(skin=mat('mskin', .2, .5, 11, .55, .6), rag=mat('rag', .05, .17, 7, .9), cav=mat('cav', .01, .03, 9, .6), tooth=mat('tooth', .35, .55, 30, .4, .2),
                eye=mat('eye', .45, .6, 20, .15, .1), metal=mat('metal', .5, .8, 25, .25, .2, 1.))

# ---------- тело ----------
def cap(a, b, ra, rb, n=14, flat=1.):
    d = b - a; L = max(d.length, 1e-4); q = d.to_track_quat('Z', 'Y').to_matrix(); vs, fs = [], []; rings = []
    for i in range(5): t = -PI / 2 + PI / 2 * i / 4; rings.append((S(t) * ra, C(t) * ra))
    for i in range(1, 6): rings.append((L * i / 6, ra + (rb - ra) * i / 6))
    for i in range(5): t = PI / 2 * i / 4; rings.append((L + S(t) * rb, C(t) * rb))
    for z, r in rings:
        for j in range(n): t = 2 * PI * j / n; vs.append(a + q @ V((C(t) * r, S(t) * r * flat, z)))
    for i in range(len(rings) - 1):
        for j in range(n): fs.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
    return vs, fs
def ell(c, r, M=None, n=20):
    vs, fs = [], []; M = M or Matrix.Identity(3)
    for i in range(n // 2 + 1):
        for j in range(n): p, t = PI * i / (n // 2), 2 * PI * j / n; vs.append(c + M @ V((r[0] * S(p) * C(t), r[1] * S(p) * S(t), r[2] * C(p))))
    for i in range(n // 2):
        for j in range(n): fs.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
    return vs, fs
def build(name, parts, m, vox, sm, amp, freq, org, rag=None):
    sc = bpy.context.scene; vs, fs = [], []
    for v, f in parts: k = len(vs); vs += v; fs += [tuple(i + k for i in q) for q in f]
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    r = o.modifiers.new('r', 'REMESH'); r.mode = 'VOXEL'; r.voxel_size = vox; r.use_smooth_shade = True
    s = o.modifiers.new('s', 'SMOOTH'); s.factor = .5; s.iterations = sm
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); m2 = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = m2; bpy.data.meshes.remove(me)
    at = m2.attributes.new('rest', 'FLOAT_VECTOR', 'POINT'); nr = [v.normal.copy() for v in m2.vertices]
    for v, n in zip(m2.vertices, nr):
        q = v.co - org; at.data[v.index].vector = q
        if amp: v.co += n * amp * (noise.noise(V((q.x * freq, q.y * freq, q.z * freq * .6))) + .5 * noise.noise(q * freq * 2.3))
    if rag:
        import bmesh; b = bmesh.new(); b.from_mesh(m2); bmesh.ops.delete(b, geom=[v for v in b.verts if rag(v.co - org)], context='VERTS'); b.to_mesh(m2); b.free()
        so = o.modifiers.new('so', 'SOLIDIFY'); so.thickness = .006
    m2.materials.clear(); m2.materials.append(m)
    for p in m2.polygons: p.use_smooth = True
    return o

# ---------- поза ----------
# Морф смотрит по +X, камера сбоку с -Y, вверх +Z. Углы конечностей от вертикали, плюс вперёд.
def D(a): return V((S(a), 0, -C(a)))
ARM = (.34, .4, .13)                             # плечо, удлинённое предплечье, кисть до костяшек
LEG = (.43, .45, .27, .11)                       # бедро, голень, вытянутая стопа (третий сустав), пальцы
KEYS = ('px', 'pz', 'cx', 'cz', 'arch', 'neck', 'hp', 'gape', 'look', 'fa', 'eb', 'wb', 'th', 'kb', 'hb')
LIMB = ('fa', 'eb', 'wb', 'th', 'kb', 'hb')

def pose(p, pl, pr):
    """p: тело; pl, pr: конечности дальней (+Y) и ближней (-Y) стороны. Возвращает суставы."""
    P = V((p['px'], 0, p['pz'])); Cc = V((p['cx'], 0, p['cz'])); f = (Cc - P).normalized(); up = V((-f.z, 0, f.x)); J = dict(P=P, C=Cc, f=f, up=up)
    J['L'] = (P + Cc) / 2 + up * p['arch']
    nk = V((C(p['neck']), 0, S(p['neck']))); J['N'] = Cc + f * .12 + up * .05; J['H'] = J['N'] + nk * .17
    hd = V((C(p['hp']), 0, S(p['hp']))); hd = Matrix.Rotation(p['look'], 3, 'Z') @ hd; J['hd'] = hd; J['gape'] = p['gape']
    for s, q in ((1, pl), (-1, pr)):
        n = 'L' if s > 0 else 'R'
        sh = Cc + V((0, s * .15, 0)) + up * .01; el = sh + D(q['fa']) * ARM[0]; wr = el + D(q['fa'] - q['eb']) * ARM[1]; kn = wr + D(q['fa'] - q['eb'] + q['wb']) * ARM[2]
        hp = P + V((0, s * .1, 0)) - up * .02; ke = hp + D(q['th']) * LEG[0]; hk = ke + D(q['th'] - q['kb']) * LEG[1]; bl = hk + D(q['th'] - q['kb'] + q['hb']) * LEG[2]
        to = bl + V((C(.15), 0, -S(.15))) * LEG[3]
        J.update({'sh' + n: sh, 'el' + n: el, 'wr' + n: wr, 'kn' + n: kn, 'hp' + n: hp, 'ke' + n: ke, 'hk' + n: hk, 'bl' + n: bl, 'to' + n: to})
    return J

def lerp_pose(keys, u, cyc):
    """keys: [(время, поза)], u: 0..1. Между ключами плавно."""
    if cyc: keys = keys + [(1., keys[0][1])]
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t0 <= u <= t1:
            k = (u - t0) / max(t1 - t0, 1e-6); k = k * k * (3 - 2 * k); return {n: a[n] + (b[n] - a[n]) * k for n in a}
    return dict(keys[-1][1])

def P_(px, pz, cx, cz, arch, fa, eb, wb, th, kb, hb, neck=.3, hp=-.15, gape=.2, look=0.):
    return dict(px=px, pz=pz, cx=cx, cz=cz, arch=arch, neck=neck, hp=hp, gape=gape, look=look, fa=fa, eb=eb, wb=wb, th=th, kb=kb, hb=hb)

# Задняя нога как у кошки: бедро вперёд, голень круто назад к высокой пятке, длинная стопа вниз к пальцам.
BOUND = [(0., P_(-.68, .78, .03, .9, 0., .95, .1, .2, -.25, .9, .55, .4, -.05, .55)),         # толкнулся задними, летит
         (.25, P_(-.6, .76, .03, .84, .05, .3, .35, .45, .15, 1.4, 1.05, .3, -.15, .45)),     # приземлился на руки
         (.5, P_(-.4, .74, -.02, .82, .16, -.35, .2, .6, 1.35, 2.3, 1.65, .25, -.25, .35)),   # подобрал задние под себя
         (.75, P_(-.48, .76, .02, .86, .1, .15, .45, .35, .85, 2.1, 1.6, .3, -.1, .45))]      # встал на задние, толчок
LEAP = [(0., P_(-.42, .55, 0., .62, .16, .2, .9, .7, 1.15, 2.55, 1.95, .2, -.05, .25)),
        (.12, P_(-.62, .82, .05, .98, 0., .55, .3, .3, -.15, 1.0, .65, .35, 0., .6)),
        (.32, P_(-.72, .86, .06, .96, -.04, 1.3, .12, .2, -.6, .75, .5, .45, -.05, .95)),
        (.68, P_(-.66, .86, .04, .9, 0., .95, .2, .25, .3, 1.5, 1.2, .35, -.15, .85)),
        (.88, P_(-.56, .76, .03, .74, .08, .35, .8, .5, .75, 2.0, 1.55, .2, -.2, .5)),
        (1., P_(-.4, .6, 0., .64, .15, .1, 1.0, .7, 1.15, 2.5, 1.9, .15, -.25, .3))]
def perch(u):
    p = P_(-.33, .56, 0., .7, .18, .12, .5, .6, 1.25, 2.55, 1.95, .3, -.05, .12)
    p['look'] = .7 * S(2 * PI * u) * (.6 + .4 * S(2 * PI * u * 2 + 1)); p['hp'] = -.05 + .12 * S(4 * PI * u + .5); p['gape'] = .12 + .08 * max(0, S(2 * PI * u * 3))
    p['cz'] += .012 * S(4 * PI * u); return p, p, p
def walk(u):
    p = P_(-.55, .76, 0., .84, .07, 0, 0, 0, 0, 0, 0, .25, -.2, .2); out = []
    for o in (0., .5):
        w = 2 * PI * (u + o); h = 2 * PI * (u + o + .25); lift = max(0., S(w + PI / 2))
        out.append(dict(fa=.1 + .35 * S(w), eb=.25 + .45 * lift, wb=.45 + .3 * lift, th=.6 - .35 * S(h), kb=1.95 + .35 * max(0., S(h + PI / 2)), hb=1.55 + .2 * max(0., S(h + PI / 2))))
    p['cz'] += .015 * S(4 * PI * u); return p, out[0], out[1]
def keyed(keys, cyc, off=0.):
    def f(u):
        p = lerp_pose(keys, u, cyc); a = lerp_pose(keys, (u + off) % 1 if cyc else min(1, u + off), cyc); return p, {k: a[k] for k in LIMB}, {k: p[k] for k in LIMB}
    return f
# имя, кадров, поза от фазы, повернуть к камере (градусы), по кадрам ставить на землю
ANIM = [('bound', 12, keyed(BOUND, True, .06), 0, False), ('leap', 16, keyed(LEAP, False, .03), 0, True), ('perch', 16, perch, -35, True), ('walk', 16, walk, 0, True)]

def morph(J, M_, vox=.009, fine=False):
    """тело по суставам: кожа, тряпки, тёмная пасть, зубы, глаза, металл"""
    P, Cc, f, up = J['P'], J['C'], J['f'], J['up']; Y = V((0, 1, 0)); B = Matrix((f, Y, up)).transposed()
    sk, rg, cv, th, ey, mt = [], [], [], [], [], []
    # туловище: таз, впалый живот, рёбра, лопатки, позвонки
    sk += [ell(P, (.12, .14, .11), B), cap(P + up * .02, J['L'], .085, .07), cap(J['L'], Cc - f * .1, .07, .1), ell(Cc - f * .07 - up * .02, (.18, .135, .135), B)]
    for k in range(5):
        a = Cc - f * (.02 + k * .055) + up * .1
        for s in (-1, 1): sk += [cap(a, a + Y * s * .125 - up * .13 - f * .02, .016, .012, 8)]
    for s in (-1, 1): sk += [ell(Cc - f * .03 + up * .09 + Y * s * .085, (.08, .035, .02), B)]
    for k in range(11): q = (P.lerp(J['L'], k / 5) if k < 6 else J['L'].lerp(Cc, (k - 5) / 5)); sk += [ell(q + up * (.068 + .045 * (k > 7)), (.014, .013, .014), B)]
    # шея, голова: почти человеческая, рот до ушей
    H, hd = J['H'], J['hd']; side = hd.cross(V((0, 0, 1))).normalized(); hu = side.cross(hd); Hm = Matrix((hd, side, hu)).transposed(); g = J['gape']
    sk += [cap(J['N'] - f * .02, H - hd * .03 - hu * .02, .05, .045), ell(H - hd * .02 + hu * .025, (.1, .082, .092), Hm), ell(H + hd * .045 - hu * .015, (.06, .07, .062), Hm)]
    sk += [cap(H + hd * .085 + hu * .035 - side * .05, H + hd * .085 + hu * .035 + side * .05, .016, .016, 10), cap(H + hd * .102 - hu * .005, H + hd * .118 - hu * .035, .011, .016, 10)]
    for s in (-1, 1): sk += [ell(H + hd * .06 - hu * .02 + side * s * .052, (.025, .02, .018), Hm), ell(H - hd * .005 + side * s * .084, (.018, .01, .03), Hm)]
    jd = Matrix.Rotation(-g * .95, 3, side) @ hd; hinge = H - hu * .045 - hd * .005
    sk += [ell(hinge + jd * .065 - hu * .012, (.07, .062, .022), Matrix((jd, side, side.cross(jd))).transposed())]
    cv += [ell(H + hd * .03 - hu * .055, (.075, .058, .02 + .045 * g), Hm)]
    for s in (-1, 1): cv += [cap(H + hd * .075 - hu * .05 + side * s * .038, H - hd * .015 - hu * .035 + side * s * .066, .009 + .008 * g, .004, 8)]     # надорванные щёки
    for i in range(7):
        a = (i - 3) / 3.2; p0 = H + hd * (.095 - .03 * a * a) - hu * .05 + side * a * .042
        th += [cap(p0, p0 - hu * .022, .0065, .004, 6), cap(hinge + jd * (.11 - .03 * a * a) + side * a * .04 + side.cross(jd) * .008, hinge + jd * (.11 - .03 * a * a) + side * a * .04 + side.cross(jd) * .028, .006, .004, 6)]
    for s in (-1, 1): cv += [ell(H + hd * .078 + hu * .012 + side * s * .035, (.016, .022, .015), Hm)]; ey += [ell(H + hd * .087 + hu * .012 + side * s * .035, (.009, .012, .009), Hm)]
    # руки на кулаках, ноги с третьим суставом
    for n, s in (('L', 1), ('R', -1)):
        sh, el, wr, kn = J['sh' + n], J['el' + n], J['wr' + n], J['kn' + n]
        sk += [ell(sh, (.078, .066, .072), B), cap(J['N'] - f * .04, sh + up * .02, .045, .05), cap(sh, el, .052, .038), cap(el, wr, .042, .029), cap(wr, kn, .03, .034, flat=.75)]
        hdir = (kn - wr).normalized(); hs = Y.cross(hdir).normalized() if abs(hdir.y) < .9 else f
        for i in range(4):
            q = kn + Y * (i - 1.5) * .02; sk += [cap(q, q - hdir * .035 - V((0, 0, .02)), .012, .01, 8)]
            th += [ell(q - hdir * .03 - V((0, 0, .028)), (.008, .007, .005))]
        sk += [cap(wr + Y * s * .02, wr + Y * s * .035 + hdir * .06, .013, .01, 8)]
        hp, ke, hk, bl, to = J['hp' + n], J['ke' + n], J['hk' + n], J['bl' + n], J['to' + n]
        sk += [cap(hp, ke, .072, .05), cap(ke, hk, .062, .034), cap(hk, bl, .034, .028), ell(hk, (.035, .03, .03)), ell(ke, (.05, .045, .045))]
        for i in range(4):
            q = bl + Y * (i - 1.5) * .022; tip = q + (to - bl) * (1 + .1 * (i % 2)) + Y * (i - 1.5) * .01
            sk += [cap(q, tip, .014, .011, 8)]; th += [ell(tip + (to - bl).normalized() * .012 - V((0, 0, .004)), (.012, .007, .006))]
    # одежда: треники до колен, рукав, остаток рубашки; часы, цепочка
    for n in 'LR': rg += [cap(J['hp' + n] + up * .03, J['hp' + n].lerp(J['ke' + n], .9), .088, .066)]
    rg += [ell(P + up * .01, (.13, .15, .12), B), cap(J['shR'], J['shR'].lerp(J['elR'], .75), .066, .056), ell(Cc - f * .14 - up * .01, (.13, .145, .135), B)]
    a, b = J['wrR'] - (J['wrR'] - J['elR']).normalized() * .05, J['wrR'] - (J['wrR'] - J['elR']).normalized() * .02
    mt += [cap(a, b, .035, .035, 12), cap(b - Y * .03 + (a - b) * .5, b - Y * .04 + (a - b) * .5, .016, .016, 10)]
    if fine:
        nc = J['N'] + f * .03 - up * .02; ax = (H - J['N']).normalized(); u1 = ax.cross(Y).normalized(); u2 = ax.cross(u1)
        pts = [nc + u1 * C(t) * .062 + u2 * S(t) * .066 - up * .04 * max(0, -S(t)) for t in [2 * PI * i / 24 for i in range(25)]]
        mt += [cap(p0, p1, .004, .004, 6) for p0, p1 in zip(pts, pts[1:])]
    org = P.copy(); obs = []
    obs.append(build('skin', sk, M_['skin'], vox, 3, .005, 24, org)); obs.append(build('cav', cv, M_['cav'], vox * .8, 2, 0, 1, org))
    obs.append(build('tooth', th, M_['tooth'], vox * .55, 1, 0, 1, org)); obs.append(build('eye', ey, M_['eye'], vox * .55, 1, 0, 1, org))
    def tear(q):                                                                     # дыры в тряпках
        return noise.noise(V((q.x * 7, q.y * 7, q.z * 7))) + .6 * noise.noise(q * 19) > .25 or (q - (Cc - P)).length < .3 and abs((q - (Cc - P)).dot(f)) > .1 and noise.noise(q * 4) > -.1
    obs.append(build('rag', rg, M_['rag'], vox, 3, .012, 10, org, tear)); obs.append(build('metal', mt, M_['metal'], vox * .5, 1, 0, 1, org))
    return obs

def frames(mode):
    todo = []
    for name, n, fn, yaw, per in ANIM:
        us = [i / n for i in range(n)] if name != 'leap' else [i / (n - 1) for i in range(n)]
        if mode == 'test': us = us[::max(1, n // 4)]
        Js = [pose(*fn(u)) for u in us]
        if per: lows = [min(j[k].z for k in j if k[:2] in ('kn', 'to', 'bl', 'hk', 'P', 'C') and isinstance(j[k], V)) for j in Js]
        else: lows = [min(min(j[k].z for k in j if k[:2] in ('kn', 'to', 'bl') and isinstance(j[k], V)) for j in Js)] * len(Js)
        todo += [(J, low - .012, yaw) for J, low in zip(Js, lows)]
    return todo

# ---------- съёмка ----------
def main(OUT, MODE):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; M_ = materials()
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
    for d in pr.devices: d.use = d.type == 'OPTIX'
    sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'GPU'; cy.samples = 48; cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_use_gpu = True; cy.max_bounces = 3
    sc.render.film_transparent = True; sc.render.resolution_x, sc.render.resolution_y = CW * 2, CH * 2; sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_mode = 'RGBA'
    sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; BG = sc.world.node_tree.nodes['Background']; BG.inputs[0].default_value = (1, 1, 1, 1)
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; cam.data.ortho_scale = SPAN; cam.data.sensor_fit = 'HORIZONTAL'
    cam.location = (0, -8, SPAN * CH / CW / 2 - FOOT); cam.rotation_euler = (PI / 2, 0, 0)
    def area(loc, e, size):
        d = bpy.data.lights.new('l', 'AREA'); d.energy = e; d.size = size; o = bpy.data.objects.new('l', d); o.location = loc; o.rotation_euler = (V((0, 0, .5)) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o); return o
    LT = [area((0, .5, 6), 1100, 5), area((-.6, -5, 1.6), 380, 3), area((.4, 5.5, 2.6), 900, 1.2)]       # небо, киоск, контровой
    for o in LT: o.visible_camera = False
    todo = frames(MODE); rows = math.ceil(len(todo) / COLS); sheets = [np.zeros((rows * CH, COLS * CW), np.float32) for _ in range(4)]; tmp = os.path.join(OUT, 'm.exr')
    for idx, (J, low, yaw) in enumerate(todo):
        obs = morph(J, M_); e = bpy.data.objects.new('e', None); sc.collection.objects.link(e)
        for o in obs: o.parent = e
        e.location = (-(J['P'].x + J['C'].x) / 2 + .1, 0, -low); e.rotation_euler = (0, 0, math.radians(yaw))
        if yaw: e.location.x = -(J['P'].x + J['C'].x) / 2 * C(math.radians(yaw)) + .1
        r, c_ = divmod(idx, COLS); y0 = (rows - 1 - r) * CH; x0 = c_ * CW
        for li in range(3):
            for j, o in enumerate(LT): o.hide_render = j != li
            BG.inputs[1].default_value = .12 if li == 1 else 0
            sc.render.filepath = tmp; bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(tmp); im.colorspace_settings.name = 'Non-Color'; a = np.empty(CW * CH * 16, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
            a = a.reshape(CH * 2, CW * 2, 4).reshape(CH, 2, CW, 2, 4).mean((1, 3)); sheets[li][y0:y0 + CH, x0:x0 + CW] = a[..., :3].mean(-1)
            if li == 1: sheets[3][y0:y0 + CH, x0:x0 + CW] = a[..., 3]
        for o in obs + [e]:
            me = o.data; bpy.data.objects.remove(o)
            if me: bpy.data.meshes.remove(me)
        print('FRAME', idx, len(todo), flush=True)
    np.save(os.path.join(OUT, 'morph.npy'), np.stack(sheets)); print('LAYOUT', [(a[0], a[1]) for a in ANIM], COLS, rows)
    q = np.clip(np.concatenate([sheets[0] * .5 + sheets[1] * .6 + sheets[2] * .5, sheets[3] * .6]), 0, 1) ** .45; h, w = q.shape; o = np.ones((h, w, 4), np.float32); o[..., :3] = q[..., None]
    i = bpy.data.images.new('p', w, h); i.colorspace_settings.name = 'Non-Color'; i.pixels.foreach_set(o.ravel()); i.filepath_raw = os.path.join(OUT, 'morph.png'); i.file_format = 'PNG'; i.save()

if not globals().get('MORPH_LIB'):
    A = sys.argv[sys.argv.index('--') + 1:]; main(A[0], (A + ['test'])[1])
