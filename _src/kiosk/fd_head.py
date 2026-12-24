# Feeding Dead, морф: голова и шея на утверждение (Blender 4.5, Cycles). Основа: человек MakeHuman по пропорциям Ch36 (mh.py).
#   blender -b --factory-startup -P _src/kiosk/fd_head.py -- ПАПКА [test|full]
# Сначала анатомия и форма, без мелких деталей (план: _src/kiosk/PLAN-models.md, пункты 7-10). Сетка не подразделяется:
#   бюджет голова с шеей 3000 граней, глаза 500, зубы и язык 1000. Скрипт печатает счёт по частям.
# Форма:
#   морда: лицевые кости выросли вперёд от линии ушей, поэтому морда сужается конусом к носу, как у бабуина; глаза остаются под лбом;
#   пасть в оскале: нижняя челюсть повёрнута на шарнире у уха, зубы крупнее и острее, клыки длиннее;
#   лоб: толстый купол лобной кости с надбровьем; уши крупные, оттопырены;
#   шея: длиннее за счёт позвонков, выходит из толстого основания на трапециях вперёд и вверх изгибом S, голова сидит на ней, как у зверя.
# Пишет в ПАПКУ: fd-front.png, fd-34.png, fd-side.png, fd-face.png и лист fd-sheet.png.
import bpy, sys, os, math, bmesh
import numpy as np
from mathutils import Vector as V, noise
HERE = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index('-P') + 1]))
OUT, MODE = (sys.argv[sys.argv.index('--') + 1:] + ['test'])[:2]; os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
G = {'__name__': 'mh'}; exec(open(os.path.join(HERE, 'mh.py'), encoding='utf-8').read(), G)
coords, set_coords, normals, attr, smooth, mindist = G['coords'], G['set_coords'], G['normals'], G['attr'], G['smooth'], G['mindist']

# ---------- человек: форма и злость ----------
T = {'chin-prognathism-incr': .6, 'chin-bones-incr': .5, 'chin-width-incr': .3,
     'forehead-nubian-incr': .6, 'forehead-trans-forward': .4, 'eyebrows-trans-forward': .8, 'eyebrows-angle-down': .5,
     'head-age-incr': .5, 'head-fat-decr': .5, 'nose-flaring-incr': .5, 'nose-nostrils-width-incr': .4}
for s in 'lr':
    T.update({f'{s}-ear-scale-incr': 1., f'{s}-ear-rot-backward': .5, f'{s}-ear-flap-incr': .6, f'{s}-ear-shape-pointed': .4,
              f'{s}-cheek-bones-incr': .6, f'{s}-cheek-volume-decr': .5})
U = {'eyebrows-left-down': .65, 'eyebrows-right-down': .65, 'eyebrows-left-extern-up': .3, 'eyebrows-right-extern-up': .3,
     'eye-left-opened-up': .45, 'eye-right-opened-up': .45, 'eye-left-slit': .2, 'eye-right-slit': .2,
     'nose-left-elevation': .6, 'nose-right-elevation': .6, 'mouth-upward-retraction': 1., 'mouth-depression-retraction': .7, 'mouth-eversion': .5}
body, P, J = G['human'](dict(age=.6, muscle=.8, weight=.3), T, U, ('eyes', 'teeth', 'tongue'))
RIG = G['HumanService'].add_builtin_rig(body, 'mixamo')                                         # только ради весов костей: что голова, что шея
for md in list(body.modifiers):
    if md.type == 'ARMATURE': body.modifiers.remove(md)
OBJ = [body] + list(P.values())
k, z0 = G['bake'](OBJ)
J = {n: (v - np.array((0, 0, z0))) * k for n, v in J.items()}
NB, HD = J['joint-neck'], J['joint-head']

