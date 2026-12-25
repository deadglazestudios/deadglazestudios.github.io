# Radiation Walker, новая модель: пассажир самолёта без опознавательных знаков (Blender 4.5, Cycles). Основа: человек MakeHuman (mh.py).
#   blender -b --factory-startup -P _src/kiosk/rad_body.py -- ПАПКА [test|full]     потом то же с режимом sheet: собрать лист 2x2
# Замысел (дань уважения Nightmare City, 1980, без копирования кадров, лиц и персонажей фильма):
#   обычный человек в костюме, а не солдат и не мертвец из могилы; на лице и кистях чёрная корка, и она резко кончается там, где была одежда
#   (пыль осела только на открытую кожу), это видно на оторванном рукаве; в руке аварийный топор из салона: эти зомби не разучились держать оружие.
# Анатомия: настоящий скелет Mixamo, поза по костям. Костюм и ботинки (CC0) заменяют тело под собой, поэтому грани считаются в бюджет тех же частей.
import bpy, sys, os, math, bmesh
import numpy as np
from mathutils import Vector as V, noise as mn
HERE = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index('-P') + 1]))
OUT, MODE, ONLY = (sys.argv[sys.argv.index('--') + 1:] + ['test', ''][len(sys.argv) - sys.argv.index('--') - 2:])[:3]; os.makedirs(OUT, exist_ok=True)
SHOTS = ('front', '34', 'side', 'face')
if MODE == 'sheet':
    ims = [bpy.data.images.load(os.path.join(OUT, f'rw-{n}.png')) for n in SHOTS]; w, h = ims[0].size; S = np.zeros((h * 2, w * 2, 4), np.float32)
    for i, im in enumerate(ims):
        a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); r, c = 1 - i // 2, i % 2; S[r * h:(r + 1) * h, c * w:(c + 1) * w] = a.reshape(h, w, 4)
    s = bpy.data.images.new('s', w * 2, h * 2); s.pixels.foreach_set(S.ravel()); s.filepath_raw = os.path.join(OUT, 'rw-sheet.png'); s.file_format = 'PNG'; s.save(); print('SHEET'); sys.exit(0)

bpy.ops.wm.read_factory_settings(use_empty=True)
G = {'__name__': 'mh'}; exec(open(os.path.join(HERE, 'mh.py'), encoding='utf-8').read(), G)
coords, set_coords, normals, attr, smooth, mindist, ASSETS = (G[k] for k in ('coords', 'set_coords', 'normals', 'attr', 'smooth', 'mindist', 'ASSETS'))
G['PARTS'].update(suit=('Clothes', 'clothes/male_elegantsuit01/male_elegantsuit01.mhclo'), shoes=('Clothes', 'clothes/shoes04/shoes04.mhclo'))

# ---------- человек: исхудавший мужчина лет пятидесяти, злое лицо, оскал ----------
T = {'head-age-incr': .5, 'head-fat-decr': .8, 'eyebrows-trans-forward': .5, 'eyebrows-angle-down': .4, 'chin-bones-incr': .4, 'nose-flaring-incr': .3}
for s in 'lr': T.update({f'{s}-cheek-bones-incr': .6, f'{s}-cheek-volume-decr': .8})
U = {'eyebrows-left-down': .8, 'eyebrows-right-down': .8, 'eyebrows-left-extern-up': .3, 'eyebrows-right-extern-up': .3, 'eye-left-opened-up': .35, 'eye-right-opened-up': .35,
     'nose-left-elevation': .5, 'nose-right-elevation': .5, 'mouth-upward-retraction': .75, 'mouth-depression-retraction': .7}
body, P, J = G['human'](dict(age=.68, muscle=.45, weight=.22, height=.6), T, U, ('eyes', 'teeth', 'tongue', 'suit', 'shoes'))
RIG = G['HumanService'].add_builtin_rig(body, 'mixamo')
for md in list(body.modifiers):
    print('MOD', md.name, md.type, getattr(md, 'vertex_group', ''))
    if md.type == 'ARMATURE' or (md.type == 'MASK' and 'elete' in md.name + md.vertex_group): body.modifiers.remove(md)
OBJ = [body] + list(P.values()); k, z0 = G['bake'](OBJ)
J = {n: (np.asarray(p) - np.array((0, 0, z0))) * k for n, p in J.items()}
short = lambda n: n.split(':')[1]
depth = lambda b: 0 if b.parent is None else 1 + depth(b.parent)
bones = sorted(RIG.data.bones, key=depth); NAMES = [short(b.name) for b in bones]; PAR = {short(b.name): short(b.parent.name) if b.parent else None for b in bones}
H = {short(b.name): (np.array(RIG.matrix_world @ b.head_local) - (0, 0, z0)) * k for b in bones}
TL = {short(b.name): (np.array(RIG.matrix_world @ b.tail_local) - (0, 0, z0)) * k for b in bones}
bpy.data.objects.remove(RIG); col = {n: i for i, n in enumerate(NAMES)}
def weights():
    gi = {g.index: short(g.name) for g in body.vertex_groups if g.name.startswith('mixamorig:')}; W = np.zeros((len(body.data.vertices), len(NAMES)))
    for v in body.data.vertices:
        for e in v.groups:
            n = gi.get(e.group)
            if n in col: W[v.index, col[n]] += e.weight
    s = W.sum(1); W[s == 0, col['Hips']] = 1; s[s == 0] = 1; return W / s[:, None]
