# Feeding Dead, морф: варианты всего тела на выбор (Blender 4.5, Cycles). Основа: человек MakeHuman со скелетом Mixamo (mh.py).
#   blender -b --factory-startup -P _src/kiosk/fd_body.py -- ПАПКА ВАРИАНТ [test|full]     ВАРИАНТ: 1..6, или sheet (собрать лист)
# Внешность (описание и референсы): собачья морда, длинные клыки в запёкшейся крови, глаза смотрят на зрителя, уши вытянуты в стороны,
#   длинное гибкое изогнутое туловище, мускулистые конечности с обратными суставами, пальцы с огромными когтями,
#   длинный тонкий голый хвост с короткими шипами на конце, горб на загривке, плоская голова.
# Анатомия идёт от скелета: кости удлиняются в покое (позвоночник, шея, руки, пальцы, плюсна), потом тело ставится в позу
#   по весам костей; хвост и когти строятся уже в позе от костей. Сетка не подразделяется; счёт граней по частям сверяется с планом.
# Пишет в ПАПКУ: vN-34.png и vN-side.png; sheet собирает fd-body-sheet.png.
import bpy, sys, os, math, bmesh
import numpy as np
from mathutils import Vector as V
HERE = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index('-P') + 1]))
OUT, VAR, MODE = (sys.argv[sys.argv.index('--') + 1:] + ['1', 'test'])[:3]; os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------- позы: направления костей в мире (левая сторона; правая зеркально). Персонаж смотрит в -Y, вверх +Z. Head: куда смотрит морда ----------
CROUCH = {'Hips': (0, -.5, .9), 'Spine': (0, -.7, .7), 'Spine1': (0, -.85, .5), 'Spine2': (0, -.9, .4), 'Neck': (0, -.75, .65), 'Head': (0, -1, -.08),
          'LeftShoulder': (.8, -.4, -.4), 'LeftArm': (.25, -.35, -.9), 'LeftForeArm': (.08, -.45, -.89), 'LeftHand': (.05, -.35, -.94),
          'LeftUpLeg': (.15, -.75, -.65), 'LeftLeg': (.03, .7, -.72), 'LeftFoot': (0, -.4, -.92), 'LeftToeBase': (0, -1, -.03)}
QUAD = {'Hips': (0, -.9, .45), 'Spine': (0, -.97, .25), 'Spine1': (0, -1, .05), 'Spine2': (0, -.97, -.2), 'Neck': (0, -.55, .85), 'Head': (0, -1, .15),
        'LeftShoulder': (.75, -.3, -.6), 'LeftArm': (.12, -.2, -.97), 'LeftForeArm': (.03, -.1, -1), 'LeftHand': (0, -.6, -.8), 'fingers': (0, -1, -.15),
        'LeftUpLeg': (.1, -.45, -.89), 'LeftLeg': (.02, .5, -.87), 'LeftFoot': (0, -.5, -.87), 'LeftToeBase': (0, -1, 0)}
POUNCE = {'Hips': (0, -.6, .8), 'Spine': (0, -.8, .6), 'Spine1': (0, -.9, .4), 'Spine2': (0, -.95, .3), 'Neck': (0, -.6, .8), 'Head': (0, -1, -.08),
          'LeftShoulder': (.75, -.5, -.3), 'LeftArm': (.35, -.6, -.72), 'LeftForeArm': (.15, -.85, -.5), 'LeftHand': (.05, -.9, -.42),
          'LeftUpLeg': (.22, -.8, -.56), 'LeftLeg': (.03, .78, -.62), 'LeftFoot': (0, -.3, -.95), 'LeftToeBase': (0, -1, 0)}
STALK = {'Hips': (0, -.15, 1), 'Spine': (0, -.35, .94), 'Spine1': (0, -.55, .84), 'Spine2': (0, -.7, .7), 'Neck': (0, -.7, .7), 'Head': (0, -1, -.05),
         'LeftShoulder': (.8, -.3, -.45), 'LeftArm': (.2, -.15, -.97), 'LeftForeArm': (.05, -.3, -.95), 'LeftHand': (.03, -.2, -.98),
         'LeftUpLeg': (.1, -.3, -.95), 'LeftLeg': (.02, .35, -.94), 'LeftFoot': (0, -.55, -.83), 'LeftToeBase': (0, -1, 0)}
LOWSNAKE = {'Hips': (0, -.85, .5), 'Spine': (.3, -.9, .2), 'Spine1': (-.1, -1, .05), 'Spine2': (-.35, -.9, .1), 'Neck': (.45, -.6, .65), 'Head': (0, -1, -.05),
            'LeftShoulder': (.8, -.4, -.45), 'LeftArm': (.2, -.45, -.87), 'LeftForeArm': (.05, -.3, -.95), 'LeftHand': (0, -.6, -.8), 'fingers': (0, -1, -.15),
            'LeftUpLeg': (.2, -.75, -.63), 'LeftLeg': (.03, .7, -.71), 'LeftFoot': (0, -.4, -.92), 'LeftToeBase': (0, -1, 0)}
SNAKE = {'Hips': (0, -.4, 1), 'Spine': (.2, -.6, .75), 'Spine1': (-.05, -.85, .5), 'Spine2': (-.25, -.85, .45), 'Neck': (.3, -.7, .6), 'Head': (0, -1, -.08),
         'LeftShoulder': (.8, -.45, -.4), 'LeftArm': (.3, -.4, -.87), 'LeftForeArm': (.1, -.5, -.86), 'LeftHand': (.05, -.4, -.92),
         'LeftUpLeg': (.18, -.65, -.74), 'LeftLeg': (.03, .65, -.76), 'LeftFoot': (0, -.4, -.92), 'LeftToeBase': (0, -1, 0)}

# S: удлинение костей; KM: длина морды; JAW: раскрытие пасти; FANG: клыки; EAR/EA: длина и разворот ушей в стороны; FLAT: высота свода черепа;
# HUMP: горб; TAIL: длина, угол у основания, угол на конце, размах изгиба вбок; CL: когти рук
VARIANTS = {
    '1': dict(name='Охотник', pose=CROUCH, muscle=.9, weight=.3, T={'measure-upperarm-length-incr': .6, 'measure-lowerarm-length-incr': .7},
              S=dict(Spine=1.2, Spine1=1.2, Spine2=1.15, Neck=2.6, Arm=1.1, ForeArm=1.2, Hand=1.15, finger=1.4, UpLeg=1., Leg=1.05, Foot=1.9, ToeBase=1.),
              KM=1.45, JAW=20, FANG=2.2, EAR=1.1, EA=65, FLAT=.65, HUMP=.07, TAIL=(1.1, -40, 15, .15), CL=.07, cloth=True, tail=False, paw=True),   # выбран: доводка и одежда
    '2': dict(name='Пёс', pose=QUAD, muscle=.9, weight=.3, T={'measure-upperarm-length-incr': .8, 'measure-lowerarm-length-incr': 1.},
              S=dict(Spine=1.35, Spine1=1.35, Spine2=1.25, Neck=2.9, Arm=1.15, ForeArm=1.35, Hand=1.15, finger=1.3, UpLeg=1., Leg=1.1, Foot=2.1, ToeBase=1.2),
              KM=1.6, JAW=24, FANG=2.4, EAR=1.4, EA=75, FLAT=.55, HUMP=.065, TAIL=(1.3, -25, 30, .25), CL=.075),
    '3': dict(name='Жердь', pose=STALK, muscle=.7, weight=.15, T={'measure-upperarm-length-incr': 1., 'measure-lowerarm-length-incr': 1., 'torso-scale-horiz-decr': .4},
              S=dict(Spine=1.35, Spine1=1.35, Spine2=1.3, Neck=2.3, Arm=1.25, ForeArm=1.35, Hand=1.2, finger=1.5, UpLeg=1.15, Leg=1.2, Foot=1.8, ToeBase=1.25),
              KM=1., JAW=16, FANG=2., EAR=.9, EA=60, FLAT=.7, HUMP=.035, TAIL=(1.0, -60, -10, .1), CL=.09),
    '4': dict(name='Громила', pose=QUAD, muscle=1., weight=.6, T={'torso-vshape-incr': .8, 'measure-shoulder-dist-incr': .6, 'measure-upperarm-length-incr': .4},
              S=dict(Spine=1.1, Spine1=1.1, Spine2=1.1, Neck=1.9, Arm=1.05, ForeArm=1.1, Hand=1.2, finger=1.3, UpLeg=1., Leg=1., Foot=1.7, ToeBase=1.15),
              KM=.9, JAW=22, FANG=1.9, EAR=.7, EA=55, FLAT=.6, HUMP=.085, TAIL=(.9, -45, 0, .1), CL=.065),
    '5': dict(name='Змей', pose=LOWSNAKE, muscle=.85, weight=.25, T={'measure-upperarm-length-incr': .6, 'measure-lowerarm-length-incr': .8},
              S=dict(Spine=1.45, Spine1=1.45, Spine2=1.35, Neck=3.1, Arm=1.1, ForeArm=1.25, Hand=1.15, finger=1.4, UpLeg=1., Leg=1.05, Foot=1.9, ToeBase=1.2),
              KM=1.3, JAW=20, FANG=2.2, EAR=1.2, EA=70, FLAT=.6, HUMP=.05, TAIL=(1.5, -30, 40, .45), CL=.07),
    '6': dict(name='Прыгун', pose=POUNCE, muscle=1., weight=.3, T={'measure-upperarm-length-incr': .6, 'measure-lowerarm-length-incr': .7},
              S=dict(Spine=1.2, Spine1=1.2, Spine2=1.15, Neck=2.4, Arm=1.1, ForeArm=1.2, Hand=1.15, finger=1.4, UpLeg=1.05, Leg=1.2, Foot=2.2, ToeBase=1.2),
              KM=1.4, JAW=26, FANG=2.3, EAR=1.3, EA=70, FLAT=.6, HUMP=.05, TAIL=(1.2, -15, 25, .2), CL=.08)}