# ---------- оставляем голову, шею и плечевой пояс; сетку не подразделяем ----------
ZCUT = NB[2] - .2
bm_ = bmesh.new(); bm_.from_mesh(body.data); bmesh.ops.delete(bm_, geom=[v for v in bm_.verts if v.co.z < ZCUT], context='VERTS'); bm_.to_mesh(body.data); bm_.free()
def decimate(o, n):
    """упрощает сетку, пока граней не станет около n"""
    for _ in range(4):
        have = len(o.data.polygons)
        if have <= n * 1.05: break
        dm = o.modifiers.new('d', 'DECIMATE'); dm.ratio = n / have; dm.use_symmetry = True; dm.symmetry_axis = 'X'
        bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='d')
gi = {g.index: g.name for g in body.vertex_groups}
def bone_w(key):
    out = np.zeros(len(body.data.vertices))
    for v in body.data.vertices:
        tot = sum(e.weight for e in v.groups if gi[e.group].startswith('mixamorig')) or 1.
        out[v.index] = sum(e.weight for e in v.groups if key(gi[e.group])) / tot
    return out
HEADW = bone_w(lambda n: n.startswith('mixamorig') and ('Head' in n or 'Eye' in n or 'Jaw' in n))  # голова по весам скелета: челюсть тоже голова
def headneck_faces():
    w = bone_w(lambda n: n.startswith('mixamorig') and ('Head' in n or 'Eye' in n or 'Jaw' in n or 'Neck' in n))
    return np.array([w[list(f.vertices)].mean() > .5 for f in body.data.polygons])

# ---------- ориентиры ----------
E = coords(P['eyes']); EL, ER = E[E[:, 0] > 0].mean(0), E[E[:, 0] < 0].mean(0); EYE = (EL + ER) / 2
LIP = J['lips']; LP = J['lips-pts']; MW = LP[:, 0].max()
EP = J['ears-pts']; YA = EP[:, 1].mean()                                                         # линия ушей: отсюда растут лицевые кости
B = coords(body); BROW = EYE[2] + .028
CHIN = B[(np.abs(B[:, 0]) < .01) & (B[:, 1] < LIP[1] + .03) & (B[:, 2] > LIP[2] - .1)][:, 2].min()
print('LANDMARKS eye', EYE.round(3), 'lip', LIP.round(3), 'chin', round(CHIN, 3), 'earY', round(YA, 3), 'neck', NB.round(3), 'head', HD.round(3))

# ---------- зубы: крупнее, острее, клыки длиннее; десна одним куском ----------
def islands(o):
    b = bmesh.new(); b.from_mesh(o.data); b.verts.ensure_lookup_table(); seen = np.zeros(len(b.verts), bool); out = []
    for v in b.verts:
        if seen[v.index]: continue
        st = [v]; comp = []; seen[v.index] = True
        while st:
            a = st.pop(); comp.append(a.index)
            for e in a.link_edges:
                c = e.other_vert(a)
                if not seen[c.index]: seen[c.index] = True; st.append(c)
        out.append(np.array(comp))
    b.free(); return out
Tt = coords(P['teeth']); ISL = islands(P['teeth']); gum = max(ISL, key=len); teeth = [c for c in ISL if len(c) < len(gum)]
BITE = np.median([Tt[c, 2].mean() for c in teeth]); low = np.zeros(len(Tt)); low[gum] = Tt[gum, 2] < BITE
for c in teeth:
    q = Tt[c]; lo = q[:, 2].mean() < BITE; low[c] = lo
    root = q[:, 2].min() if lo else q[:, 2].max(); ax = q[:, :2].mean(0); t = np.abs(q[:, 2] - root) / np.ptp(q[:, 2])
    L = 1.9 if .013 < abs(ax[0]) < .024 else 1.35
    q[:, 2] = root + (q[:, 2] - root) * L; q[:, :2] = ax + (q[:, :2] - ax) * (1.25 - .75 * t ** 1.5)[:, None]; Tt[c] = q
set_coords(P['teeth'], Tt)

# ---------- пасть: нижняя челюсть поворачивается на шарнире у уха ----------
HINGE = np.array((0., YA - .012, EP[:, 2].mean() - .022)); JAW = math.radians(13)
def jaw(p, w):
    a = JAW * w; c, s_ = np.cos(a), np.sin(a); q = p - HINGE
    return HINGE + np.stack([q[:, 0], c * q[:, 1] - s_ * q[:, 2], s_ * q[:, 1] + c * q[:, 2]], 1)