def near_weights(o, B0, W0):
    """веса одежды: среднее ближайших вершин тела"""
    from mathutils.kdtree import KDTree
    kd = KDTree(len(B0)); [kd.insert(q, i) for i, q in enumerate(B0)]; kd.balance(); out = np.zeros((len(o.data.vertices), len(NAMES)))
    for i, q in enumerate(coords(o)):
        hits = kd.find_n(q, 6); w = np.array([1 / (h[2] + .004) for h in hits]); out[i] = (W0[[h[1] for h in hits]] * w[:, None]).sum(0) / w.sum()
    return out
def edit(o, drop):
    """удалить грани, у которых все вершины помечены; потом висячие вершины"""
    b = bmesh.new(); b.from_mesh(o.data); b.verts.ensure_lookup_table()
    bmesh.ops.delete(b, geom=[f for f in b.faces if all(drop[v.index] for v in f.verts)], context='FACES')
    bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS'); b.to_mesh(o.data); b.free(); o.data.update()
def fbm(p, f, seed, n=3):
    return np.array([sum(mn.noise(V(q * f * 2 ** i) + V((seed * 7.3, seed * 3.1, i * 5.7))) / 2 ** i for i in range(n)) for q in p])
W = weights(); B = coords(body)

# ---------- челюсть приоткрыта, корка на лице и кистях бугрится ----------
EP, LP, LIP = J['ears-pts'], J['lips-pts'], J['lips']; YA = EP[:, 1].mean(); MWD = LP[:, 0].max(); CHIN = B[(np.abs(B[:, 0]) < .01) & (B[:, 1] < LIP[1] + .03) & (B[:, 2] > LIP[2] - .1)][:, 2].min()
HINGE = np.array((0., YA - .012, EP[:, 2].mean() - .022)); JAW = math.radians(9)
def jaw(p, w):
    a = JAW * w; c, s_ = np.cos(a), np.sin(a); q = p - HINGE
    return HINGE + np.stack([q[:, 0], c * q[:, 1] - s_ * q[:, 2], s_ * q[:, 1] + c * q[:, 2]], 1)
w = smooth(LIP[2] + .0012 - B[:, 2], 0, .003); w *= 1 - smooth(np.abs(B[:, 0]) - MWD, 0, .035) * smooth(B[:, 2], LIP[2] - .03, LIP[2] + .002)
w *= smooth(HINGE[1] - B[:, 1], 0, .035) * smooth(B[:, 2], CHIN - .045, CHIN - .005); w *= smooth(W[:, col['Head']], .1, .5)
Tt = coords(P['teeth']); BITE = np.median(Tt[:, 2]); low = np.zeros(len(Tt))
def islands(o):
    b = bmesh.new(); b.from_mesh(o.data); b.verts.ensure_lookup_table(); seen = set(); out = []
    for v in b.verts:
        if v.index in seen: continue
        st, comp = [v], []; seen.add(v.index)
        while st:
            a = st.pop(); comp.append(a.index)
            for e in a.link_edges:
                c = e.other_vert(a)
                if c.index not in seen: seen.add(c.index); st.append(c)
        out.append(np.array(comp))
    b.free(); return out
ISL = islands(P['teeth']); gum = max(ISL, key=len); BITE = np.median([Tt[c, 2].mean() for c in ISL if c is not gum])
for c in ISL: low[c] = (Tt[c, 2] < BITE) if c is gum else Tt[c, 2].mean() < BITE
B = jaw(B, w); set_coords(P['teeth'], jaw(Tt, low)); set_coords(P['tongue'], jaw(coords(P['tongue']), np.full(len(P['tongue'].data.vertices), .8)))
set_coords(body, B); E = coords(P['eyes']); EYES = [E[E[:, 0] * s > 0].mean(0) for s in (1, -1)]
hs = W[:, [i for n, i in col.items() if n in ('Head',)]].sum(1); hd = W[:, [i for n, i in col.items() if 'Hand' in n]].sum(1)
guard = smooth(np.minimum(mindist(B, np.array(EYES)[:1]), mindist(B, np.array(EYES)[1:])), .016, .03) * smooth(mindist(B, LP), .004, .014)   # веки и губы не трогаем
lump = np.clip(fbm(B, 30, 1, 1) + .15, 0, None)                                                       # крупная форма; мелкое рисует рельеф материала
set_coords(body, B + normals(body) * (lump * (.0095 * smooth(hs, .5, .95) * guard * (1 - .55 * smooth(B[:, 2], EYES[0][2] + .03, EYES[0][2] + .07)) + .0025 * smooth(hd, .5, 1)))[:, None])