# ---------- лист сравнения ----------
if VAR == 'sheet':
    ids = sorted(VARIANTS); cols = 3; rows = []
    for g in range(0, len(ids), cols):
        for kind in ('34', 'side'): rows.append([os.path.join(OUT, f'v{i}-{kind}.png') for i in ids[g:g + cols]])
    im0 = bpy.data.images.load(rows[0][0]); w_, h_ = im0.size; sheet = np.zeros((h_ * len(rows), w_ * cols, 4), np.float32)
    for r, row in enumerate(rows):
        for c, f in enumerate(row):
            im = bpy.data.images.load(f); a = np.empty(w_ * h_ * 4, np.float32); im.pixels.foreach_get(a)
            rr = len(rows) - 1 - r; sheet[rr * h_:(rr + 1) * h_, c * w_:(c + 1) * w_] = a.reshape(h_, w_, 4)
    s = bpy.data.images.new('sheet', w_ * cols, h_ * len(rows)); s.pixels.foreach_set(sheet.ravel())
    s.filepath_raw = os.path.join(OUT, 'fd-body-sheet.png'); s.file_format = 'PNG'; s.save(); print('SHEET', s.filepath_raw); sys.exit(0)
if VAR.startswith('sheet'):                                                                          # sheet1: лист одного варианта, 2×2 вида
    n_ = VAR[5:]; fs = [[f'v{n_}-34', f'v{n_}-side'], [f'v{n_}-back', f'v{n_}-head']]
    im0 = bpy.data.images.load(os.path.join(OUT, fs[0][0] + '.png')); w_, h_ = im0.size; sheet = np.zeros((h_ * 2, w_ * 2, 4), np.float32)
    for r, row in enumerate(fs):
        for c, f in enumerate(row):
            im = bpy.data.images.load(os.path.join(OUT, f + '.png')); a = np.empty(w_ * h_ * 4, np.float32); im.pixels.foreach_get(a)
            sheet[(1 - r) * h_:(2 - r) * h_, c * w_:(c + 1) * w_] = a.reshape(h_, w_, 4)
    s = bpy.data.images.new('sheet', w_ * 2, h_ * 2); s.pixels.foreach_set(sheet.ravel())
    s.filepath_raw = os.path.join(OUT, f'fd-v{n_}-sheet.png'); s.file_format = 'PNG'; s.save(); print('SHEET', s.filepath_raw); sys.exit(0)

VA = VARIANTS[VAR]
G = {'__name__': 'mh'}; exec(open(os.path.join(HERE, 'mh.py'), encoding='utf-8').read(), G)
coords, set_coords, normals, attr, smooth, mindist = G['coords'], G['set_coords'], G['normals'], G['attr'], G['smooth'], G['mindist']

# ---------- человек: злое лицо, сухое жилистое тело ----------
T = {'chin-prognathism-incr': .6, 'chin-bones-incr': .5, 'eyebrows-trans-forward': .8, 'eyebrows-angle-down': .5, 'head-age-incr': .5, 'head-fat-decr': .6,
     'nose-flaring-incr': .5, 'nose-nostrils-width-incr': .4, 'head-scale-vert-decr': .4, 'neck-back-scale-depth-incr': .5}
T.update({'torso-vshape-incr': .5, 'measure-shoulder-dist-incr': .4, 'torso-muscle-dorsi-incr': .6, 'torso-muscle-pectoral-incr': .5, 'measure-waist-circ-decr': .6,
          'measure-upperarm-circ-incr': .8, 'measure-thigh-circ-incr': .6, 'measure-calf-circ-incr': .7})
for s in 'lr':
    T.update({f'{s}-ear-scale-incr': 1., f'{s}-ear-shape-pointed': .8, f'{s}-cheek-bones-incr': .6, f'{s}-cheek-volume-decr': .6, f'{s}-hand-fingers-length-incr': .6,
              f'{s}-upperarm-muscle-incr': .8, f'{s}-lowerarm-muscle-incr': .8, f'{s}-upperarm-shoulder-muscle-incr': .7, f'{s}-upperleg-muscle-incr': .6,
              f'{s}-lowerleg-muscle-incr': .6})
T.update(VA['T'])
U = {'eyebrows-left-down': .7, 'eyebrows-right-down': .7, 'eyebrows-left-extern-up': .3, 'eyebrows-right-extern-up': .3, 'eye-left-opened-up': .45,
     'eye-right-opened-up': .45, 'eye-left-slit': .2, 'eye-right-slit': .2, 'nose-left-elevation': .6, 'nose-right-elevation': .6,
     'mouth-upward-retraction': 1., 'mouth-depression-retraction': .7, 'mouth-eversion': .5}
body, P, J = G['human'](dict(age=.6, muscle=VA['muscle'], weight=VA['weight'], height=.6), T, U, ('eyes', 'teeth', 'tongue'))
RIG = G['HumanService'].add_builtin_rig(body, 'mixamo')
for md in list(body.modifiers):
    if md.type == 'ARMATURE': body.modifiers.remove(md)
OBJ = [body] + list(P.values())
k, z0 = G['bake'](OBJ)
J = {n: (np.asarray(p) - np.array((0, 0, z0))) * k for n, p in J.items()}
short = lambda n: n.split(':')[1]
depth = lambda b: 0 if b.parent is None else 1 + depth(b.parent)
bones = sorted(RIG.data.bones, key=depth)
NAMES = [short(b.name) for b in bones]; PAR = {short(b.name): short(b.parent.name) if b.parent else None for b in bones}
H = {short(b.name): (np.array(RIG.matrix_world @ b.head_local) - (0, 0, z0)) * k for b in bones}
TL = {short(b.name): (np.array(RIG.matrix_world @ b.tail_local) - (0, 0, z0)) * k for b in bones}
bpy.data.objects.remove(RIG)
DESC = {n: set() for n in NAMES}
for n in reversed(NAMES):
    if PAR[n]: DESC[PAR[n]] |= {n} | DESC[n]