w = smooth(LIP[2] + .0012 - B[:, 2], 0, .003)
w *= 1 - smooth(np.abs(B[:, 0]) - MW, 0, .035) * smooth(B[:, 2], LIP[2] - .03, LIP[2] + .002)
w *= smooth(HINGE[1] - B[:, 1], 0, .035) * smooth(B[:, 2], CHIN - .045, CHIN - .005)
set_coords(body, jaw(B, w)); set_coords(P['teeth'], jaw(coords(P['teeth']), low)); set_coords(P['tongue'], jaw(coords(P['tongue']), np.full(len(P['tongue'].data.vertices), .7)))

# ---------- морда: лицо растёт вперёд от линии ушей, конусом ----------
KM = 1.4                                                                                         # морда вдвое дальше от ушей, чем лицо человека
def muzzle(p):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    wz = (1 - smooth(z, EYE[2] - .035, EYE[2] + .002)) * smooth(z, CHIN - .05, CHIN - .005)          # от подбородка до носа; к глазам плавно сходит на нет, горло на месте
    f = smooth((YA - y) / (YA - LIP[1]), 0, 1.15) * wz                                              # 0 у ушей, 1 у губ и всё, что впереди (нос едет вместе с губами)
    out = p.copy()
    out[:, 1] = y - KM * (YA - LIP[1]) * f
    out[:, 0] = x * (1 - .22 * f)                                                                 # к носу уже
    out[:, 2] = z + .01 * f * smooth(z, LIP[2] - .01, EYE[2] - .02)                               # спинка морды чуть поднимается
    return out
def diffuse(o, d, pin, iters):
    """сглаживает поле смещений по рёбрам: переходы плавные, без складок; закреплённые вершины не трогаем"""
    e = np.empty(len(o.data.edges) * 2, np.int64); o.data.edges.foreach_get('vertices', e); e = e.reshape(-1, 2); n = len(d)
    deg = np.maximum(np.bincount(e.ravel(), minlength=n), 1).astype(float)[:, None]; d0 = d.copy()
    for _ in range(iters):
        acc = np.stack([np.bincount(e[:, 0], d[e[:, 1], i], n) + np.bincount(e[:, 1], d[e[:, 0], i], n) for i in range(3)], 1)
        d = np.where(pin[:, None], d0, .5 * d + .5 * acc / deg)
    return d
p0 = coords(body); d = muzzle(p0) - p0
pin = (np.linalg.norm(p0 - EL, axis=1) < .03) | (np.linalg.norm(p0 - ER, axis=1) < .03) | (mindist(p0, LP) < .012)
set_coords(body, p0 + diffuse(body, d, pin, 25)); set_coords(P['tongue'], muzzle(coords(P['tongue'])))
Tt = coords(P['teeth']); Tm = muzzle(Tt); Tt[gum] = Tm[gum]                                     # десна тянется, зубы переезжают целиком
for c in teeth: Tt[c] += Tm[c].mean(0) - Tt[c].mean(0)
set_coords(P['teeth'], Tt)

# ---------- лоб: купол лобной кости, надбровье ----------
B = coords(body); N = normals(body)
xr, zr = B[:, 0], B[:, 2]; fwd = smooth(-N[:, 1], .0, .45)
plate = np.exp(-((xr / .068) ** 2 + ((zr - BROW - .035) / .07) ** 2)) * smooth(zr, BROW - .02, BROW + .012) * fwd
ridge = np.exp(-((zr - BROW - .003 - .25 * xr ** 2 / .05) / .01) ** 2) * (1 - smooth(np.abs(xr), .035, .07)) * fwd
HC = np.array((0., EYE[1] + .085, BROW - .01)); RD = B - HC; RD /= np.linalg.norm(RD, axis=1)[:, None]
B += RD * (plate * .02 + ridge * .006)[:, None]; B[:, 1] -= ridge * .004; set_coords(body, B); attr(body, 'plate', plate * .7)   # атрибут переживёт упрощение сетки