# граница корки: параметр растёт к лицу и к кисти, ноль ровно там, где кончалась одежда
B = coords(body); lim = np.full(len(B), -.2); ZC = CHIN - .05; lim = np.where(W[:, col['Head']] + W[:, col['Neck']] > .3, B[:, 2] - ZC, lim)
for sd in ('Left', 'Right'):
    h, t = H[sd + 'ForeArm'], TL[sd + 'ForeArm']; L = np.linalg.norm(t - h); u = (B - h) @ (t - h) / L; m = (W[:, col[sd + 'ForeArm']] + hd > .5) & (B[:, 0] * h[0] > 0); lim = np.where(m, u - L + .03, lim)
attr(body, 'lim', lim); attr(body, 'gore', (1 - smooth(mindist(B, LP), .006, .045)) * smooth(LIP[2] + .012 - B[:, 2], -.005, .02))

# ---------- костюм вместо тела; правый рукав оторван у локтя ----------
SUIT, SHOES = P['suit'], P['shoes']; edit(SHOES, coords(SHOES)[:, 2] > .125); WS, WF = near_weights(SUIT, B, W), near_weights(SHOES, B, W)
S = coords(SUIT); h, t = H['RightForeArm'], TL['RightForeArm']; L = np.linalg.norm(t - h)
def cut(o, Wo):                                                                                      # рваный край рукава чуть ниже локтя
    p = coords(o); u = (p - h) @ (t - h) / L ** 2; near = (Wo[:, col['RightForeArm']] + Wo[:, [i for n, i in col.items() if n.startswith('RightHand')]].sum(1)) > .5
    return u, near
u, near = cut(SUIT, WS); tear = near & (u > .2 + .16 * fbm(S, 26, 3)); attr(SUIT, 'fray', np.where(near, smooth(u, -.35, .25), 0.)); edit(SUIT, tear); WS = near_weights(SUIT, B, W)
keep = (W[:, [i for n, i in col.items() if n in ('Head', 'Neck') or 'Hand' in n]].sum(1) > .02)
keep &= ~((W[:, col['Neck']] + W[:, col['Head']] < .999) & (np.abs(B[:, 0]) < .12) & (lim < -.06))              # шея под воротником не видна
u, near = cut(body, W); keep |= near & (u > .02)
W0 = W; print('ТЕЛО до', len(body.data.polygons)); edit(body, ~keep)

# ---------- бюджет ----------
CAT = {n: 'голова с шеей' if n in ('Head', 'Neck') else 'кисти' if 'Hand' in n else 'руки' if 'Arm' in n else 'ноги' if 'Leg' in n else 'ступни' if ('Foot' in n or 'Toe' in n) else 'торс' for n in NAMES}
BUDGET = {'голова с шеей': 3000, 'торс': 3100, 'руки': 1450, 'кисти': 3400, 'ноги': 4000, 'ступни': 1600, 'глаза': 500, 'зубы и язык': 1000, 'топор и воротник': 2000}
cats = list(dict.fromkeys(CAT.values())); MC = np.zeros((len(NAMES), len(cats)))
for n, i in col.items(): MC[i, cats.index(CAT[n])] = 1
def counts(o, Wo, acc):
    vc = Wo @ MC
    for f in o.data.polygons: c = cats[int(vc[list(f.vertices)].sum(0).argmax())]; acc[c] = acc.get(c, 0) + 1
    return acc
def decimate(o, ratio, group=None):
    dm = o.modifiers.new('d', 'DECIMATE'); dm.ratio = ratio
    if group: dm.vertex_group = group; dm.vertex_group_factor = 1.
    bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='d')
    b = bmesh.new(); b.from_mesh(o.data)                                                              # треугольники склеиваем обратно в четырёхугольники, иначе счёт граней врёт
    bmesh.ops.join_triangles(b, faces=[f for f in b.faces if len(f.verts) == 3], angle_face_threshold=math.radians(75), angle_shape_threshold=math.radians(110), cmp_uvs=False); b.to_mesh(o.data); b.free(); o.data.update()