col = {n: i for i, n in enumerate(NAMES)}
def weights():
    gi = {g.index: short(g.name) for g in body.vertex_groups if g.name.startswith('mixamorig:')}
    W = np.zeros((len(body.data.vertices), len(NAMES)))
    for v in body.data.vertices:
        for e in v.groups:
            n = gi.get(e.group)
            if n in col: W[v.index, col[n]] += e.weight
    s = W.sum(1); W[s == 0, col['Hips']] = 1; s[s == 0] = 1
    return W / s[:, None]
W = weights()
WH = W[:, col['Head']]

# ---------- голова: собачья морда, пасть, клыки, плоский череп, уши в стороны ----------
E = coords(P['eyes']); EL, ER = E[E[:, 0] > 0].mean(0), E[E[:, 0] < 0].mean(0); EYE = (EL + ER) / 2
LIP = J['lips']; LP = J['lips-pts']; MW = LP[:, 0].max(); EP = J['ears-pts']; YA = EP[:, 1].mean()
B = coords(body); BROW = EYE[2] + .028
CHIN = B[(np.abs(B[:, 0]) < .01) & (B[:, 1] < LIP[1] + .03) & (B[:, 2] > LIP[2] - .1)][:, 2].min()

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
    L = VA['FANG'] if .013 < abs(ax[0]) < .024 else 1.35
    q[:, 2] = root + (q[:, 2] - root) * L; q[:, :2] = ax + (q[:, :2] - ax) * (1.25 - .75 * t ** 1.5)[:, None]; Tt[c] = q
set_coords(P['teeth'], Tt)

HINGE = np.array((0., YA - .012, EP[:, 2].mean() - .022)); JAW = math.radians(VA['JAW'])
def jaw(p, w):
    a = JAW * w; c, s_ = np.cos(a), np.sin(a); q = p - HINGE
    return HINGE + np.stack([q[:, 0], c * q[:, 1] - s_ * q[:, 2], s_ * q[:, 1] + c * q[:, 2]], 1)
w = smooth(LIP[2] + .0012 - B[:, 2], 0, .003)
w *= 1 - smooth(np.abs(B[:, 0]) - MW, 0, .035) * smooth(B[:, 2], LIP[2] - .03, LIP[2] + .002)
w *= smooth(HINGE[1] - B[:, 1], 0, .035) * smooth(B[:, 2], CHIN - .045, CHIN - .005)
set_coords(body, jaw(B, w)); set_coords(P['teeth'], jaw(coords(P['teeth']), low)); set_coords(P['tongue'], jaw(coords(P['tongue']), np.full(len(P['tongue'].data.vertices), .7)))

KM = VA['KM']
def muzzle(p):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    wz = (1 - smooth(z, EYE[2] - .035, EYE[2] + .002)) * smooth(z, CHIN - .05, CHIN - .005)
    f = smooth((YA - y) / (YA - LIP[1]), 0, 1.15) * wz
    out = p.copy(); out[:, 1] = y - KM * (YA - LIP[1]) * f; out[:, 0] = x * (1 - .22 * f); out[:, 2] = z + .01 * f * smooth(z, LIP[2] - .01, EYE[2] - .02)
    return out
def edges(o):
    e = np.empty(len(o.data.edges) * 2, np.int64); o.data.edges.foreach_get('vertices', e); return e.reshape(-1, 2)
def diffuse(o, d, pin, iters):
    e = edges(o); n = len(d); deg = np.maximum(np.bincount(e.ravel(), minlength=n), 1).astype(float)[:, None]; d0 = d.copy()
    for _ in range(iters):
        acc = np.stack([np.bincount(e[:, 0], d[e[:, 1], i], n) + np.bincount(e[:, 1], d[e[:, 0], i], n) for i in range(3)], 1)
        d = np.where(pin[:, None], d0, .5 * d + .5 * acc / deg)
    return d
p0 = coords(body); d = muzzle(p0) - p0
pin = (np.linalg.norm(p0 - EL, axis=1) < .03) | (np.linalg.norm(p0 - ER, axis=1) < .03) | (mindist(p0, LP) < .012)
set_coords(body, p0 + diffuse(body, d, pin, 25)); set_coords(P['tongue'], muzzle(coords(P['tongue'])))
Tt = coords(P['teeth']); Tm = muzzle(Tt); Tt[gum] = Tm[gum]
for c in teeth: Tt[c] += Tm[c].mean(0) - Tt[c].mean(0)
set_coords(P['teeth'], Tt)

# надбровье и плоский широкий череп
B = coords(body); N = normals(body); fwd = smooth(-N[:, 1], 0, .45)
ridge = np.exp(-((B[:, 2] - BROW - .003 - .25 * B[:, 0] ** 2 / .05) / .01) ** 2) * (1 - smooth(np.abs(B[:, 0]), .035, .07)) * fwd
HC = np.array((0., EYE[1] + .085, BROW - .01)); RD = B - HC; RD /= np.linalg.norm(RD, axis=1)[:, None]
B += RD * (ridge * .007)[:, None]; B[:, 1] -= ridge * .004
top = smooth(B[:, 2], BROW - .005, BROW + .04) * smooth(WH, .3, .8)
B[:, 2] -= np.clip(B[:, 2] - BROW, 0, None) * (1 - VA['FLAT']) * top
B[:, 0] *= 1 + .12 * (1 - VA['FLAT']) * top; B[:, 1] += np.clip(B[:, 1] - HC[1], 0, None) * .25 * (1 - VA['FLAT']) * top
set_coords(body, B)

# уши: разворот от черепа в стороны и вытягивание к острому концу
B = coords(body)
for s in (1, -1):
    e = EP[EP[:, 0] * s > 0]; c = e.mean(0); xin = np.abs(e[:, 0]).min()
    root = np.array((s * xin, e[:, 1].min() + .3 * np.ptp(e[:, 1]), c[2]))
    w = (1 - smooth(mindist(B, e), .003, .012)) * smooth(B[:, 0] * s, abs(c[0]) * .75, abs(c[0]) * .9)
    th = math.radians(VA['EA']); ph = -s * th; q = B - root
    qr = np.stack([math.cos(ph) * q[:, 0] - math.sin(ph) * q[:, 1], math.sin(ph) * q[:, 0] + math.cos(ph) * q[:, 1], q[:, 2]], 1)
    dd = np.array((s * math.sin(th), math.cos(th), .08)); dd /= np.linalg.norm(dd)
    along = np.clip(qr @ dd, 0, None); qr += dd * (along * VA['EAR'])[:, None]
    B += w[:, None] * (root + qr - B)
set_coords(body, B)

# горб на загривке
B = coords(body); N = normals(body); c = H['Neck'] + np.array((0, .06, -.03))
g = np.exp(-((B[:, 0] / .1) ** 2 + ((B[:, 2] - c[2]) / .09) ** 2)) * smooth(B[:, 1] - c[1] + .05, 0, .05) * smooth(N[:, 1], 0, .5)
B[:, 1] += VA['HUMP'] * g; B[:, 2] += .3 * VA['HUMP'] * g; set_coords(body, B)

B = coords(body); mid = (np.abs(B[:, 0]) < .02) & (WH > .5); MUZ = B[mid][np.argmin(B[mid][:, 1])] - EP.mean(0)   # от ушей к кончику носа
hd = np.maximum(smooth(W[:, col['Head']], .25, .6), smooth(YA - .01 - B[:, 1], 0, .02) * smooth(B[:, 2], CHIN - .03, CHIN))   # морда и челюсть целиком на кости головы
attr(body, 'hd', hd)                                                                             # переживёт упрощение сетки
def headfix(W):
    a = np.empty(len(body.data.vertices), np.float32); body.data.attributes['hd'].data.foreach_get('value', a); a = np.clip(a, 0, 1).astype(float)
    W = W * (1 - a)[:, None]; W[:, col['Head']] += a; return W