# ---------- уши: крупнее, оттопырены ----------
B = coords(body)
for s in (1, -1):
    e = EP[EP[:, 0] * s > 0]; c = e.mean(0); root = c * np.array((.82, 1, 1))
    w = (1 - smooth(mindist(B, e), .003, .012)) * smooth(B[:, 0] * s, abs(c[0]) * .75, abs(c[0]) * .9)
    B += (B - root) * (.2 * w)[:, None]; B[:, 0] += s * .003 * w
set_coords(body, B)

# ---------- шея: длиннее позвонками и изогнута S: из плеч вперёд-вверх, у головы назад ----------
NZ = NB[2] - .045; L0 = HD[2] - NZ; L1 = L0 * 1.9                                                # основание шеи у ключиц; исходная длина и новая
TH0, TH1 = math.radians(38), math.radians(-4)                                                   # наклон вперёд у основания, назад у головы
ts = np.linspace(-.8, 4, 2000)
th = TH0 * smooth(ts, -.8, .4) + (TH1 - TH0) * smooth(ts, .3, 1.1)
ds = np.where((ts >= 0) & (ts <= 1), L1, L0) * (ts[1] - ts[0])
Cy = np.concatenate([[0], np.cumsum(-np.sin(th[:-1]) * ds[:-1])]); Cz = np.concatenate([[0], np.cumsum(np.cos(th[:-1]) * ds[:-1])])
Cz += NZ - .8 * L0 - Cz[0]; Cy += NB[1]
def bend(p, h):
    t = (p[:, 2] - NZ) / L0; t1 = np.clip(t, ts[0], ts[-1])
    def frame(tt, qy, qz=0):
        a = np.interp(tt, ts, th); cy, cz = np.interp(tt, ts, Cy), np.interp(tt, ts, Cz)
        return np.stack([p[:, 0], cy + qy * np.cos(a) - qz * np.sin(a), cz + qy * np.sin(a) + qz * np.cos(a)], 1)
    qy = p[:, 1] - NB[1]
    te = np.where(t1 < 1, t1 + h * (1 - t1), t1)                                                  # челюсть и всё, что по весам голова, едут как с конца шеи
    out = frame(te, qy, p[:, 2] - (NZ + te * L0))
    return np.where((t < ts[0])[:, None], p, out)
for o in OBJ:
    p = coords(o); set_coords(o, bend(p, np.ones(len(p)) if o is not body else smooth(HEADW, .25, .85)))
def relax(o, w, iters):
    """разглаживает заломы, но не сжимает форму (Таубин: шаг внутрь, шаг наружу); w — сила по вершинам"""
    e = np.empty(len(o.data.edges) * 2, np.int64); o.data.edges.foreach_get('vertices', e); e = e.reshape(-1, 2); p = coords(o); n = len(p)
    deg = np.maximum(np.bincount(e.ravel(), minlength=n), 1).astype(float)[:, None]
    for i in range(iters * 2):
        lap = np.stack([np.bincount(e[:, 0], p[e[:, 1], k], n) + np.bincount(e[:, 1], p[e[:, 0], k], n) for k in range(3)], 1) / deg - p
        p = p + (.5 if i % 2 == 0 else -.53) * w[:, None] * lap
    set_coords(o, p)
p = coords(body); Ee = coords(P['eyes'])
keep = np.maximum.reduce([1 - smooth(mindist(p, Ee), .004, .014), 1 - smooth(mindist(p, coords(P['teeth'])), .002, .008), 1 - smooth(mindist(p, EP), .004, .02)])
relax(body, (1 - keep) * smooth(p[:, 2], ZCUT + .03, ZCUT + .08), 12)                            # заломы на шее и щеках после изгиба и морды
for o in OBJ:
    for f in o.data.polygons: f.use_smooth = True

