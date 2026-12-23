# Feeding Dead, морф: голова и шея на утверждение (Blender 4.5, Cycles). Основа: человек MakeHuman по пропорциям Ch36 (mh.py).
#   blender -b --factory-startup -P _src/kiosk/fd_head.py -- ПАПКА [test|full]
# Что сделано с лицом (по описанию автора):
#   челюсти и нос вытянуты вперёд, как морда, нижняя челюсть больше и тяжелее; зубы человеческие, разошлись щелями;
#   кожа не успела за костями: натянута и лопнула поперёк морды, в разрывах мясо, глубже кость; губы вывернуты, углы рта порваны;
#   нос вытянут и лопнул в нескольких местах; лоб превратился в толстую костяную плиту с надбровьем и следами пуль;
#   уши крупные, отведены назад; шея длинная и тонкая, видны мышцы, трахея и позвонки. Мимика: злость (брови вниз, прищур, оскал).
# Пишет в ПАПКУ: fd-front.png, fd-34.png, fd-side.png, fd-face.png и лист fd-sheet.png.
import bpy, sys, os, math
import numpy as np
from mathutils import Vector as V, noise
HERE = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index('-P') + 1]))
OUT, MODE = (sys.argv[sys.argv.index('--') + 1:] + ['test'])[:2]; os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
G = {'__name__': 'mh'}; exec(open(os.path.join(HERE, 'mh.py'), encoding='utf-8').read(), G)
coords, set_coords, normals, attr, smooth = G['coords'], G['set_coords'], G['normals'], G['attr'], G['smooth']

# ---------- человек: форма и злость ----------
T = {'neck-scale-vert-incr': 1., 'measure-neck-height-incr': 1., 'neck-scale-horiz-decr': .35, 'neck-scale-depth-decr': .2,
     'chin-prognathism-incr': 1., 'chin-bones-incr': .7, 'chin-width-incr': .4, 'chin-height-incr': .5,
     'mouth-scale-horiz-incr': .8, 'mouth-trans-forward': 1., 'mouth-upperlip-volume-incr': .7, 'mouth-lowerlip-volume-incr': .7,
     'nose-trans-forward': .8, 'nose-scale-depth-incr': .8, 'nose-hump-incr': .6, 'nose-flaring-incr': .7, 'nose-nostrils-width-incr': .6,
     'forehead-nubian-incr': 1., 'forehead-trans-forward': .6, 'forehead-temple-incr': .5, 'eyebrows-trans-forward': 1., 'eyebrows-angle-down': .6,
     'head-age-incr': .7, 'head-square': .4, 'head-fat-decr': .6}
for s in 'lr':
    T.update({f'{s}-ear-scale-incr': 1., f'{s}-ear-rot-backward': .7, f'{s}-ear-trans-backward': .5, f'{s}-ear-flap-incr': .8,
              f'{s}-ear-shape-pointed': .45, f'{s}-ear-scale-vert-incr': .6, f'{s}-ear-wing-incr': .6, f'{s}-cheek-bones-incr': .8, f'{s}-cheek-volume-decr': .7})
U = {'eyebrows-left-down': 1., 'eyebrows-right-down': 1., 'eye-left-slit': .12, 'eye-right-slit': .12, 'nose-left-elevation': .9, 'nose-right-elevation': .9,
     'mouth-upward-retraction': .9, 'neck-platysma': .8}                      # рот открывает не мимика (она двигает только кожу), а поворот челюсти ниже
body, P, J = G['human'](dict(age=.6, muscle=.6, weight=.15), T, U, ('eyes', 'teeth', 'tongue'))
OBJ = [body] + list(P.values())
k, z0 = G['bake'](OBJ)
J = {n: (v - np.array((0, 0, z0))) * k if not n.endswith('-pts') else (v - np.array((0, 0, z0))) * k for n, v in J.items()}

# ---------- что оставить: голова, шея, верх груди ----------
import bmesh
NB, HD = J['joint-neck'], J['joint-head']
ZCUT = NB[2] - .2
bm_ = bmesh.new(); bm_.from_mesh(body.data); bmesh.ops.delete(bm_, geom=[v for v in bm_.verts if v.co.z < ZCUT], context='VERTS'); bm_.to_mesh(body.data); bm_.free()
md = body.modifiers.new('s', 'SUBSURF'); md.levels = md.render_levels = 2 if MODE == 'full' else 1
bpy.context.view_layer.objects.active = body; body.select_set(True); bpy.ops.object.modifier_apply(modifier='s')