W = weights(); vg = body.vertex_groups.new(name='dec'); wd = smooth(W[:, col['Head']] + W[:, col['Neck']], .2, .6); fr = coords(body)
inner = (fr[:, 1] > LIP[1] + .012) & (np.abs(fr[:, 0]) < .035) & (np.abs(fr[:, 2] - LIP[2]) < .045) & (fr[:, 1] < YA)   # рот изнутри
wd *= np.where(inner | (mindist(fr, EP) < .004), 1., .3)                                             # грани берём изо рта и ушей, череп и лицо остаются круглыми
print('ГОЛОВА до', counts(body, W, {})['голова с шеей'], 'рот', int(inner.sum()), flush=True)
for i in np.nonzero(wd > .01)[0]: vg.add([int(i)], float(wd[i]), 'REPLACE')
edit(body, inner & (fr[:, 1] > LIP[1] + .05)); W = weights()                                           # глотка за зубами не видна
for _ in range(12):
    hn = counts(body, weights(), {})['голова с шеей']
    if hn <= 3260: break
    decimate(body, 1 - .8 * (hn - 3150) / len(body.data.polygons), 'dec')
W = weights()
vg = SUIT.vertex_groups.new(name='dec'); wa = WS[:, [i for n, i in col.items() if CAT[n] == 'руки']].sum(1)
for i in np.nonzero(wa > .3)[0]: vg.add([int(i)], float(wa[i]), 'REPLACE')
for _ in range(4):                                                                                    # рукава: вместе с голым предплечьем в бюджет рук
    na = counts(SUIT, WS, counts(body, W, {}))['руки']
    if na <= 1520: break
    decimate(SUIT, 1 - (na - 1450) / len(SUIT.data.polygons), 'dec'); WS = near_weights(SUIT, B, W0)
for o, n in ((P['teeth'], 1000 - len(P['tongue'].data.polygons)), (P['eyes'], 500)):
    for _ in range(4):
        if len(o.data.polygons) <= n * 1.05: break
        decimate(o, n / len(o.data.polygons))

# ---------- поза: идёт на нас, плечи опущены, голова вперёд, топор в правой руке ----------
def rodrigues(ax, ang):
    a = np.asarray(ax, float); a = a / np.linalg.norm(a); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]]); return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K
def between(a, b):
    a = a / np.linalg.norm(a); b = np.asarray(b, float) / np.linalg.norm(b); v = np.cross(a, b); c = float(a @ b)
    return np.eye(3) if np.linalg.norm(v) < 1e-8 else rodrigues(v, math.atan2(np.linalg.norm(v), c))
AIM = {'Spine': (0, -.1, 1), 'Spine1': (.02, -.2, 1), 'Spine2': (.03, -.24, 1), 'Neck': (.02, -.62, .8),
       'LeftShoulder': (.93, -.14, -.2), 'LeftArm': (.24, .1, -.96), 'LeftForeArm': (.1, -.3, -.95), 'LeftHand': (.02, -.3, -.95),
       'RightShoulder': (-.93, -.14, -.2), 'RightArm': (-.3, .06, -.95), 'RightForeArm': (-.16, -.62, -.77), 'RightHand': (-.1, -.6, -.79),
       'LeftUpLeg': (.07, -.24, -.97), 'LeftLeg': (.03, .06, -1), 'RightUpLeg': (-.09, .16, -.98), 'RightLeg': (-.03, .42, -.9)}
LOC = {}                                                                                              # сгиб пальцев: поворот в покое вокруг поперечной оси ладони
for sd, curl in (('Left', (22, 34, 26)), ('Right', (62, 78, 48))):
    d = TL[sd + 'Hand'] - H[sd + 'Hand']; a = H[sd + 'HandIndex1'] - H[sd + 'HandPinky1']; pn = np.cross(d, a); pn /= np.linalg.norm(pn); pn = -pn if pn[2] > 0 else pn
    for f in ('Index', 'Middle', 'Ring', 'Pinky'):
        for i in (1, 2, 3): fd = TL[f'{sd}Hand{f}{i}'] - H[f'{sd}Hand{f}{i}']; LOC[f'{sd}Hand{f}{i}'] = rodrigues(np.cross(fd, pn), math.radians(curl[i - 1]))
    if sd == 'Right':
        for i, an in ((1, 18), (2, 32), (3, 30)): fd = TL[f'RightHandThumb{i}'] - H[f'RightHandThumb{i}']; LOC[f'RightHandThumb{i}'] = rodrigues(np.cross(fd, pn * .6 - a / np.linalg.norm(a)), math.radians(an))
        PN, AC = pn, a / np.linalg.norm(a)