# ---------- полигоны: зубы до бюджета, счёт по частям ----------
decimate(P['teeth'], 1000 - len(P['tongue'].data.polygons)); decimate(P['eyes'], 500)
for _ in range(3):                                                                               # голова с шеей до бюджета (упрощаем уже готовую форму), плечи пропорционально
    hn = headneck_faces().sum()
    if hn <= 3150: break
    decimate(body, int(len(body.data.polygons) * 3000 / hn))
HEADNECK = headneck_faces()
cnt = {'голова с шеей': int(HEADNECK.sum()), 'плечи и грудь (торс, для вида)': int((~HEADNECK).sum()), 'глаза': len(P['eyes'].data.polygons),
       'зубы и язык': len(P['teeth'].data.polygons) + len(P['tongue'].data.polygons)}
budget = {'голова с шеей': 3000, 'глаза': 500, 'зубы и язык': 1000}
for n, v in cnt.items(): print('POLY', n, v, ('бюджет %d' % budget[n]) if n in budget else '', flush=True)

# ---------- материалы ----------
def nodes(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; return m, t, t.nodes['Principled BSDF']
def at(t, name):
    a = t.nodes.new('ShaderNodeAttribute'); a.attribute_name = name; return a.outputs['Fac']
def mix(t, f, a, b):
    mx = t.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; t.links.new(f, mx.inputs[0])
    for i, c in ((6, a), (7, b)):
        if isinstance(c, tuple): mx.inputs[i].default_value = c + (1,)
        else: t.links.new(c, mx.inputs[i])
    return mx.outputs[2]
def skin():
    m, t, p = nodes('deadskin')
    tc = t.nodes.new('ShaderNodeTexCoord'); nz = t.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 9; nz.inputs['Detail'].default_value = 6; t.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    n3 = t.nodes.new('ShaderNodeTexNoise'); n3.inputs['Scale'].default_value = 40; n3.inputs['Detail'].default_value = 4; t.links.new(tc.outputs['Object'], n3.inputs['Vector'])
    base = mix(t, n3.outputs['Fac'], (.1, .095, .08), (.14, .13, .11))                              # без фото-текстуры: на вытянутой морде она растягивается пятнами
    c = mix(t, nz.outputs['Fac'], base, (.05, .052, .045))                                           # мёртвая серо-зелёная кожа, пятна
    c = mix(t, at(t, 'plate'), c, (.2, .18, .15))                                                    # лоб: кость под тонкой кожей
    t.links.new(c, p.inputs['Base Color']); p.inputs['Roughness'].default_value = .62
    p.inputs['Subsurface Weight'].default_value = .06; p.inputs['Subsurface Radius'].default_value = (.5, .15, .1); p.inputs['Subsurface Scale'].default_value = .01
    b = t.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value = .3; b.inputs['Distance'].default_value = .002
    n2 = t.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 140; n2.inputs['Detail'].default_value = 6; t.links.new(tc.outputs['Object'], n2.inputs['Vector'])
    t.links.new(n2.outputs['Fac'], b.inputs['Height']); t.links.new(b.outputs[0], p.inputs['Normal'])
    return m
body.data.materials.clear(); body.data.materials.append(skin())
def tinted(o, mult, rough):
    for ms in o.material_slots:
        m = ms.material
        if not m or not m.use_nodes: continue
        m = m.copy(); ms.material = m; t = m.node_tree
        for n in list(t.nodes):
            if n.type == 'BSDF_PRINCIPLED':
                src = n.inputs['Base Color']
                if src.links:
                    mx = t.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1
                    t.links.new(src.links[0].from_socket, mx.inputs[6]); mx.inputs[7].default_value = mult + (1,); t.links.new(mx.outputs[2], src)
                else: src.default_value = tuple(src.default_value[i] * mult[i] for i in range(3)) + (1,)
                n.inputs['Roughness'].default_value = rough
tinted(P['teeth'], (.85, .72, .5), .35); tinted(P['tongue'], (.4, .16, .15), .3)
# глаза звериные: маленький зрачок, жёлтая радужка, налитые кровью белки (по углу от вершины роговицы)
Ee = coords(P['eyes']); ang = np.zeros(len(Ee))
for side in (1, -1):
    k_ = Ee[:, 0] * side > 0; q = Ee[k_]; c = q.mean(0); apex = q[np.argmin(q[:, 1] - .3 * q[:, 2])]; f = (apex - c) / np.linalg.norm(apex - c)
    u = (q - c) / np.linalg.norm(q - c, axis=1)[:, None]; ang[k_] = np.arccos(np.clip(u @ f, -1, 1))
attr(P['eyes'], 'eyeang', ang / math.pi)
EYM, t, p_ = nodes('feral-eye'); ramp = t.nodes.new('ShaderNodeValToRGB'); t.links.new(at(t, 'eyeang'), ramp.inputs['Fac']); cr = ramp.color_ramp
cr.elements[0].position = 0.; cr.elements[0].color = (.005, .004, .003, 1); cr.elements[1].position = .5; cr.elements[1].color = (.4, .08, .05, 1)
for pos, col in ((.035, (.01, .008, .005)), (.045, (.62, .48, .14)), (.1, (.45, .3, .07)), (.118, (.1, .06, .02)), (.13, (.62, .5, .36)), (.3, (.55, .36, .26))):
    el = cr.elements.new(pos); el.color = col + (1,)
t.links.new(ramp.outputs['Color'], p_.inputs['Base Color']); p_.inputs['Roughness'].default_value = .25; p_.inputs['Coat Weight'].default_value = 1.; p_.inputs['Coat Roughness'].default_value = .02
P['eyes'].data.materials.clear(); P['eyes'].data.materials.append(EYM)

# ---------- съёмка ----------
sc = bpy.context.scene
pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
for dv in pr.devices: dv.use = dv.type == 'OPTIX'
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'GPU'; cy.samples = 256 if MODE == 'full' else 64; cy.use_denoising = True
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.012, .012, .013, 1)
H = coords(body); HE = coords(P['eyes']).mean(0)
C0 = np.array((0., (H[:, 1].min() + H[:, 1].max()) / 2, (H[:, 2].max() + ZCUT) / 2))
def light(kind, loc, e, col, size):
    d = bpy.data.lights.new('l', kind); d.energy = e; d.color = col; d.size = size; o = bpy.data.objects.new('l', d); o.location = loc
    o.rotation_euler = (V(C0) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o)