# ---------- ориентиры ----------
E = coords(P['eyes']); EL, ER = E[E[:, 0] > 0].mean(0), E[E[:, 0] < 0].mean(0); EYE = (EL + ER) / 2
LIP = J['lips']; LP = J['lips-pts']; MW = LP[:, 0].max()                                         # рот: центр и полуширина
B = coords(body); mid = np.abs(B[:, 0]) < .006
nose_band = mid & (B[:, 2] > LIP[2] + .012) & (B[:, 2] < EYE[2] - .01); NOSE = B[nose_band][np.argmin(B[nose_band][:, 1])]
BROW = EYE[2] + .028
YP = EYE[1] + .045                                                                               # плоскость, от которой тянется морда (за глазами)
print('LANDMARKS eye', EYE.round(3), 'lip', LIP.round(3), 'nose', NOSE.round(3), 'neck', NB.round(3), 'head', HD.round(3))

# ---------- пасть открыта: нижняя челюсть с зубами и языком поворачивается вокруг шарнира у уха ----------
EAR0 = J['ears']; HINGE = np.array((0., EAR0[1] - .012, EAR0[2] - .022)); JAW = math.radians(24)
def jaw(p, w):
    a = JAW * w; c, s_ = np.cos(a), np.sin(a); q = p - HINGE
    return HINGE + np.stack([q[:, 0], c * q[:, 1] + s_ * q[:, 2], -s_ * q[:, 1] + c * q[:, 2]], 1)   # подбородок уходит вниз и назад
B = coords(body)
CHIN = B[(np.abs(B[:, 0]) < .01) & (B[:, 1] < LIP[1] + .03)][:, 2].min()
w = smooth(LIP[2] + .0012 - B[:, 2], 0, .003)                                                     # нижняя губа и ниже
w *= 1 - smooth(np.abs(B[:, 0]) - MW, 0, .035) * smooth(B[:, 2], LIP[2] - .03, LIP[2] + .002)         # за углами рта щёки тянутся плавно
w *= smooth(HINGE[1] - B[:, 1], .0, .035)                                                         # только впереди шарнира
w *= smooth(B[:, 2], CHIN - .045, CHIN - .005)                                                    # горло почти на месте
set_coords(body, jaw(B, w))
Tt = coords(P['teeth']); zs = np.sort(Tt[:, 2]); gi = np.argmax(np.diff(zs) * (np.abs(zs[:-1] - LIP[2]) < .02)); ZSPLIT = (zs[gi] + zs[gi + 1]) / 2
set_coords(P['teeth'], jaw(Tt, (Tt[:, 2] < ZSPLIT).astype(float))); set_coords(P['tongue'], jaw(coords(P['tongue']), np.ones(len(P['tongue'].data.vertices))))
print('JAW split', round(ZSPLIT, 4), 'lip', round(LIP[2], 4), 'chin', round(CHIN, 4))
REST = {o.name: coords(o) for o in OBJ}

# ---------- 1. морда: всё перед плоскостью YP вытягивается вперёд ----------
LM = .075                                                                                         # на сколько морда выдвинута вперёд
def muzzle(p):
    """морда выдвигается вперёд целиком и чуть увеличивается: зубы не тянутся, а расходятся, клыки уходят вперёд от коренных"""
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    depth = np.clip(YP - y, 0, None)
    my = smooth(depth, .004, .05)                                                                 # впереди всё, назад к ушам меньше
    mz = 1 - smooth(z, NOSE[2] + .004, BROW - .004)                                               # от подбородка до носа целиком, к бровям сходит на нет
    mz *= smooth(z, LIP[2] - .14, LIP[2] - .09)                                                   # шея под челюстью на месте
    mx = 1 - smooth(np.abs(x), .05, .085)
    m = my * mz * mx
    M = np.array((0., LIP[1], LIP[2] - .004))
    d = (p - M) * (.22 * m)[:, None]                                                              # челюсти больше человеческих
    d[:, 1] -= LM * m
    d[:, 2] += np.exp(-((x / .018) ** 2 + ((z - NOSE[2] - .01) / .018) ** 2)) * my * .006          # нос чуть задран
    return d, m
STRAIN = {}
for o in OBJ:
    p = REST[o.name]; d, st = muzzle(p); set_coords(o, p + d); STRAIN[o.name] = st

# ---------- 2. губы вывернуты наружу ----------
B = coords(body); N = normals(body); R = REST[body.name]
lipw = np.exp(-np.min(((R[:, None, :] - LP[None, ::3, :]) ** 2).sum(-1), 1) / .004 ** 2)
B += N * (lipw * .006)[:, None]; B[:, 1] -= lipw * .004; set_coords(body, B)