W = headfix(W)
# кровь у пасти: для материала (до упрощения сетки, атрибут переживёт его)
attr(body, 'blood', (1 - smooth(mindist(coords(body), coords(P['teeth'])), .004, .03)) * smooth(LIP[2] + .02 - coords(body)[:, 2], 0, .03))

# ---------- кости: удлинение в покое ----------
def stretch(n, s):
    if abs(s - 1) < 1e-3: return
    h, t = H[n], TL[n]; L = np.linalg.norm(t - h); d = (t - h) / L; off = (s - 1) * L * d
    B = coords(body); ds = [col[c] for c in DESC[n]]
    f = W[:, col[n]] * np.clip(((B - h) @ d) / L, 0, 1) + (W[:, ds].sum(1) if ds else 0)
    set_coords(body, B + f[:, None] * off)
    if 'Head' in DESC[n]:
        for o in P.values(): set_coords(o, coords(o) + off)
    TL[n] = t + off
    for c in DESC[n]: H[c] = H[c] + off; TL[c] = TL[c] + off
S = VA['S']
for n in ('Spine', 'Spine1', 'Spine2', 'Neck'): stretch(n, S[n])
for side in ('Left', 'Right'):
    for n in ('Arm', 'ForeArm', 'Hand', 'UpLeg', 'Leg', 'Foot', 'ToeBase'): stretch(side + n, S[n])
    for f in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky'):
        for i in (1, 2, 3): stretch(f'{side}Hand{f}{i}', S['finger'])
# обратный сустав: пятка человека убирается к плюсне, сама плюсна суше; стопа читается как задняя лапа, а не стопа на цыпочках
for side in ('Left', 'Right'):
    h, t = H[side + 'Foot'], TL[side + 'Foot']; L = np.linalg.norm(t - h); d = (t - h) / L
    B = coords(body); wf = W[:, col[side + 'Foot']]; q = B - h; al = q @ d; perp = q - np.outer(al, d)
    heel = smooth(-al, 0, .035) * wf
    al = np.where(al < 0, al * (1 - .7 * heel), al); perp *= (1 - wf * (.18 + .3 * heel))[:, None]
    set_coords(body, h + np.outer(al, d) + perp)                                                   # всё уже взвешено весом кости стопы
# лапа: пальцы короче, толще и сжаты в комок, сводом вверх (подушечки на земле), большой палец втянут как прибылой
if VA.get('paw'):
    WP = np.zeros(len(body.data.vertices))
    for side, sx in (('Left', 1), ('Right', -1)):
        h, t = H[side + 'ToeBase'], TL[side + 'ToeBase']; L = np.linalg.norm(t - h); d = (t - h) / L
        B = coords(body); wt = W[:, col[side + 'ToeBase']]; q = B - h; u = (q @ d) / L
        lx = q[:, 0] * sx; xc = .017; zc = -.012
        toe = smooth(u, -.05, .12) * wt; big = smooth(-lx, 0, .012)                                  # пальцы; большой палец с внутренней стороны
        q = q + np.outer(L * u * (-toe * (.05 + .45 * big)), d)                                          # большой втянут, как прибылой палец
        q[:, 0] += toe * (q[:, 0] - xc * sx) * .12                                                    # лапа шире
        q[:, 2] = zc + (q[:, 2] - zc) * (1 + .7 * toe) + toe * .01 * big                              # пальцы толще
        q *= (1 + .4 * wt * smooth(u, -.6, -.15))[:, None]                                          # лапа крупнее: пальцы и подушка
        def rotx(qq, piv, ang):                                                                       # поворот вокруг оси X через точку
            r = qq - piv; c_, s_ = np.cos(ang), np.sin(ang)
            return piv + np.stack([r[:, 0], c_ * r[:, 1] - s_ * r[:, 2], s_ * r[:, 1] + c_ * r[:, 2]], 1)
        a1 = np.radians(-28) * smooth(u, -.05, .12) * wt; q1 = rotx(q, np.zeros(3), a1)               # пальцы от подушки вверх
        P1 = rotx((d * L * .45)[None], np.zeros(3), np.array([np.radians(-28)]))[0]
        a2 = np.radians(62) * smooth(u, .3, .55) * wt; q = rotx(q1, P1 + np.array((0, 0, -.004)), a2)  # средний сустав: кончики вниз, в землю
        pad = np.exp(-((u + .2) / .2) ** 2) * wt * smooth(-(q[:, 2] + .014), 0, .006)                   # подушка под плюсной
        q[:, 2] -= .007 * pad; q[:, 0] += .005 * pad * np.sign(q[:, 0] - xc * sx)
        WP = np.maximum(WP, wt * smooth(u, -.5, -.2))
        set_coords(body, h + q)
    e = edges(body); n = len(WP); deg = np.maximum(np.bincount(e.ravel(), minlength=n), 1).astype(float)[:, None]   # сглаживание Таубина: пальцы без граней
    B = coords(body)
    for it in range(8):
        acc = np.stack([np.bincount(e[:, 0], B[e[:, 1], i], n) + np.bincount(e[:, 1], B[e[:, 0], i], n) for i in range(3)], 1) / deg
        B += (WP * (.5 if it % 2 == 0 else -.53))[:, None] * (acc - B)
    set_coords(body, B)

# ---------- полигоны: голова с шеей до бюджета ----------
CAT = {}
for n in NAMES:
    CAT[n] = ('голова с шеей' if n in ('Head', 'Neck') else 'кисти' if 'Hand' in n else 'руки' if 'Arm' in n else 'ноги' if 'Leg' in n
              else 'стопы' if ('Foot' in n or 'Toe' in n) else 'торс')
BUDGET = {'голова с шеей': 3000, 'торс': 3100, 'руки': 1450, 'кисти': 3400, 'ноги': 4000, 'стопы': 1600, 'глаза': 500, 'зубы и язык': 1000, 'хвост и когти': 2000, 'одежда': 2000}
def counts(Wm):
    cats = list(dict.fromkeys(CAT.values())); M = np.zeros((len(NAMES), len(cats)))
    for n, i in col.items(): M[i, cats.index(CAT[n])] = 1
    vc = Wm @ M; out = dict.fromkeys(cats, 0)
    for f in body.data.polygons: out[cats[int(vc[list(f.vertices)].sum(0).argmax())]] += 1
    return out
def decimate(o, ratio, group=None):
    dm = o.modifiers.new('d', 'DECIMATE'); dm.ratio = ratio; dm.use_symmetry = True; dm.symmetry_axis = 'X'
    if group: dm.vertex_group = group; dm.vertex_group_factor = 1.
    bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='d')
vg = body.vertex_groups.new(name='dec'); wd = smooth(W[:, col['Head']] + W[:, col['Neck']], .2, .6)
for i in np.nonzero(wd > .01)[0]: vg.add([int(i)], float(wd[i]), 'REPLACE')
for _ in range(4):
    hn = counts(weights())['голова с шеей']
    if hn <= 3150: break
    tot = len(body.data.polygons); decimate(body, 1 - (hn - 3000) / tot * 1.05, 'dec')
W = headfix(weights())
for o, n in ((P['teeth'], 1000 - len(P['tongue'].data.polygons)), (P['eyes'], 500)):
    for _ in range(4):
        if len(o.data.polygons) <= n * 1.05: break
        dm = o.modifiers.new('d', 'DECIMATE'); dm.ratio = n / len(o.data.polygons)
        bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='d')
REST = coords(body)

# ---------- поза ----------
def rodrigues(axis, ang):
    a = np.asarray(axis, float); a = a / np.linalg.norm(a); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K
def between(a, b):
    a = a / np.linalg.norm(a); b = np.asarray(b, float) / np.linalg.norm(b); v = np.cross(a, b); c = float(a @ b)
    if np.linalg.norm(v) < 1e-8: return np.eye(3) if c > 0 else rodrigues(np.cross(a, (1, 0, 0)) if abs(a[0]) < .9 else np.cross(a, (0, 1, 0)), math.pi)
    return rodrigues(v, math.atan2(np.linalg.norm(v), c))