light('AREA', C0 + np.array((.7, -.9, .55)), 40, (1., .78, .56), .5)
light('AREA', C0 + np.array((-.8, .7, .4)), 90, (.6, .75, 1.), .4)
light('AREA', C0 + np.array((-.6, -1., -.1)), 6, (.8, .85, 1.), 1.)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam
sc.render.resolution_x, sc.render.resolution_y = 800, 1000
def shot(name, az, el, dist, lens, aim=None):
    aim = C0 if aim is None else aim; a, e = math.radians(az), math.radians(el)
    loc = aim + dist * np.array((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = loc; cam.data.lens = lens; cam.rotation_euler = (V(aim) - V(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, name + '.png'); bpy.ops.render.render(write_still=True); print('SHOT', name, flush=True)
shot('fd-front', 0, 4, 1.15, 50); shot('fd-34', 38, 8, 1.15, 50); shot('fd-side', 90, 2, 1.15, 50)
shot('fd-face', 25, 6, .6, 70, HE + np.array((0., -.05, -.03)))
ims = [bpy.data.images.load(os.path.join(OUT, n + '.png')) for n in ('fd-front', 'fd-34', 'fd-side', 'fd-face')]
w_, h_ = ims[0].size; sheet = np.zeros((h_ * 2, w_ * 2, 4), np.float32)
for i, im in enumerate(ims):
    a = np.empty(w_ * h_ * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(h_, w_, 4); r, c = 1 - i // 2, i % 2; sheet[r * h_:(r + 1) * h_, c * w_:(c + 1) * w_] = a
s = bpy.data.images.new('sheet', w_ * 2, h_ * 2); s.pixels.foreach_set(sheet.ravel()); s.filepath_raw = os.path.join(OUT, 'fd-sheet.png'); s.file_format = 'PNG'; s.save(); print('SHEET', s.filepath_raw)