ROLL = 50
def solve(knee):
  Gm = {}
  for n in NAMES:
    Gp = Gm[PAR[n]] if PAR[n] else np.eye(4); Rp = Gp[:3, :3]; hp = Rp @ H[n] + Gp[:3, 3]; R = np.eye(3)
    if n in AIM: R = between(Rp @ (TL[n] - H[n]), knee if n == 'RightLeg' else AIM[n])
    if n in ('LeftFoot', 'LeftToeBase', 'RightToeBase'): R = Rp.T                                      # подошва стоит на земле
    if n == 'RightFoot': R = rodrigues((1, 0, 0), math.radians(24)) @ Rp.T                             # задняя нога на носке
    if n == 'RightHand': R = rodrigues(AIM[n], math.radians(ROLL)) @ R                                 # кисть довёрнута: топор поперёк тела, виден спереди
    if n in LOC: R = Rp @ LOC[n] @ Rp.T
    if n == 'Head': R = rodrigues((0, 0, 1), math.radians(-3)) @ rodrigues((0, 1, 0), math.radians(5)) @ rodrigues((1, 0, 0), math.radians(6)) @ Rp.T   # лицо к зрителю, лоб чуть вперёд: взгляд исподлобья
    A = np.eye(4); A[:3, :3] = R; A[:3, 3] = hp - R @ hp; Gm[n] = A @ Gp
  return Gm
def skin(p, Wo):
    out = np.zeros_like(p)
    for n, i in col.items():
        m = Wo[:, i] > 1e-4
        if m.any(): g = Gm[n]; out[m] += Wo[m, i, None] * (p[m] @ g[:3, :3].T + g[:3, 3])
    return out
app = lambda g, p: p @ g[:3, :3].T + g[:3, 3]
SR = coords(SHOES); rf = SR[:, 0] < 0; best = None                                                    # сгиб заднего колена: обе подошвы на одном уровне
for an in np.radians(np.arange(4, 60, 2)):
    Gm = solve((-.03, math.sin(an), -math.cos(an))); z = skin(SR, WF)[:, 2]; d_ = abs(z[rf].min() - z[~rf].min())
    if best is None or d_ < best[0]: best = (d_, an, Gm)
Gm = best[2]; print('СТОПЫ разница, мм', round(best[0] * 1000, 1), 'колено', round(math.degrees(best[1])))
set_coords(body, skin(coords(body), W)); set_coords(SUIT, skin(coords(SUIT), WS)); set_coords(SHOES, skin(coords(SHOES), WF))
for n in ('eyes', 'teeth', 'tongue'): set_coords(P[n], app(Gm['Head'], coords(P[n])))
zmin = coords(SHOES)[:, 2].min()
for o in OBJ: q = coords(o); q[:, 2] -= zmin; set_coords(o, q)
for n in Gm: Gm[n][2, 3] -= zmin

# ---------- аварийный топор из салона: рукоять в кулаке, лезвие и пика ----------
def mesh(name, vs, fs, sm=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in vs], [], fs); me.update(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    for f in me.polygons: f.use_smooth = sm
    return o
g = Gm['RightHand']; ax = g[:3, :3] @ AC; pn = g[:3, :3] @ PN; pn = pn - (pn @ ax) * ax; pn /= np.linalg.norm(pn); fw = np.cross(ax, pn)
kn = np.mean([app(Gm['RightHand'], H[f'RightHand{f}1']) for f in ('Index', 'Middle', 'Ring', 'Pinky')], 0); hdir = app(g, TL['RightHand']) - app(g, H['RightHand']); hdir /= np.linalg.norm(hdir)
C = kn + pn * .027 + hdir * .004; EDGE = hdir if abs(hdir @ ax) < .5 else fw; EDGE = EDGE - (EDGE @ ax) * ax; EDGE /= np.linalg.norm(EDGE); SIDE = np.cross(ax, EDGE)
vs, fs = [], []; prof = ((-.13, .017), (-.115, .019), (-.05, .0145), (.06, .0145), (.2, .013), (.33, .013))
for z, r in prof:
    for j in range(10): a = 2 * math.pi * j / 10; vs.append(C + ax * z + r * (1.15 * math.cos(a) * EDGE + .85 * math.sin(a) * SIDE))
for i in range(len(prof) - 1):
    for j in range(10): fs.append((i * 10 + j, i * 10 + (j + 1) % 10, (i + 1) * 10 + (j + 1) % 10, (i + 1) * 10 + j))
fs += [tuple(range(9, -1, -1)), tuple(range(50, 60))]; HANDLE = mesh('axe-handle', vs, fs, True)
sec = [(-.12, .0, .004), (-.055, .009, .008), (-.02, .021, .013), (.02, .021, .013), (.055, .03, .009), (.095, .052, .004), (.108, .056, .0006)]   # (вперёд, полувысота, полутолщина): пика, проушина, лезвие
vs, fs = [], []; HC = C + ax * .31
for e, hh, th in sec:
    dz = -.012 if e < -.1 else 0
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)): vs.append(HC + EDGE * e + ax * (hh * a + dz) + SIDE * th * b)
for i in range(len(sec) - 1):
    for j in range(4): fs.append((i * 4 + j, i * 4 + (j + 1) % 4, (i + 1) * 4 + (j + 1) % 4, (i + 1) * 4 + j))