# ---------- 3. шея: длиннее, тоньше; мышцы, трахея, позвонки ----------
LN = .085                                                                                         # на сколько длиннее шея
ZB, ZT = NB[2] - .02, HD[2] - .015
def neck(p):
    z = p[:, 2]; t = smooth(z, ZB, ZT); out = p.copy(); out[:, 2] += LN * t
    r = np.exp(-((z - (ZB + ZT) / 2) / ((ZT - ZB) * .6)) ** 2) * (z > ZB) * (z < ZT + .02)
    c = np.array((0., NB[1] + .005)); xy = p[:, :2] - c; out[:, :2] = c + xy * (1 - .1 * r)[:, None]
    return out
for o in OBJ: set_coords(o, neck(coords(o)))
B = coords(body); N = normals(body); R = REST[body.name]
EAR = J['ears']; EARS = [np.array((s * abs(EAR[0]) if abs(EAR[0]) > .02 else s * .07, EAR[1] + .012, EAR[2] - .035 + LN)) for s in (1, -1)]
FRONT = B[(np.abs(B[:, 0]) < .006) & (np.abs(B[:, 2] - (ZB + .02)) < .01)][:, 1].min()
NOTCH = np.array((0., FRONT + .01, ZB - .005))
def seg(p, a, b):
    ab = b - a; t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1); return np.linalg.norm(p - (a + t[:, None] * ab), axis=1), t
bump = np.zeros(len(B))
for s, m_ in zip((1, -1), EARS):
    d, t = seg(B, m_, NOTCH + np.array((s * .012, 0, 0))); bump += .014 * np.exp(-(d / .013) ** 2) * np.sin(np.pi * t) ** .5      # грудино-ключично-сосцевидные мышцы
    d, t = seg(B, m_ + np.array((0, .02, -.01)), np.array((s * .085, NB[1] + .03, ZB - .03))); bump += .005 * np.exp(-(d / .013) ** 2)   # трапеция
CH = np.array((0., NOSE[1] + .05, LIP[2] - .05 + LN * .9))
d, t = seg(B, CH + np.array((0, .02, -.02)), NOTCH + np.array((0, .005, .01))); bump += .0045 * np.exp(-(d / .008) ** 2) * (np.cos(t * 60) * .3 + .7)   # трахея в кольцах
back = (B[:, 1] > NB[1] + .02) & (np.abs(B[:, 0]) < .02) & (B[:, 2] > ZB - .04) & (B[:, 2] < ZT + LN)
bump += back * .0045 * np.exp(-(B[:, 0] / .008) ** 2) * np.maximum(0, np.cos((B[:, 2] - ZB) / .024 * 2 * np.pi)) ** 2               # позвонки
inn = (B[:, 2] > ZB) & (B[:, 2] < ZT + LN - .02)
B += N * bump[:, None]; set_coords(body, B)

# ---------- 4. лобная плита и надбровье, следы пуль ----------
B = coords(body); N = normals(body); R = REST[body.name]
zr = R[:, 2]; xr = R[:, 0]
fwd = smooth(-N[:, 1], .0, .45)
lat = 1 - smooth(np.abs(xr), .03, .068)
plate = smooth(zr, BROW - .007, BROW + .001) * (1 - smooth(zr, BROW + .02, BROW + .1)) * lat * fwd        # толще всего над бровями, к макушке сходит на нет
ridge = np.exp(-((zr - BROW - .002) / .008) ** 2) * lat * fwd
lump = np.array([noise.noise(V((a * 40, b * 40, c * 40))) for a, b, c in R]) * .5 + .5
knob = np.array([noise.noise(V((a * 16, b * 16, c * 16))) for a, b, c in R]) * .5 + .5
disp = plate * (.018 + .006 * lump + .01 * smooth(knob, .45, .8)) + ridge * .009
HOLES = [(.028, BROW + .03), (-.018, BROW + .052), (.002, BROW + .014)]
lead = np.zeros(len(B))
for hx, hz in HOLES:
    r = np.hypot(xr - hx, zr - hz)
    disp -= plate * .006 * (1 - (r / .011) ** 2).clip(0); disp += plate * .002 * np.exp(-((r - .012) / .002) ** 2); lead += plate * smooth(.007 - r, 0, .002)   # вмятина, валик, расплющенный свинец
B += N * disp[:, None]; B[:, 2] -= ridge * .004; set_coords(body, B)