def full_spec(spec):
    aim = {}
    for n, d in spec.items():
        if n == 'fingers':
            for side, sx in (('Left', 1), ('Right', -1)):
                for f in ('Index', 'Middle', 'Ring', 'Pinky'):
                    for i in (1, 2, 3): aim[f'{side}Hand{f}{i}'] = (sx * d[0], d[1], d[2])
            continue
        aim[n] = d
        if n.startswith('Left'): aim['Right' + n[4:]] = (-d[0], d[1], d[2])
    return aim
def pose(aim, extra=None):
    Gm = {}
    for n in NAMES:
        Gp = Gm[PAR[n]] if PAR[n] else np.eye(4); hp = Gp[:3, :3] @ H[n] + Gp[:3, 3]; R = np.eye(3)
        if n in aim: R = between(Gp[:3, :3] @ (MUZ if n == 'Head' else TL[n] - H[n]), aim[n])
        if extra and n in extra: R = extra[n] @ R
        A = np.eye(4); A[:3, :3] = R; A[:3, 3] = hp - R @ hp; Gm[n] = A @ Gp
    return Gm
def skin(Gm, P0, Wm):
    out = np.zeros_like(P0)
    for n, i in col.items():
        w = Wm[:, i]; m = w > 1e-4
        if m.any(): g = Gm[n]; out[m] += w[m, None] * (P0[m] @ g[:3, :3].T + g[:3, 3])
    return out
def app(g, p): return p @ g[:3, :3].T + g[:3, 3]
CAZ = math.radians(32); CDIR = np.array((math.sin(CAZ), -math.cos(CAZ), 0))                     # главная камера: три четверти справа спереди
aim = full_spec(VA['pose'])
dom = np.array([CAT[NAMES[i]] for i in W.argmax(1)])
if VA['pose'] in (QUAD, LOWSNAKE):                                                               # на четырёх: руки до земли
    feet, hands = dom == 'стопы', dom == 'кисти'; best = None
    for ph in np.radians(np.linspace(-40, 40, 17)):
        a2 = dict(aim); Rx = rodrigues((1, 0, 0), ph)
        for side in ('Left', 'Right'): a2[side + 'Arm'] = Rx @ np.array(aim[side + 'Arm'], float)
        Gm = pose(a2); diff = abs(skin(Gm, REST[hands], W[hands])[:, 2].min() - skin(Gm, REST[feet], W[feet])[:, 2].min())
        if best is None or diff < best[0]: best = (diff, a2)
    aim = best[1]
Gm = pose(aim)
f = Gm['Head'][:3, :3] @ MUZ; up = np.array((0, 0, 1.))                                          # голова поворачивается к зрителю вокруг вертикали
fh = f - (f @ up) * up; yaw = float(np.clip(math.atan2(np.cross(fh, CDIR) @ up, fh @ CDIR), -math.radians(45), math.radians(45)))
Gm = pose(aim, {'Head': rodrigues(up, yaw)})
PB = skin(Gm, REST, W); set_coords(body, PB)
for o in P.values(): set_coords(o, app(Gm['Head'], coords(o)))
zmin = PB[dom == 'стопы'][:, 2].min()
for o in OBJ: p = coords(o); p[:, 2] -= zmin; set_coords(o, p)
for n in Gm: Gm[n][2, 3] -= zmin
PB = coords(body)

# ---------- хвост и когти (в позе, от костей) ----------
def tube(name, pts, radii, sides, cap=True):
    verts, faces = [], []; n = len(pts)
    tg = np.gradient(pts, axis=0); tg /= np.linalg.norm(tg, axis=1)[:, None]
    u = np.cross(tg[0], (0, 0, 1.)); u = u if np.linalg.norm(u) > 1e-3 else np.cross(tg[0], (1, 0, 0.)); u /= np.linalg.norm(u)
    frames = []
    for i in range(n):
        u = u - (u @ tg[i]) * tg[i]; u /= np.linalg.norm(u); w_ = np.cross(tg[i], u); frames.append((u, w_))
        for j in range(sides):
            a = 2 * math.pi * j / sides; verts.append(pts[i] + radii[i] * (math.cos(a) * u + math.sin(a) * w_))
    for i in range(n - 1):
        for j in range(sides): faces.append((i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j))
    if cap:
        verts.append(pts[-1] + tg[-1] * radii[-1]); t = len(verts) - 1
        for j in range(sides): faces.append(((n - 1) * sides + j, (n - 1) * sides + (j + 1) % sides, t))
    return verts, faces, frames, tg