fs += [(3, 2, 1, 0), tuple(range(24, 28))]; BLADE = mesh('axe-head', vs, fs); attr(BLADE, 'edge', np.repeat([abs(s[0]) / .108 if s[0] > 0 else 0 for s in sec], 4))
AXE = [HANDLE, BLADE]

# ---------- счёт ----------
sc_ = counts(SUIT, WS, {}); collar = sc_.pop('голова с шеей', 0); cnt = counts(SHOES, WF, counts(body, W, sc_)); cnt['глаза'] = len(P['eyes'].data.polygons); cnt['зубы и язык'] = len(P['teeth'].data.polygons) + len(P['tongue'].data.polygons)
cnt['топор и воротник'] = collar + sum(len(o.data.polygons) for o in AXE); TOTAL = sum(cnt.values())
for n, v in cnt.items(): print('POLY', n, v, 'бюджет', BUDGET[n], flush=True)
print('POLY всего', TOTAL, 'бюджет', sum(BUDGET.values()) - 2000, '+ особое до 2000', flush=True)

# ---------- материалы ----------
for o in OBJ + AXE:                                                                                   # координаты для узоров: не плывут, когда голова поворачивается
    a = o.data.attributes.new('rest', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', coords(o).astype(np.float32).ravel()); o.data.materials.clear()
for o in OBJ:
    for f in o.data.polygons: f.use_smooth = True
def nodes(name): m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; return m, t, t.nodes['Principled BSDF']
def at(t, name, out='Fac'): a = t.nodes.new('ShaderNodeAttribute'); a.attribute_name = name; return a.outputs[out]
def mix(t, f, a, b, mode='MIX'):
    mx = t.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = mode
    if isinstance(f, (int, float)): mx.inputs[0].default_value = f
    else: t.links.new(f, mx.inputs[0])
    for i, c in ((6, a), (7, b)):
        if isinstance(c, tuple): mx.inputs[i].default_value = c + (1,)
        else: t.links.new(c, mx.inputs[i])
    return mx.outputs[2]
def rng(t, src, a, b, lo=0., hi=1.):
    r = t.nodes.new('ShaderNodeMapRange'); t.links.new(src, r.inputs[0])
    for i, v in ((1, a), (2, b), (3, lo), (4, hi)): r.inputs[i].default_value = v
    return r.outputs[0]
def math_(t, op, a, b):
    m = t.nodes.new('ShaderNodeMath'); m.operation = op
    for i, v in enumerate((a, b)):
        if isinstance(v, (int, float)): m.inputs[i].default_value = v
        else: t.links.new(v, m.inputs[i])
    return m.outputs[0]
def noise(t, v, sc_, det=6, dist=0.):
    n = t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = sc_; n.inputs['Detail'].default_value = det; n.inputs['Distortion'].default_value = dist; t.links.new(v, n.inputs['Vector']); return n.outputs['Fac']
def cells(t, v, sc_, warp=.25):
    n = t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = sc_ * .7; t.links.new(v, n.inputs['Vector']); s = t.nodes.new('ShaderNodeVectorMath'); s.operation = 'SCALE'; s.inputs[3].default_value = warp * 8 / sc_; t.links.new(n.outputs['Color'], s.inputs[0])
    a = t.nodes.new('ShaderNodeVectorMath'); t.links.new(v, a.inputs[0]); t.links.new(s.outputs[0], a.inputs[1]); vo = t.nodes.new('ShaderNodeTexVoronoi'); vo.feature = 'DISTANCE_TO_EDGE'; vo.inputs['Scale'].default_value = sc_; t.links.new(a.outputs[0], vo.inputs['Vector']); return vo.outputs['Distance']
def tex(t, f): n = t.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(os.path.join(ASSETS, f)); return n.outputs['Color']
def bump(t, p, hgt, s, d):
    b = t.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value = s; b.inputs['Distance'].default_value = d; t.links.new(hgt, b.inputs['Height']); t.links.new(b.outputs[0], p.inputs['Normal'])
# кожа: под одеждой бледная и живая, на открытых местах чёрная корка, в трещинах мокрое красное, кое-где корка отвалилась
m, t, p = nodes('skin'); v = at(t, 'rest', 'Vector'); pale = mix(t, .55, tex(t, 'skins/old_caucasian_male/old_lightskinned_male_diffuse.png'), (.27, .255, .23))
bruise = mix(t, rng(t, noise(t, v, 11, 5), .55, .75), pale, (.17, .09, .11))
blot, fine, crk = noise(t, v, 16, 5, .4), noise(t, v, 95, 6), cells(t, v, 34)
edge = math_(t, 'ADD', at(t, 'lim'), math_(t, 'MULTIPLY', math_(t, 'SUBTRACT', noise(t, v, 60, 4), .5), .014)); inside = rng(t, edge, -.001, .002)
raw = mix(t, fine, (.06, .008, .007), (.15, .032, .025)); tar = mix(t, fine, (.01, .0075, .006), (.075, .056, .04))
off = rng(t, blot, .57, .62); crack = math_(t, 'MULTIPLY', rng(t, crk, .03, .008), rng(t, noise(t, v, 13, 3), .5, .6))   # трещины только местами
cr = mix(t, crack, tar, raw); cr = mix(t, off, cr, raw); cr = mix(t, math_(t, 'MULTIPLY', at(t, 'gore'), rng(t, noise(t, v, 40, 4), .35, .55)), cr, (.11, .006, .004))
t.links.new(mix(t, inside, bruise, cr), p.inputs['Base Color'])
wet = math_(t, 'MAXIMUM', math_(t, 'MAXIMUM', crack, off), at(t, 'gore')); t.links.new(math_(t, 'SUBTRACT', .62, math_(t, 'MULTIPLY', math_(t, 'MULTIPLY', wet, inside), .36)), p.inputs['Roughness'])
p.inputs['Subsurface Weight'].default_value = .1; p.inputs['Subsurface Radius'].default_value = (.5, .15, .08); p.inputs['Subsurface Scale'].default_value = .008
rel = math_(t, 'ADD', math_(t, 'MULTIPLY', rng(t, crk, 0., .05), .35), math_(t, 'MULTIPLY', fine, .5)); rel = math_(t, 'SUBTRACT', rel, math_(t, 'MULTIPLY', off, .8))
bump(t, p, math_(t, 'MULTIPLY', rel, rng(t, edge, -.001, .002, .12, 1.)), .8, .004); body.data.materials.append(m)
# костюм: шерсть, белая радиоактивная пыль на плечах, засохшая кровь на груди и у рваного рукава
def cloth(name, f, k_, rough):
    m, t, p = nodes(name); v = at(t, 'rest', 'Vector'); c = mix(t, 1., tex(t, f), k_, 'MULTIPLY'); n1, n2 = noise(t, v, 5, 7, .5), noise(t, v, 23, 5)
    ge = t.nodes.new('ShaderNodeNewGeometry'); sx = t.nodes.new('ShaderNodeSeparateXYZ'); t.links.new(ge.outputs['Normal'], sx.inputs[0]); up = rng(t, sx.outputs['Z'], .15, .9)
    c = mix(t, math_(t, 'MULTIPLY', rng(t, n1, .42, .7), .45), c, (.05, .043, .035))
    c = mix(t, math_(t, 'MULTIPLY', up, rng(t, n2, .35, .7, .1, .6)), c, (.34, .31, .26)); return m, t, p, v, c, n2
m, t, p, v, c, n2 = cloth('suit', 'clothes/male_elegantsuit01/male_elegantsuit01_diffuse.png', (.95, .95, .95), .9)
sp = t.nodes.new('ShaderNodeSeparateXYZ'); t.links.new(v, sp.inputs[0]); chest = math_(t, 'MULTIPLY', rng(t, sp.outputs['Z'], 1.05, 1.42), rng(t, math_(t, 'ABSOLUTE', sp.outputs['X'], 0), .15, .02))
c = mix(t, math_(t, 'MULTIPLY', chest, rng(t, n2, .34, .5)), c, (.05, .005, .004)); c = mix(t, math_(t, 'MULTIPLY', at(t, 'fray'), rng(t, n2, .3, .55)), c, (.04, .012, .009))
t.links.new(c, p.inputs['Base Color']); p.inputs['Roughness'].default_value = .9; p.inputs['Sheen Weight'].default_value = .15
bump(t, p, math_(t, 'ADD', noise(t, v, 6.5, 3, 2.2), math_(t, 'MULTIPLY', noise(t, v, 420, 2), .05)), .6, .035); SUIT.data.materials.append(m)
m, t, p, v, c, n2 = cloth('shoes', 'clothes/shoes04/shoes04_diffuse.png', (1., .95, .9), .5); t.links.new(c, p.inputs['Base Color']); p.inputs['Roughness'].default_value = .5; SHOES.data.materials.append(m)
m, t, p = nodes('teeth'); v = at(t, 'rest', 'Vector'); t.links.new(mix(t, rng(t, noise(t, v, 70, 4), .5, .66), (.5, .4, .23), (.12, .01, .007)), p.inputs['Base Color']); p.inputs['Roughness'].default_value = .3; P['teeth'].data.materials.append(m)
m, t, p = nodes('tongue'); p.inputs['Base Color'].default_value = (.09, .02, .02, 1); p.inputs['Roughness'].default_value = .35; P['tongue'].data.materials.append(m)
m, t, p = nodes('handle'); v = at(t, 'rest', 'Vector'); t.links.new(mix(t, rng(t, noise(t, v, 30, 5), .5, .7), (.3, .018, .01), (.03, .02, .016)), p.inputs['Base Color']); p.inputs['Roughness'].default_value = .5; HANDLE.data.materials.append(m)
m, t, p = nodes('blade'); v = at(t, 'rest', 'Vector'); c = mix(t, rng(t, at(t, 'edge'), .75, .9), (.26, .016, .01), (.42, .42, .4)); c = mix(t, rng(t, noise(t, v, 38, 5), .52, .62), c, (.06, .006, .004))
t.links.new(c, p.inputs['Base Color']); t.links.new(rng(t, at(t, 'edge'), .75, .9), p.inputs['Metallic']); p.inputs['Roughness'].default_value = .36; BLADE.data.materials.append(m)

# ---------- глаза на зрителя: мутная бледная радужка, полопавшиеся сосуды ----------
HC_ = np.mean([app(Gm['Head'], e) for e in EYES], 0); E = coords(P['eyes']); ang = np.zeros(len(E)); inv = np.linalg.inv(Gm['Head']); fw = Gm['Head'][:3, :3] @ np.array((0, -1., 0)); TGT = HC_ + np.array((0, -3., 0))
for s in (1, -1):
    m_ = app(inv, E)[:, 0] * s > 0; c = E[m_].mean(0); d = TGT - c; R = between(fw, d); E[m_] = (E[m_] - c) @ R.T + c; q = E[m_] - c; ang[m_] = np.arccos(np.clip(q @ d / np.linalg.norm(q, axis=1) / np.linalg.norm(d), -1, 1))
set_coords(P['eyes'], E); attr(P['eyes'], 'eyeang', ang / math.pi)
m, t, p = nodes('eye'); r = t.nodes.new('ShaderNodeValToRGB'); t.links.new(at(t, 'eyeang'), r.inputs[0]); cr = r.color_ramp; cr.elements[0].position = 0; cr.elements[0].color = (.015, .013, .012, 1); cr.elements[1].position = .4; cr.elements[1].color = (.42, .05, .035, 1)
for pos, c in ((.036, (.02, .018, .016)), (.05, (.5, .53, .5)), (.1, (.36, .4, .38)), (.116, (.08, .08, .075)), (.13, (.68, .58, .47)), (.22, (.6, .33, .25))): cr.elements.new(pos).color = c + (1,)
t.links.new(r.outputs[0], p.inputs['Base Color']); p.inputs['Roughness'].default_value = .2; p.inputs['Coat Weight'].default_value = 1; p.inputs['Coat Roughness'].default_value = .03; P['eyes'].data.materials.append(m)
WALKER = OBJ + AXE

# ---------- съёмка ----------
sc = bpy.context.scene; pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
for dv in pr.devices: dv.use = dv.type == 'OPTIX'
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'GPU'; cy.samples = 256 if MODE == 'full' else 48; cy.use_denoising = True; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.014, .012, .011, 1)
bpy.ops.mesh.primitive_plane_add(size=60); fl = bpy.context.object; m, t, p = nodes('floor'); p.inputs['Base Color'].default_value = (.035, .032, .03, 1); p.inputs['Roughness'].default_value = .5; fl.data.materials.append(m)
def light(loc, aim, e, c, size):
    d = bpy.data.lights.new('l', 'AREA'); d.energy = e; d.color = c; d.size = size; o = bpy.data.objects.new('l', d); o.location = loc; o.rotation_euler = (V(aim) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o)