# ---------- 5. кожа лопнула: разрывы поперёк растяжения, углы рта, нос ----------
B = coords(body); N = normals(body); R = REST[body.name]; st = STRAIN[body.name]
warp = np.array([noise.noise(V((a * 25, b * 25 + 7, c * 25))) for a, b, c in R])
band = np.abs(((R[:, 1] - YP) * 34 + warp * 1.6) % 1 - .5)                                         # трещины поперёк морды через ~3 см
wid = np.array([noise.noise(V((a * 12 + 3, b * 12, c * 12))) for a, b, c in R]) * .5 + .5
tear = smooth(st, .45, .75) * (1 - smooth(band, .03 + .1 * st * wid, .06 + .12 * st * wid))
corner = np.zeros(len(B))
for s in (1, -1):
    d, t = seg(R, np.array((s * MW, LIP[1] + .004, LIP[2])), np.array((s * (MW + .028), LIP[1] + .035, LIP[2] - .006))); corner = np.maximum(corner, np.exp(-(d / .0035) ** 2) * (1 - t * .5))
nose_t = smooth(st, .4, .7) * np.exp(-((R[:, 0] / .02) ** 2)) * (R[:, 2] > NOSE[2] - .01) * (R[:, 2] < BROW)
nose_t *= (np.abs(((R[:, 2] - NOSE[2]) * 70 + warp) % 1 - .5) < .14)
tear = np.clip(np.maximum.reduce([tear, corner, nose_t]), 0, 1)
blot = np.array([noise.noise(V((a * 60, b * 60, c * 60))) for a, b, c in R]) * .5 + .5
tear *= smooth(blot, .2, .45)
bone = smooth(tear, .55, .85) * smooth(N[:, 2], .1, .6) * smooth(st, .5, .8)                       # сверху морды в разрывах кость
rim = smooth(tear, .05, .25) * (1 - smooth(tear, .35, .6))                                        # край кожи у разрыва приподнят
B += N * ((rim * .0008 - tear * .003 - bone * .001) * (1. if MODE == 'full' else .4))[:, None]; set_coords(body, B)
attr(body, 'tear', tear); attr(body, 'bone', bone); attr(body, 'plate', plate); attr(body, 'lead', lead); attr(body, 'strain', st)
for o in OBJ:
    for f in o.data.polygons: f.use_smooth = True