def mesh(name, verts, faces, mat=None, attrs=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    for f in me.polygons: f.use_smooth = True
    for a, vals in (attrs or {}).items(): attr(o, a, vals)
    return o
# хвост: от копчика назад и вниз, дальше поднимается к концу; голый, тонкий, шипы на конце
TLEN, A0, A1, SW = VA['TAIL']; NR, SD = 46, 8
gh = Gm['Hips']; start = app(gh, np.array((0, H['Hips'][1] + .05, H['Hips'][2] - .07)))
back = gh[:3, :3] @ np.array((0, 1., -.25)); back[2] = 0; back /= np.linalg.norm(back); side_ = np.cross((0, 0, 1.), back)
s = np.linspace(0, 1, NR); beta = np.radians(A0 + (A1 - A0) * smooth(s, .1, .9))
dirs = np.cos(beta)[:, None] * back + np.sin(beta)[:, None] * np.array((0, 0, 1.)) + (SW * np.sin(2.2 * math.pi * s))[:, None] * side_
dirs /= np.linalg.norm(dirs, axis=1)[:, None]
pts = start + np.concatenate([[np.zeros(3)], np.cumsum(dirs[:-1] * TLEN / (NR - 1), axis=0)])
rad = .042 * (1 - s) ** .85 + .005
pts[:, 2] = np.maximum(pts[:, 2], rad + .004)
tv, tf, frames, tg = tube('tail', pts, rad, SD)
for i in (NR - 9, NR - 6, NR - 3):                                                               # шипы: короткие конусы, отогнуты к концу
    u, w_ = frames[i]
    for j in range(4):
        a = 2 * math.pi * (j + .5 * (i % 2)) / 4; dr = math.cos(a) * u + math.sin(a) * w_; b0 = len(tv)
        for kk in range(4):
            aa = 2 * math.pi * kk / 4; tv.append(pts[i] + rad[i] * .7 * dr + .006 * (math.cos(aa) * tg[i] + math.sin(aa) * np.cross(dr, tg[i])))
        tv.append(pts[i] + (rad[i] + .028) * dr + .018 * tg[i])
        for kk in range(4): tf.append((b0 + kk, b0 + (kk + 1) % 4, b0 + 4))
TAIL = mesh('tail', tv, tf) if VA.get('tail', True) else mesh('tail', [], [])            # у выбранного варианта хвоста нет
# когти: изогнутые конусы к ладони
def claw(base, d, bend, L, r0, store):
    ss = np.linspace(0, 1, 6); pth = base + np.outer(ss * L, d) + np.outer(.35 * L * ss ** 2, bend)
    v, f_, _, _ = tube('c', pth, r0 * (1 - ss * .85), 6); o = len(store[0]); store[0].extend(v); store[1].extend([tuple(i + o for i in q) for q in f_])
    store[2].extend(list(np.repeat(ss, 6)) + [1.])
CLAWS = ([], [], [])
for side in ('Left', 'Right'):
    a = H[side + 'HandIndex1'] - H[side + 'HandPinky1']; dh = TL[side + 'Hand'] - H[side + 'Hand']; pn = np.cross(dh, a); pn /= np.linalg.norm(pn)
    if pn[2] > 0: pn = -pn                                                                       # ладонь в покое смотрит вниз
    for fn in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky'):
        n3 = f'{side}Hand{fn}3'; g = Gm[n3]; d = g[:3, :3] @ (TL[n3] - H[n3]); d /= np.linalg.norm(d); tip = app(g, TL[n3])
        pw = g[:3, :3] @ pn; bend = pw - (pw @ d) * d; bend /= np.linalg.norm(bend)
        claw(tip - d * .012, d, bend, VA['CL'] * (.8 if fn == 'Thumb' else 1), .0085, CLAWS)
    toe = dom == 'стопы'
    idx = np.nonzero(toe & (W[:, col[side + 'ToeBase']] > .5))[0]
    if len(idx):
        xs = REST[idx, 0]; bins = np.linspace(xs.min(), xs.max(), 6)
        g = Gm[side + 'ToeBase']; d = g[:3, :3] @ (TL[side + 'ToeBase'] - H[side + 'ToeBase']); d /= np.linalg.norm(d)
        for b in range(5):
            if VA.get('paw') and b == (0 if side == 'Left' else 4): continue                             # прибылой палец без когтя
            m = idx[(xs >= bins[b]) & (xs <= bins[b + 1])]
            if not len(m): continue
            v = m[np.argmin(REST[m, 1])]; dd = d + np.array((0, 0, -1.1 if VA.get('paw') else -.45)); dd /= np.linalg.norm(dd); bend = np.array((0, 0, -1.)) - (dd @ (0, 0, -1.)) * dd
            claw(PB[v] - dd * .008, dd, bend / max(np.linalg.norm(bend), 1e-6), VA['CL'] * (.5 if VA.get('paw') else .6), .009 if VA.get('paw') else .0075, CLAWS)
CLAW = mesh('claws', CLAWS[0], CLAWS[1], attrs={'along': CLAWS[2]})

# ---------- одежда (выбранный вариант): обрывки штанов и тельняшки, часы на левой руке ----------
# Ткань снята с самой кожи: те же грани, сдвинутые наружу по нормали, поэтому сидит точно по телу и не проваливается в него.
# Штанины лопнули выше колена (ноги выросли), тельняшка разошлась по хребту (горб и позвоночник), дыра там, где вылез хвост.
CLOTH = []
def pnoise(p, f, seed):
    rng = np.random.default_rng(seed); out = np.zeros(len(p))
    for _ in range(6):
        a = rng.normal(size=3); a /= np.linalg.norm(a); out += np.sin(p @ a * f * rng.uniform(.7, 1.4) + rng.uniform(0, 6.3))
    return out / 2.4
def shell(name, vmask, off, budget):
    n = len(body.data.vertices); attr(body, 'vid', np.arange(n)); attr(body, 'rz', REST[:, 2])
    me = body.data.copy(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not all(vmask[v.index] for v in f.verts)], context='FACES')
    bm.verts.ensure_lookup_table()
    for isl in [c for c in islands_bm(bm) if len(c) < 12]:                                       # мелкие клочки без опоры выбрасываем
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in isl], context='VERTS'); bm.verts.ensure_lookup_table()
    bnd = np.array([v.is_boundary for v in bm.verts]); bm.to_mesh(me); bm.free(); me.update()
    a = np.empty(len(me.vertices), np.float32); me.attributes['vid'].data.foreach_get('value', a); vid = np.rint(a).astype(int)
    NB = normals(body)[vid]; e = edges(o); hop = np.where(bnd, 0., 9.)                            # шаги до рваного края
    for _ in range(5):
        h2 = hop.copy(); np.minimum.at(h2, e[:, 0], hop[e[:, 1]] + 1); np.minimum.at(h2, e[:, 1], hop[e[:, 0]] + 1); hop = h2
    edge = np.exp(-hop / 1.3); nz = pnoise(REST[vid], 40, 7)
    hang = edge * np.clip(.4 + nz, 0, 1) * smooth(-NB[:, 2], -.3, .4)                             # у края лохмотья обвисают вниз
    p = coords(o) + NB * (off + .002 * edge)[:, None]; p[:, 2] -= .01 * hang; set_coords(o, p); attr(o, 'edge', edge)
    for _ in range(4):
        bm = bmesh.new(); bm.from_mesh(o.data); rim = sum(1 for ed in bm.edges if ed.is_boundary); bm.free()
        if len(o.data.polygons) + rim <= budget * 1.05: break
        dm = o.modifiers.new('d', 'DECIMATE'); dm.ratio = (budget - rim) / len(o.data.polygons)
        bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='d')
    sm = o.modifiers.new('s', 'SOLIDIFY'); sm.thickness = .0025; sm.offset = -1; sm.use_rim_only = True   # толщина ткани только по рваному краю
    bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='s')
    for f in o.data.polygons: f.use_smooth = True
    for g in list(o.vertex_groups): o.vertex_groups.remove(g)
    CLOTH.append(o); return o
def islands_bm(bm):
    seen = np.zeros(len(bm.verts), bool); out = []
    for v in bm.verts:
        if seen[v.index]: continue
        st = [v]; comp = []; seen[v.index] = True
        while st:
            a_ = st.pop(); comp.append(a_.index)
            for ed in a_.link_edges:
                c_ = ed.other_vert(a_)
                if not seen[c_.index]: seen[c_.index] = True; st.append(c_)
        out.append(comp)
    return out
if VA.get('cloth'):
    R_ = REST; dmn = np.array(NAMES)[W.argmax(1)]; n1 = pnoise(R_, 26, 1); n2 = pnoise(R_, 70, 2)
    zS = H['Spine'][2]; TR = np.array((0, H['Hips'][1] + .05, H['Hips'][2] - .07))
    # штаны: таз и бёдра, штанины разорваны выше колена, дыра под хвост
    pants = (dmn == 'Hips') | ((dmn == 'Spine') & (R_[:, 2] < zS + .035 + .01 * n2))
    for side in ('Left', 'Right'):
        h, t = H[side + 'UpLeg'], TL[side + 'UpLeg']; tt = ((R_ - h) @ (t - h)) / np.linalg.norm(t - h) ** 2
        pants |= (dmn == side + 'UpLeg') & (tt < .78 + .1 * n1 + .05 * n2)
    if VA.get('tail', True): pants &= np.linalg.norm(R_ - TR, axis=1) > .05 + .015 * n2   # дыра под хвост
    pants &= n1 * .6 + n2 * .4 < 1.05                                                             # протёртые дыры
    # тельняшка-майка: торс над поясом, без шеи и рук; разошлась по хребту, где вырос горб
    tors = np.isin(dmn, ['Spine', 'Spine1', 'Spine2', 'LeftShoulder', 'RightShoulder'])
    shirt = tors & (R_[:, 2] > zS + .005 + .02 * n1)
    split = (R_[:, 1] > H['Spine1'][1] - .01) & (np.abs(R_[:, 0]) < .03 + .025 * (n2 + 1)) & (R_[:, 2] > H['Spine1'][2] - .04 + .03 * n1)
    shirt &= ~split; shirt &= n1 * .5 + n2 * .5 < 1.
    shell('pants', pants, .006, 800); shell('shirt', shirt, .009, 1000)
    # часы на левом запястье: ремешок кольцом, корпус сверху
    g = Gm['LeftForeArm']; d = g[:3, :3] @ (TL['LeftForeArm'] - H['LeftForeArm']); d /= np.linalg.norm(d); c = app(g, TL['LeftForeArm']) - d * .04
    near = (dmn == 'LeftForeArm') | (dmn == 'LeftHand'); q = PB[near] - c; al = q @ d; sl = np.abs(al) < .012
    rad = np.median(np.linalg.norm(q[sl] - np.outer(al[sl], d), axis=1)) + .002
    upr = np.array((0, 0, 1.)) - (np.array((0, 0, 1.)) @ (TL['LeftForeArm'] - H['LeftForeArm'])) * (TL['LeftForeArm'] - H['LeftForeArm']) / np.linalg.norm(TL['LeftForeArm'] - H['LeftForeArm']) ** 2
    up = g[:3, :3] @ upr; up /= np.linalg.norm(up); sd = np.cross(d, up)
    vs, fs, NS = [], [], 18
    for ri, (rr, ww) in enumerate(((rad, -.009), (rad + .004, -.009), (rad + .004, .009), (rad, .009))):
        for j in range(NS): a_ = 2 * math.pi * j / NS; vs.append(c + d * ww + rr * (math.cos(a_) * up + math.sin(a_) * sd))
    for ri in range(4):
        for j in range(NS): fs.append((ri * NS + j, ri * NS + (j + 1) % NS, ((ri + 1) % 4) * NS + (j + 1) % NS, ((ri + 1) % 4) * NS + j))
    band = mesh('watch-band', vs, fs)
    cc = c + up * (rad + .004); vs, fs = [], []
    for hh in (0., .007):
        for j in range(16): a_ = 2 * math.pi * j / 16; vs.append(cc + up * hh + .015 * (math.cos(a_) * d + math.sin(a_) * sd))
    vs += [cc, cc + up * .0075]
    for j in range(16): fs += [(j, (j + 1) % 16, 16 + (j + 1) % 16, 16 + j), (32, (j + 1) % 16, j), (33, 16 + j, 16 + (j + 1) % 16)]
    case = mesh('watch-case', vs, fs, attrs={'face': [0.] * 16 + [1.] * 16 + [0., 1.]})
    CLOTH += [band, case]