light((-1.7, -2.4, 2.5), (0, 0, 1.2), 130, (1., .74, .5), .8); light((1.9, 1.7, 2.3), (0, 0, 1.2), 150, (.62, .85, .72), .8); light((1.8, -2.2, 1.), (0, 0, 1.), 18, (1., .8, .65), 2.)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; r = sc.render
r.resolution_x, r.resolution_y = (900, 1125) if MODE == 'full' else (640, 800); r.use_stamp = True
for a in dir(r):
    if a.startswith('use_stamp_') and isinstance(getattr(r, a), bool): setattr(r, a, a == 'use_stamp_note')
r.stamp_note_text = f'Radiation Walker   {TOTAL} граней'; r.stamp_font_size = 24
def shot(name, tgt, az, el, dist, lens):
    a, e = math.radians(az), math.radians(el); loc = np.array(tgt) + dist * np.array((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.data.lens = lens; cam.location = loc; cam.rotation_euler = (V(tgt) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); r.filepath = os.path.join(OUT, f'rw-{name}.png'); bpy.ops.render.render(write_still=True); print('SHOT', name, flush=True)
if __name__ == '__main__':
    mid = (0, -.12, .9); V_ = dict(front=(mid, 0, 2, 4.6, 80), side=(mid, -90, 2, 4.6, 80), face=(tuple(HC_ + (0, .02, -.03)), -16, 0, 1.15, 95)); V_['34'] = (mid, -38, 4, 4.6, 80)
    for n in SHOTS:
        if not ONLY or n in ONLY.split(','): shot(n, *V_[n])