# ---------- материалы ----------
def nodes(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; return m, t, t.nodes['Principled BSDF']
def at(t, name):
    a = t.nodes.new('ShaderNodeAttribute'); a.attribute_name = name; return a.outputs['Fac']
def mix(t, f, a, b):
    mx = t.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
    t.links.new(f, mx.inputs[0])
    for i, c in ((6, a), (7, b)):
        if isinstance(c, tuple): mx.inputs[i].default_value = c + (1,)
        else: t.links.new(c, mx.inputs[i])
    return mx.outputs[2]
def fmix(t, f, a, b):
    mx = t.nodes.new('ShaderNodeMix'); mx.data_type = 'FLOAT'; t.links.new(f, mx.inputs[0])
    for i, c in ((2, a), (3, b)):
        if isinstance(c, float): mx.inputs[i].default_value = c
        else: t.links.new(c, mx.inputs[i])
    return mx.outputs[0]
def skin():
    m, t, p = nodes('deadskin')
    img = t.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(os.path.join(G['ASSETS'], 'skins', 'old_caucasian_male', 'old_lightskinned_male_diffuse.png'))
    hsv = t.nodes.new('ShaderNodeHueSaturation'); hsv.inputs['Saturation'].default_value = .22; hsv.inputs['Value'].default_value = .36; t.links.new(img.outputs[0], hsv.inputs['Color'])
    tc = t.nodes.new('ShaderNodeTexCoord'); nz = t.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 30; nz.inputs['Detail'].default_value = 8; t.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    c = mix(t, nz.outputs['Fac'], hsv.outputs[0], (.05, .055, .045))                                # мёртвая серо-зелёная кожа, пятна
    c = mix(t, at(t, 'strain'), c, (.3, .25, .21))                                                   # натянутая кожа светлее и блестит
    c = mix(t, at(t, 'plate'), c, (.27, .23, .18))                                                   # плита: кость под тонкой кожей
    flesh = mix(t, nz.outputs['Fac'], (.2, .02, .015), (.4, .06, .04))
    c = mix(t, at(t, 'tear'), c, flesh)
    c = mix(t, at(t, 'bone'), c, (.62, .56, .44))
    c = mix(t, at(t, 'lead'), c, (.09, .09, .1))
    bf = t.nodes.new('ShaderNodeNewGeometry'); c = mix(t, bf.outputs['Backfacing'], c, (.03, .004, .003))   # изнутри пасти темно
    t.links.new(c, p.inputs['Base Color'])
    r = fmix(t, at(t, 'strain'), .55, .3); r = fmix(t, at(t, 'tear'), r, .18); t.links.new(r, p.inputs['Roughness'])
    p.inputs['Subsurface Weight'].default_value = .08; p.inputs['Subsurface Radius'].default_value = (.5, .15, .1); p.inputs['Subsurface Scale'].default_value = .01
    b = t.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value = .35; b.inputs['Distance'].default_value = .002
    n2 = t.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 160; n2.inputs['Detail'].default_value = 6; t.links.new(tc.outputs['Object'], n2.inputs['Vector'])
    t.links.new(n2.outputs['Fac'], b.inputs['Height']); t.links.new(b.outputs[0], p.inputs['Normal'])
    return m
SK = skin(); body.data.materials.clear(); body.data.materials.append(SK)
def tinted(o, mult, rough=None, emit=None):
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
                if rough is not None: n.inputs['Roughness'].default_value = rough
tinted(P['teeth'], (.85, .72, .5), .35); tinted(P['tongue'], (.55, .3, .3), .3)
EYM, t, p_ = nodes('eye'); tc = t.nodes.new('ShaderNodeTexCoord'); ew = t.nodes.new('ShaderNodeSeparateXYZ'); t.links.new(tc.outputs['UV'], ew.inputs[0])
# глаз мутный, жёлтый, со злым маленьким зрачком: радиус от центра радужки по UV
p_.inputs['Base Color'].default_value = (.55, .48, .25, 1); p_.inputs['Roughness'].default_value = .04; p_.inputs['Coat Weight'].default_value = 1.
P['eyes'].data.materials.clear(); P['eyes'].data.materials.append(EYM)

# ---------- съёмка ----------
sc = bpy.context.scene
pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
for dv in pr.devices: dv.use = dv.type == 'OPTIX'
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'GPU'; cy.samples = 256 if MODE == 'full' else 64; cy.use_denoising = True
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.012, .012, .013, 1)
H = coords(body); top = H[:, 2].max(); C0 = np.array((0., NOSE[1] + .05, (top + ZB) / 2 - .02))
def light(kind, loc, e, col, size):
    d = bpy.data.lights.new('l', kind); d.energy = e; d.color = col; d.size = size; o = bpy.data.objects.new('l', d); o.location = loc
    o.rotation_euler = (V(C0) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o)
light('AREA', C0 + np.array((.7, -.9, .55)), 40, (1., .78, .56), .5)                              # тёплый ключевой спереди сверху
light('AREA', C0 + np.array((-.8, .7, .4)), 90, (.6, .75, 1.), .4)                                 # холодный контровой сзади
light('AREA', C0 + np.array((-.6, -1., -.1)), 6, (.8, .85, 1.), 1.)                                # слабая заливка
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam
sc.render.resolution_x, sc.render.resolution_y = 800, 1000
def shot(name, az, el, dist, lens, aim=None):
    aim = C0 if aim is None else aim; a, e = math.radians(az), math.radians(el)
    loc = aim + dist * np.array((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = loc; cam.data.lens = lens; cam.rotation_euler = (V(aim) - V(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, name + '.png'); bpy.ops.render.render(write_still=True); print('SHOT', name, flush=True)
shot('fd-front', 0, 4, 1.05, 60); shot('fd-34', 38, 8, 1.05, 60); shot('fd-side', 90, 2, 1.05, 60)
shot('fd-face', 22, 6, .55, 70, np.array((0., NOSE[1] - .02, NOSE[2] + LN - .005)))
ims = [bpy.data.images.load(os.path.join(OUT, n + '.png')) for n in ('fd-front', 'fd-34', 'fd-side', 'fd-face')]
w, h = ims[0].size; sheet = np.zeros((h * 2, w * 2, 4), np.float32)
for i, im in enumerate(ims):
    a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(h, w, 4); r, c = 1 - i // 2, i % 2; sheet[r * h:(r + 1) * h, c * w:(c + 1) * w] = a
s = bpy.data.images.new('sheet', w * 2, h * 2); s.pixels.foreach_set(sheet.ravel()); s.filepath_raw = os.path.join(OUT, 'fd-sheet.png'); s.file_format = 'PNG'; s.save(); print('SHEET', s.filepath_raw)