# глаза на зрителя: камеру считаем по габаритам, потом поворачиваем глазные яблоки
for o in OBJ + [TAIL, CLAW]:
    for f in o.data.polygons: f.use_smooth = True
ALL = np.concatenate([coords(o) for o in OBJ + [TAIL, CLAW] + CLOTH]); lo, hi = ALL.min(0), ALL.max(0); C0 = (lo + hi) / 2
VF = 2 * math.atan(18 / 50)
def cam_loc(az, el=6):
    a, e = math.radians(az), math.radians(el); dirv = np.array((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    ext = hi - lo; wproj = abs(ext[0] * math.cos(a)) + abs(ext[1] * math.sin(a))
    dist = max(ext[2] / (2 * math.tan(VF / 2)), wproj / (2 * math.tan(VF * .8 / 2))) * 1.12 + max(ext[:2]) / 2
    return C0 + dist * dirv
CAM34 = cam_loc(32)
Ee = coords(P['eyes']); eg = Gm['Head'][:3, :3]
for sx in (1, -1):
    m = (app(np.linalg.inv(Gm['Head']), Ee)[:, 0] * sx) > 0; c = Ee[m].mean(0); fw = eg @ np.array((0, -1, 0.))
    tgt = CAM34 - c; R = between(fw, tgt); ang = math.acos(np.clip(fw @ tgt / np.linalg.norm(tgt), -1, 1))
    if ang > math.radians(30): R = rodrigues(np.cross(fw, tgt), math.radians(30))
    Ee[m] = (Ee[m] - c) @ R.T + c
set_coords(P['eyes'], Ee)

# ---------- счёт полигонов ----------
cnt = counts(W); cnt['глаза'] = len(P['eyes'].data.polygons); cnt['зубы и язык'] = len(P['teeth'].data.polygons) + len(P['tongue'].data.polygons)
cnt['хвост и когти'] = len(TAIL.data.polygons) + len(CLAW.data.polygons)
if CLOTH: cnt['одежда'] = sum(len(o.data.polygons) for o in CLOTH)
TOTAL = sum(cnt.values())
for n, v in cnt.items(): print('POLY', n, v, 'бюджет', BUDGET[n], flush=True)
print('POLY всего', TOTAL, 'бюджет', sum(BUDGET.values()) - 4000, '+ хвост и когти до 2000 + одежда до 2000', flush=True)

# ---------- материалы ----------
def nodes(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; return m, t, t.nodes['Principled BSDF']
def at(t, name):
    a = t.nodes.new('ShaderNodeAttribute'); a.attribute_name = name; return a.outputs['Fac']
def mix(t, f, a, b):
    mx = t.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
    if isinstance(f, float): mx.inputs[0].default_value = f
    else: t.links.new(f, mx.inputs[0])
    for i, c in ((6, a), (7, b)):
        if isinstance(c, tuple): mx.inputs[i].default_value = c + (1,)
        else: t.links.new(c, mx.inputs[i])
    return mx.outputs[2]
def ramp(t, src, a, b):
    r = t.nodes.new('ShaderNodeMapRange'); t.links.new(src, r.inputs[0]); r.inputs[1].default_value = a; r.inputs[2].default_value = b; return r.outputs[0]
def skin_mat():
    m, t, p = nodes('skin'); tc = t.nodes.new('ShaderNodeTexCoord').outputs['Object']
    nz = t.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 7; nz.inputs['Detail'].default_value = 6; t.links.new(tc, nz.inputs['Vector'])
    vo = t.nodes.new('ShaderNodeTexVoronoi'); vo.feature = 'DISTANCE_TO_EDGE'; vo.inputs['Scale'].default_value = 16
    dn = t.nodes.new('ShaderNodeTexNoise'); dn.inputs['Scale'].default_value = 3; dn.inputs['Detail'].default_value = 3
    t.links.new(tc, dn.inputs['Vector']); vm = t.nodes.new('ShaderNodeVectorMath'); vm.operation = 'ADD'; t.links.new(tc, vm.inputs[0]); t.links.new(dn.outputs['Color'], vm.inputs[1])
    t.links.new(vm.outputs[0], vo.inputs['Vector']); veins = ramp(t, vo.outputs['Distance'], .012, 0.)                # вены: тонкие линии по краям ячеек
    c = mix(t, nz.outputs['Fac'], (.2, .15, .14), (.11, .085, .08))                                  # бледная серо-лиловая мёртвая кожа, пятна
    c = mix(t, veins, c, (.1, .075, .1))
    c = mix(t, at(t, 'blood'), c, (.07, .012, .008))                                                 # запёкшаяся кровь у пасти
    t.links.new(c, p.inputs['Base Color']); p.inputs['Roughness'].default_value = .55
    p.inputs['Subsurface Weight'].default_value = .08; p.inputs['Subsurface Radius'].default_value = (.5, .15, .1); p.inputs['Subsurface Scale'].default_value = .01
    b = t.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value = .35; b.inputs['Distance'].default_value = .002
    n2 = t.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 120; n2.inputs['Detail'].default_value = 6; t.links.new(tc, n2.inputs['Vector'])
    hsum = t.nodes.new('ShaderNodeMath'); hsum.operation = 'ADD'; t.links.new(n2.outputs['Fac'], hsum.inputs[0]); t.links.new(veins, hsum.inputs[1])
    t.links.new(hsum.outputs[0], b.inputs['Height']); t.links.new(b.outputs[0], p.inputs['Normal'])
    return m
SKIN = skin_mat()
for o in (body, TAIL): o.data.materials.clear(); o.data.materials.append(SKIN)
def bloody(m, base, rough, scale):
    t = m.node_tree; p = t.nodes['Principled BSDF']; tc = t.nodes.new('ShaderNodeTexCoord').outputs['Object']
    nz = t.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale; nz.inputs['Detail'].default_value = 5; t.links.new(tc, nz.inputs['Vector'])
    c = mix(t, ramp(t, nz.outputs['Fac'], .45, .62), base, (.09, .015, .01))                        # пятна запёкшейся крови
    t.links.new(c, p.inputs['Base Color']); p.inputs['Roughness'].default_value = rough; return t, p
m, t, p = nodes('teeth'); bloody(m, (.6, .5, .32), .4, 45); P['teeth'].data.materials.clear(); P['teeth'].data.materials.append(m)
m, t, p = nodes('tongue'); p.inputs['Base Color'].default_value = (.25, .06, .055, 1); p.inputs['Roughness'].default_value = .3
P['tongue'].data.materials.clear(); P['tongue'].data.materials.append(m)
m, t, p = nodes('claw'); t2, p2 = bloody(m, (.25, .19, .11), .35, 30)
cl = mix(t2, ramp(t2, at(t2, 'along'), .4, 1.), p2.inputs['Base Color'].links[0].from_socket, (.04, .025, .015))   # к концу темнее
t2.links.new(cl, p2.inputs['Base Color']); CLAW.data.materials.append(m)
Ee = coords(P['eyes']); ang = np.zeros(len(Ee)); fw = Gm['Head'][:3, :3] @ np.array((0, -1, 0.))
for sx in (1, -1):
    k_ = (app(np.linalg.inv(Gm['Head']), Ee)[:, 0] * sx) > 0; q = Ee[k_]; c = q.mean(0); tgt = CAM34 - c; tgt /= np.linalg.norm(tgt)
    if math.acos(np.clip(fw @ tgt, -1, 1)) > math.radians(30): tgt = rodrigues(np.cross(fw, tgt), math.radians(30)) @ fw
    apex = q[np.argmax((q - c) @ tgt)]; f_ = (apex - c) / np.linalg.norm(apex - c)
    u = (q - c) / np.linalg.norm(q - c, axis=1)[:, None]; ang[k_] = np.arccos(np.clip(u @ f_, -1, 1))
attr(P['eyes'], 'eyeang', ang / math.pi)
EYM, t, p_ = nodes('feral-eye'); rr = t.nodes.new('ShaderNodeValToRGB'); t.links.new(at(t, 'eyeang'), rr.inputs['Fac']); cr = rr.color_ramp
cr.elements[0].position = 0.; cr.elements[0].color = (.005, .004, .003, 1); cr.elements[1].position = .5; cr.elements[1].color = (.4, .08, .05, 1)
for pos, colr in ((.035, (.01, .008, .005)), (.045, (.62, .48, .14)), (.1, (.45, .3, .07)), (.118, (.1, .06, .02)), (.13, (.62, .5, .36)), (.3, (.55, .36, .26))):
    el = cr.elements.new(pos); el.color = colr + (1,)
t.links.new(rr.outputs['Color'], p_.inputs['Base Color']); p_.inputs['Roughness'].default_value = .25; p_.inputs['Coat Weight'].default_value = 1.; p_.inputs['Coat Roughness'].default_value = .02
P['eyes'].data.materials.clear(); P['eyes'].data.materials.append(EYM)

# одежда: выцветшая тёмная ткань штанов, грязная тельняшка (полосы по высоте тела в покое), у рваного края темнее и грязнее
def cloth_mat(name, stripes):
    m, t, p = nodes(name); tc = t.nodes.new('ShaderNodeTexCoord').outputs['Object']
    nz = t.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 9; nz.inputs['Detail'].default_value = 6; t.links.new(tc, nz.inputs['Vector'])
    if stripes:
        mt = t.nodes.new('ShaderNodeMath'); mt.operation = 'MULTIPLY'; t.links.new(at(t, 'rz'), mt.inputs[0]); mt.inputs[1].default_value = 1 / .021
        fr = t.nodes.new('ShaderNodeMath'); fr.operation = 'FRACT'; t.links.new(mt.outputs[0], fr.inputs[0])
        c = mix(t, ramp(t, fr.outputs[0], .5, .56), (.3, .28, .24), (.018, .022, .05))             # серо-белая и тёмно-синяя полосы
    else:
        c = mix(t, nz.outputs['Fac'], (.028, .032, .042), (.05, .05, .055))
    c = mix(t, ramp(t, nz.outputs['Fac'], .5, .75), c, (.06, .045, .03))                            # грязь
    c = mix(t, ramp(t, at(t, 'edge'), .2, .9), c, (.035, .025, .02))                                # рваный край
    c = mix(t, ramp(t, nz.outputs['Fac'], .62, .7), c, (.06, .01, .008))                            # засохшая кровь пятнами
    t.links.new(c, p.inputs['Base Color']); p.inputs['Roughness'].default_value = .92
    p.inputs['Sheen Weight'].default_value = .3
    b = t.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value = .25; b.inputs['Distance'].default_value = .001
    wv = t.nodes.new('ShaderNodeTexNoise'); wv.inputs['Scale'].default_value = 260; t.links.new(tc, wv.inputs['Vector'])
    t.links.new(wv.outputs['Fac'], b.inputs['Height']); t.links.new(b.outputs[0], p.inputs['Normal'])
    return m
if CLOTH:
    for o in CLOTH:
        o.data.materials.clear()
        if o.name.startswith('pants'): o.data.materials.append(cloth_mat('pants', False))
        elif o.name.startswith('shirt'): o.data.materials.append(cloth_mat('shirt', True))
        elif o.name.startswith('watch-band'):
            m, t, p = nodes('strap'); p.inputs['Base Color'].default_value = (.025, .018, .012, 1); p.inputs['Roughness'].default_value = .6; o.data.materials.append(m)
        else:
            m, t, p = nodes('case'); c = mix(t, ramp(t, at(t, 'face'), .9, 1.), (.35, .33, .3), (.3, .27, .2)); t.links.new(c, p.inputs['Base Color'])
            p.inputs['Metallic'].default_value = 1.; p.inputs['Roughness'].default_value = .35; p.inputs['Coat Weight'].default_value = .6; o.data.materials.append(m)

# ---------- съёмка ----------
sc = bpy.context.scene
pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
for dv in pr.devices: dv.use = dv.type == 'OPTIX'
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'GPU'; cy.samples = 160 if MODE == 'full' else 40; cy.use_denoising = True
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.012, .012, .013, 1)
bpy.ops.mesh.primitive_plane_add(size=40); fl = bpy.context.object; fm, t, p = nodes('floor'); p.inputs['Base Color'].default_value = (.012, .012, .013, 1)
p.inputs['Roughness'].default_value = .85; fl.data.materials.append(fm)
def light(loc, e, colr, size):
    d = bpy.data.lights.new('l', 'AREA'); d.energy = e; d.color = colr; d.size = size; o = bpy.data.objects.new('l', d); o.location = loc
    o.rotation_euler = (V(C0) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o)
R0 = max(hi - lo)
light(C0 + R0 * np.array((-.9, -1.1, 1.1)), 50 * R0 ** 2, (1., .82, .64), 1.2)
light(C0 + R0 * np.array((1.1, 1., .7)), 110 * R0 ** 2, (.6, .74, 1.), .9)
light(C0 + R0 * np.array((1., -1.2, .1)), 10 * R0 ** 2, (.8, .85, 1.), 2.)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 50
sc.render.resolution_x, sc.render.resolution_y = 640, 800
r = sc.render; r.use_stamp = True
for a in dir(r):
    if a.startswith('use_stamp_') and a not in ('use_stamp_note', 'use_stamp_labels'): setattr(r, a, False) if isinstance(getattr(r, a), bool) else None
r.use_stamp_note = True; r.stamp_note_text = f"{VAR}. {VA['name']}   {TOTAL} граней"; r.stamp_font_size = 26
def shot(name, loc):
    cam.location = loc; cam.rotation_euler = (V(C0) - V(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, name + '.png'); bpy.ops.render.render(write_still=True); print('SHOT', name, flush=True)
shot(f'v{VAR}-34', CAM34); shot(f'v{VAR}-side', cam_loc(90, 3))
if VA.get('cloth'):                                                                                  # выбранный вариант: ещё спина и морда крупно
    shot(f'v{VAR}-back', cam_loc(205, 10))
    FP = PB[(dom == 'стопы') & (PB[:, 0] < 0)].mean(0); a_, e_ = math.radians(55), math.radians(14)              # правая лапа крупно
    C0 = FP; shot(f'v{VAR}-foot', C0 + .42 * np.array((math.sin(a_) * math.cos(e_), -math.cos(a_) * math.cos(e_), math.sin(e_))))
    HC_ = app(Gm['Head'], EYE); a_, e_ = math.radians(32), math.radians(8)
    C0 = HC_ + Gm['Head'][:3, :3] @ MUZ * .25; shot(f'v{VAR}-head', C0 + .62 * np.array((math.sin(a_) * math.cos(e_), -math.cos(a_) * math.cos(e_), math.sin(e_))))
