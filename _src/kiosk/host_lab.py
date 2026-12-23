# Живая сцена статьи Drain Hosts: носитель стоит в камере шлюза, мы смотрим на него через поднятый затвор (Blender 4.5, Cycles).
#   blender -b --factory-startup -P _src/kiosk/host_lab.py -- [test|full]
# Тело берётся из host.py (split: тело, голова, черви отдельно). Пишет в ZombieNotes/images/lab/sewer/ файлы для ZombieNotes/hostlab.js:
#   room.webp    шлюз и тело без головы и червей (голова и черви есть только в отражении и тенях)
#   wet.webp     где вода: там рябь
#   head.webp    голова в 9 x 5 поворотах, с прозрачностью; depth.webp: её глубина (z = v - 0.5 + C.z)
#   worms.webp   пучок червей на плече, 16 кадров шевеления, с прозрачностью
#   lab.json     числа сцены для hostlab.js
# и ZombieNotes/images/drain-hosts.webp: обычная картинка, если сцена не запустилась.
# Числа сцены (ячейки, шея, лампа) пишет в lab.json рядом, hostlab.js читает их оттуда. Координаты hostlab.js: x вправо, y вверх, z к камере (Blender: x, z, -y).
import bpy, sys, math, os, json
import numpy as np
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index('-P') + 1]))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, 'ZombieNotes', 'images', 'lab', 'sewer'); os.makedirs(OUT, exist_ok=True)
MODE = (sys.argv[sys.argv.index('--') + 1:] + ['test'])[0] if '--' in sys.argv else 'test'
Hh = {'__name__': 'host', 'HOST_LIB': True}; exec(open(os.path.join(HERE, 'host.py'), encoding='utf-8').read(), Hh)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; PI = math.pi
import tempfile; TMP = os.path.join(tempfile.gettempdir(), 'zn-hostlab'); os.makedirs(TMP, exist_ok=True)
FULL = (900, 1200); CAM = np.array((0., 1.1, 3.1)); TAN, SHIFT = .385, -.04        # как в hostlab.js
GRID, STEP, WGRID, WN = (9, 5), (.21, .2), (4, 4), 16
UP = 2                                                                                                   # голова и черви в двойном разрешении: при приближении лицо не мылится
SAMP = dict(base=384, head=160, worm=192) if MODE == 'full' else dict(base=48, head=24, worm=24)

def to_s(b): b = np.asarray(b, np.float64); return np.stack([b[..., 0], b[..., 2], -b[..., 1]], -1)
def to_b(s): s = np.asarray(s, np.float64); return np.stack([s[..., 0], -s[..., 2], s[..., 1]], -1)
def project(s):
    """точка hostlab.js -> пиксель кадра 900 x 1200, y снизу"""
    d = s - CAM; d = d / -d[..., 2:3]
    return np.stack([(d[..., 0] / (TAN * .75) * .5 + .5) * FULL[0], ((d[..., 1] - SHIFT) / TAN * .5 + .5) * FULL[1]], -1)

# ---------- материалы ----------
def tint(m, c, rough=None):
    for n in m.node_tree.nodes:
        if n.type == 'VALTORGB':
            for e in n.color_ramp.elements: e.color = tuple(e.color[i] * c[i] for i in range(3)) + (1,)
    if rough is not None: m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = rough
MM = Hh['materials']()
tint(MM['skin'], (.62, .68, .6), .32); tint(MM['rag'], (.62, .64, .56)); tint(MM['cav'], (.8, .7, .65)); tint(MM['tooth'], (.95, .9, .78)); tint(MM['eye'], (.85, .9, .82), .08)
tint(MM['worm'], (.8, .64, .56), .25); tint(MM['boot'], (.9, .9, .9))

def nodes(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; return m, t, t.nodes['Principled BSDF']
def noise(t, vec, scale, detail=6, stretch=None):
    n = t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail
    if stretch:
        vm = t.nodes.new('ShaderNodeVectorMath'); vm.operation = 'MULTIPLY'; vm.inputs[1].default_value = stretch; t.links.new(vec, vm.inputs[0]); vec = vm.outputs[0]
    t.links.new(vec, n.inputs['Vector']); return n.outputs['Fac']
def ramp(t, fac, a, b, ca, cb):
    r = t.nodes.new('ShaderNodeValToRGB'); e = r.color_ramp.elements; e[0].position, e[1].position = a, b; e[0].color = ca + (1,); e[1].color = cb + (1,); t.links.new(fac, r.inputs[0]); return r.outputs[0]
def mul(t, a, b):
    mx = t.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1; t.links.new(a, mx.inputs[6]); t.links.new(b, mx.inputs[7]); return mx.outputs[2]
def bump(t, p, h, s, d=.02):
    b = t.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value = s; b.inputs['Distance'].default_value = d; t.links.new(h, b.inputs['Height']); t.links.new(b.outputs[0], p.inputs['Normal'])
def brick():
    """мокрый кирпич, к воде зеленеет"""
    m, t, p = nodes('brick'); tc = t.nodes.new('ShaderNodeTexCoord'); br = t.nodes.new('ShaderNodeTexBrick'); t.links.new(tc.outputs['Object'], br.inputs['Vector'])
    for k, v in (('Scale', 1.), ('Mortar Size', .012), ('Brick Width', .25), ('Row Height', .075)): br.inputs[k].default_value = v
    br.inputs['Color1'].default_value = (.1, .072, .05, 1); br.inputs['Color2'].default_value = (.065, .055, .043, 1); br.inputs['Mortar'].default_value = (.025, .027, .022, 1)
    n = noise(t, tc.outputs['Object'], 1.6, 8); dr = noise(t, tc.outputs['Object'], 2., 6, (1, 1, .12))
    c = mul(t, br.outputs['Color'], ramp(t, n, .4, .62, (.2, .26, .2), (1, 1, 1)))
    c = mul(t, c, ramp(t, dr, .45, .7, (1, 1, 1), (.45, .5, .4)))
    t.links.new(c, p.inputs['Base Color'])
    rr = t.nodes.new('ShaderNodeMapRange'); t.links.new(dr, rr.inputs[0]); rr.inputs[3].default_value = .6; rr.inputs[4].default_value = .12; t.links.new(rr.outputs[0], p.inputs['Roughness'])
    bump(t, p, br.outputs['Fac'], .5); return m
def concrete():
    """бетон оголовка шлюза: серый, в потёках, внизу слизь"""
    m, t, p = nodes('concrete'); tc = t.nodes.new('ShaderNodeTexCoord'); o = tc.outputs['Object']
    big = noise(t, o, 2.2, 8); dr = noise(t, o, 3., 6, (1, 1, .1)); f = noise(t, o, 30, 4)
    c = mul(t, ramp(t, big, .3, .75, (.05, .052, .046), (.13, .125, .11)), ramp(t, dr, .4, .72, (1, 1, 1), (.35, .38, .3)))
    t.links.new(c, p.inputs['Base Color'])
    rr = t.nodes.new('ShaderNodeMapRange'); t.links.new(dr, rr.inputs[0]); rr.inputs[3].default_value = .75; rr.inputs[4].default_value = .2; t.links.new(rr.outputs[0], p.inputs['Roughness'])
    bump(t, p, f, .25, .01); return m
def rust(name='rust', k=1.):
    """ржавая сталь затвора: рыжие потёки сверху вниз, мокрая"""
    m, t, p = nodes(name); tc = t.nodes.new('ShaderNodeTexCoord'); o = tc.outputs['Object']
    st = noise(t, o, 4., 8, (1, 1, .15)); sp = noise(t, o, 18., 6); f = noise(t, o, 60, 3)
    c = ramp(t, st, .35, .7, (.03 * k, .022 * k, .016 * k), (.16 * k, .07 * k, .025 * k))
    c = mul(t, c, ramp(t, sp, .3, .7, (.55, .55, .55), (1.1, 1., .95)))
    t.links.new(c, p.inputs['Base Color']); p.inputs['Metallic'].default_value = .35
    rr = t.nodes.new('ShaderNodeMapRange'); t.links.new(st, rr.inputs[0]); rr.inputs[3].default_value = .3; rr.inputs[4].default_value = .8; t.links.new(rr.outputs[0], p.inputs['Roughness'])
    bump(t, p, f, .3, .005); return m
def water():
    m, t, p = nodes('water'); p.inputs['Base Color'].default_value = (.008, .011, .009, 1); p.inputs['Roughness'].default_value = .03; p.inputs['Specular IOR Level'].default_value = .8
    tc = t.nodes.new('ShaderNodeTexCoord'); n = noise(t, tc.outputs['Object'], 3.5, 4)
    w = t.nodes.new('ShaderNodeTexWave'); w.wave_type = 'RINGS'; w.inputs['Scale'].default_value = 1.4; w.inputs['Distortion'].default_value = 2
    a = t.nodes.new('ShaderNodeMath'); a.operation = 'ADD'; t.links.new(n, a.inputs[0]); t.links.new(w.outputs['Fac'], a.inputs[1])
    bump(t, p, a.outputs[0], .08, .01); return m
def plain(name, c, rough=.6, metal=0., emit=None, es=0.):
    m, t, p = nodes(name); p.inputs['Base Color'].default_value = c + (1,); p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal
    if emit: p.inputs['Emission Color'].default_value = emit + (1,); p.inputs['Emission Strength'].default_value = es
    return m
BR, CO, RU, RU2, WA = brick(), concrete(), rust(), rust('rust2', .7), water()
RUB, STEEL = plain('rubber', (.012, .012, .011), .45), plain('steel', (.05, .05, .048), .35, .8)
LAMPC = plain('lampc', (0, 0, 0), .5, emit=(1., .62, .3), es=30.)

# ---------- шлюз ----------
# Камера стоит в подводящем канале. В 2.1 м перед ней бетонный оголовок с проёмом 1 м, по краям стальные пазы,
# сверху висит поднятый затвор, с его кромки капает (капли рисует hostlab.js). За проёмом камера шлюза: кирпичный свод,
# вода, в глубине закрытые ворота. Носитель стоит в воде по колено в 3.2 м от камеры, лицом к нам.
ROOM = []
def link(o, m):
    o.data.materials.clear(); o.data.materials.append(m)
    for f in o.data.polygons: f.use_smooth = True
    ROOM.append(o); return o
def box(a, b, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=tuple((a[i] + b[i]) / 2 for i in range(3))); o = bpy.context.object
    o.scale = tuple(b[i] - a[i] for i in range(3)); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.polygons.foreach_set('use_smooth', [False] * len(o.data.polygons)); o.data.materials.append(m); ROOM.append(o); return o
def cyl(loc, r, depth, rot, m, n=16, fill='NGON'):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=depth, location=loc, rotation=rot, end_fill_type=fill); return link(bpy.context.object, m)
def ball(loc, r, m):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=r, location=loc); return link(bpy.context.object, m)

GY, OPEN, LEAF = -1.0, .4, 1.58            # плоскость оголовка, полуширина проёма, нижняя кромка затвора
box((-3, GY - .3, -1.2), (-OPEN - .06, GY, 3.6), CO); box((OPEN + .06, GY - .3, -1.2), (3, GY, 3.6), CO)   # оголовок
box((-OPEN - .06, GY - .3, 2.62), (OPEN + .06, GY, 3.6), CO)
for s in (-1, 1):                                                                                        # пазы: швеллер
    x = s * (OPEN + .03)
    lo = s * OPEN + (-.06 if s < 0 else .02)
    box((x - .07, GY - .34, -1.2), (x + .07, GY - .3, 2.7), RU); box((lo, GY - .34, -1.2), (lo + .04, GY + .02, 2.7), RU)
    for z in np.arange(-.1, 2.6, .32): ball((x + s * .055, GY - .35, z), .012, STEEL)                    # болты
box((-OPEN, GY - .26, LEAF), (OPEN, GY - .16, 2.62), RU2)                                                # полотно затвора
box((-OPEN, GY - .275, LEAF - .025), (OPEN, GY - .2, LEAF + .01), RUB)                                   # резиновая кромка
for z in (LEAF + .07, LEAF + .38, LEAF + .7):
    box((-OPEN, GY - .3, z), (OPEN, GY - .26, z + .06), RU)                                              # рёбра жёсткости
    for x in np.arange(-.44, .45, .11): ball((x, GY - .305, z + .03), .009, STEEL)
box((-.16, GY - .31, LEAF + .1), (-.1, GY - .26, 2.62), RU); box((.1, GY - .31, LEAF + .1), (.16, GY - .26, 2.62), RU)     # стойки
# подводящий канал за спиной камеры и камера шлюза
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 1, 0)); o = bpy.context.object; o.scale = (6, 14, 1); link(o, WA)
cyl((0, 1.6, 1.0), 1.55, 5.2, (PI / 2, 0, 0), BR, 64, 'NOTHING')                                                    # свод камеры
for s in (-1, 1):
    box((s * 1.25 - .2, GY, -1.2), (s * 1.25 + .2, 4.2, .35), BR)                                         # бровки вдоль стен
    cyl((s * 1.33, 1.6, 2.05), .07, 5.2, (PI / 2, 0, 0), RU)                                              # труба по стене
    for y in (-.3, .9, 2.1, 3.3): box((s * 1.4 - .03, y, 1.9), (s * 1.4 + .03, y + .06, 2.12), RU)        # хомуты
for y in (-.2, 1.6, 3.4):
    bpy.ops.mesh.primitive_torus_add(major_radius=1.5, minor_radius=.07, location=(0, y, 1.0), rotation=(PI / 2, 0, 0)); link(bpy.context.object, BR)   # рёбра свода
box((-1.6, 3.95, -1.2), (1.6, 4.1, 3.0), RU2)                                                            # нижние ворота шлюза
for x in (-1.05, -.35, .35, 1.05): box((x - .05, 3.85, -1.2), (x + .05, 3.95, 2.6), RU)
for z in (.4, 1.2, 2.0): box((-1.6, 3.82, z), (1.6, 3.95, z + .1), RU)
box((-.012, 3.9, -1.2), (.012, 3.94, 2.6), RUB)                                                          # шов ворот
LAMP = V((-.75, 3.74, 2.05))                                                                             # рабочая лампа в решётке на нижних воротах, слева
ball(LAMP, .05, LAMPC); box((-.84, 3.78, 1.96), (-.66, 3.82, 2.14), STEEL)
for a in range(4): bpy.ops.mesh.primitive_torus_add(major_radius=.07, minor_radius=.004, location=LAMP, rotation=(PI / 2, a * PI / 4, 0)); link(bpy.context.object, STEEL)
HATCH = V((.25, .35, 2.45))                                                                                # люк в своде: оттуда холодный свет

def light(kind, loc, aim, e, col, **k):
    d = bpy.data.lights.new('l', kind); d.energy = e; d.color = col
    for a, v in k.items(): setattr(d, a, v)
    o = bpy.data.objects.new('l', d); o.location = loc; o.rotation_euler = (V(aim) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; o.visible_glossy = kind != 'AREA'; sc.collection.objects.link(o); return o
light('SPOT', HATCH, (0, .1, .9), 300, (.62, .76, .68), spot_size=math.radians(60), spot_blend=.9, shadow_soft_size=.3)      # люк
light('POINT', LAMP + V((0, -.08, 0)), (0, 0, 0), 60, (1., .6, .28), shadow_soft_size=.04)                                    # лампа
light('AREA', (.6, -2.6, 1.3), (0, .1, 1.4), 14, (.55, .66, .62), size=1.2)                                                    # слабый свет из канала за камерой
light('SPOT', (-.5, -2.4, 1.45), (0, .1, 1.35), 40, (.7, .78, .72), spot_size=math.radians(16), spot_blend=.8, shadow_soft_size=.15)   # свет на лицо: только сквозь проём, раму не трогает
light('AREA', (.8, 2.4, 2.0), (0, 0, 1.3), 90, (1., .66, .38), size=.6)                                                      # контровой: лампа у ворот
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.0015, .002, .0017, 1)

# ---------- носитель ----------
P_, pose, WALK = Hh['P_'], Hh['pose'], Hh['WALK']
def stand(bulge=0.):
    p = P_(lean=.03, hunch=.04, neck=.05, hp=-.03, jaw=.3, bulge=bulge, worm=.75, ua=.05, eb=.12, th=.02, kb=.05, ab=0.); p.update(fan=.6, wb=.05, twist=.7, thin=.75, spread=.5, roots=1., nworm=9, wig=.75)
    q = {n: p[n] for n in Hh['LIMB']}; r = dict(q, th=-.03, ua=.02, kb=.07); return pose(p, q, r, WALK)
VOX = .006 if MODE == 'full' else .008
J = stand(); low = min(min(J['to' + s].z, J['an' + s].z - .06) for s in 'LR') - .035
MW = Matrix.Translation((0, .1, -low - .4)) @ Matrix.Rotation(-PI / 2, 4, 'Z')                            # лицом к камере (-Y) в 3.2 м от неё, подошвы на 0.4 м под водой
def placed(parts):
    for o in parts: o.data.transform(MW); o.data.update()
    return parts
def drop(o):
    me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
PARTS = Hh['host'](J, MM, VOX, fine=True, split=True); BODY, HEAD = placed(PARTS['body']), placed(PARTS['head']); WORMS = [placed(PARTS['worm'])]
for k in range(1, WN if MODE != 'look' else 1):
    pk = Hh['host'](stand(k / (2 * WN)), MM, VOX, fine=True, split=True)
    for o in pk['body'] + pk['head']: drop(o)
    WORMS.append(placed(pk['worm']))
Nw, Hw = MW @ J['N'], MW @ J['H']
C = to_s(Nw); Y0, Y1 = Nw.z - .03, Nw.z + .03                                                         # шея: ниже Y0 не вращается, выше Y1 вращается целиком
HEAD0 = [np.array([v.co[:] for v in o.data.vertices]) for o in HEAD]

def rmat(yaw, pitch, roll=0.):
    cy, sy, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(-pitch), math.sin(-pitch), math.cos(roll), math.sin(roll)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]); rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]]); rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return ry @ rx @ rz
def head_at(yaw, pitch, apply=True):
    """голова повёрнута так же, как её поворачивает hostlab.js: шея плавно переходит от тела к голове"""
    M = rmat(yaw, pitch); out = []
    for o, b0 in zip(HEAD, HEAD0):
        s = to_s(b0); k = np.clip((s[:, 1] - Y0) / (Y1 - Y0), 0, 1); k = k * k * (3 - 2 * k)
        s2 = s + ((C + (s - C) @ M.T) - s) * k[:, None]; b = to_b(s2); out.append(b)
        if apply: o.data.vertices.foreach_set('co', b.astype(np.float32).ravel()); o.data.update()
    return out
def rect(pts, m=5):
    px = project(to_s(np.concatenate(pts))); x0, y0 = np.floor(px.min(0) - m).astype(int); x1, y1 = np.ceil(px.max(0) + m).astype(int)
    w, h = x1 - x0, y1 - y0; w += w % 2; h += h % 2; return [int(x0), int(y0), int(w), int(h)]
corners = [head_at((i - (GRID[0] - 1) / 2) * STEP[0], (j - (GRID[1] - 1) / 2) * STEP[1], False) for i in (0, GRID[0] - 1) for j in (0, GRID[1] - 1)]
CELL = rect([b for c in corners for b in c] + [b for b in HEAD0])
WCELL = rect([np.array([v.co[:] for v in o.data.vertices]) for ws in WORMS for o in ws])

# ---------- съёмка ----------
pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
for dv in pr.devices: dv.use = dv.type == 'OPTIX'
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'GPU'; cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_use_gpu = True; cy.max_bounces = 6
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .35
sc.render.resolution_x, sc.render.resolution_y = FULL; sc.render.resolution_percentage = 100
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.location = tuple(to_b(CAM)); cam.rotation_euler = (PI / 2, 0, 0); cd = cam.data; cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 24; cd.lens = 12 / TAN; cd.shift_y = SHIFT / (2 * TAN)
cd.clip_start = .05
DEPTH = plain('depth', (0, 0, 0)); t = DEPTH.node_tree; cdn = t.nodes.new('ShaderNodeCameraData'); mth = t.nodes.new('ShaderNodeMath'); mth.operation = 'SUBTRACT'
mth.inputs[0].default_value = CAM[2] - C[2] + .5; t.links.new(cdn.outputs['View Z Depth'], mth.inputs[1]); em = t.nodes.new('ShaderNodeEmission'); t.links.new(mth.outputs[0], em.inputs['Strength'])
t.links.new(em.outputs[0], t.nodes['Material Output'].inputs['Surface'])                                # z (hostlab.js) - C.z + 0.5

def show(room=True, body='cam', head='off', worm=-1, water_hold=False):
    """cam: видно камере; shade: только в тенях и отражениях; hold: вырезает дырку; off: нет"""
    def vis(o, how):
        o.hide_render = how == 'off'; o.visible_camera = how in ('cam', 'hold'); o.is_holdout = how == 'hold'
    for o in ROOM: vis(o, 'cam' if room else 'shade')
    WA_O = [o for o in ROOM if o.data.materials and o.data.materials[0] == WA]
    for o in WA_O: vis(o, 'hold' if water_hold else ('cam' if room else 'shade'))
    for o in BODY: vis(o, body)
    for o in HEAD: vis(o, head)
    for k, ws in enumerate(WORMS):
        for o in ws: vis(o, 'cam' if k == worm else ('shade' if k == 0 and worm < 0 else 'off'))
def shot(name, samples, border=None, exr=False, denoise=True, transparent=True):
    r = sc.render; r.film_transparent = transparent; cy.samples = samples; cy.use_denoising = denoise; k = UP if border else 1; r.resolution_percentage = 100 * k
    if border:
        x0, y0, w, h = border; r.use_border = True; r.use_crop_to_border = True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0 / FULL[0], (x0 + w) / FULL[0], y0 / FULL[1], (y0 + h) / FULL[1]
    else: r.use_border = False
    f = r.image_settings; f.file_format = 'OPEN_EXR' if exr else 'PNG'; f.color_mode = 'RGBA'; f.color_depth = '32' if exr else '16'
    path = os.path.join(TMP, name + ('.exr' if exr else '.png')); r.filepath = path; bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path); im.colorspace_settings.name = 'Non-Color'; w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
    a = a.reshape(h, w, 4)[::-1]
    if border:                                                                                          # подгоняем под ячейку пиксель в пиксель
        bw, bh = border[2] * k, border[3] * k; o = np.zeros((bh, bw, 4), np.float32); hh, ww = min(h, bh), min(w, bw); o[:hh, :ww] = a[:hh, :ww]; a = o
        if (h, w) != (bh, bw): print('CROP', name, w, h, bw, bh)
    print('SHOT', name, flush=True); return a                                                           # сверху вниз, прозрачность не умножена
def save(a, name, q=88, path=None):
    h, w = a.shape[:2]; o = np.ones((h, w, 4), np.float32)
    if a.ndim == 2: o[..., :3] = a[..., None]
    else: o[..., :a.shape[2]] = a
    alpha = a.ndim == 3 and a.shape[2] == 4
    i = bpy.data.images.new(name, w, h, alpha=alpha); i.colorspace_settings.name = 'Non-Color'; i.pixels.foreach_set(np.clip(o[::-1], 0, 1).ravel())
    p = path or os.path.join(OUT, name + '.webp'); i.file_format = 'WEBP'; i.save(filepath=p, quality=q); bpy.data.images.remove(i)
    print('FILE', os.path.relpath(p, ROOT), w, h, os.path.getsize(p) // 1024, 'KB', flush=True)

if MODE == 'look':                                                                                      # проба: один кадр целиком, ничего не пишет
    show(room=True, body='cam', head='cam', worm=0); a = shot('look', 64, transparent=False); save(a[..., :3], 'look', 90, os.path.join(TMP, 'look.webp'))
    print('LOOKFILE', os.path.join(TMP, 'look.png')); print('LAB', json.dumps(dict(CELL=CELL, WCELL=WCELL))); sys.exit()
head_at(0, 0)
show(room=True, body='cam', head='shade'); room = shot('room', SAMP['base'], transparent=False)
show(room=True, body='cam', head='cam', worm=-1, water_hold=True); wet = 1 - shot('wet', 1, denoise=False)[..., 3]
cw, ch = CELL[2] * UP, CELL[3] * UP; head = np.zeros((ch * GRID[1], cw * GRID[0], 4), np.float32); dep = np.zeros((ch * GRID[1], cw * GRID[0]), np.float32)
show(room=False, body='hold', head='cam')
for j in range(GRID[1]):
    for i in range(GRID[0]):
        head_at((i - (GRID[0] - 1) / 2) * STEP[0], (j - (GRID[1] - 1) / 2) * STEP[1])
        head[j * ch:(j + 1) * ch, i * cw:(i + 1) * cw] = shot(f'h{i}{j}', SAMP['head'], CELL)
        bpy.context.view_layer.material_override = DEPTH; f = cy.filter_width; cy.filter_width = .01
        d = shot(f'd{i}{j}', 1, CELL, exr=True, denoise=False); bpy.context.view_layer.material_override = None; cy.filter_width = f
        dep[j * ch:(j + 1) * ch, i * cw:(i + 1) * cw] = np.where(d[..., 3] > .5, d[..., 0], .5)
head_at(0, 0)
ww, wh = WCELL[2] * UP, WCELL[3] * UP; worms = np.zeros((wh * WGRID[1], ww * WGRID[0], 4), np.float32)
for k in range(WN):
    show(room=False, body='hold', head='shade', worm=k); i, j = k % WGRID[0], k // WGRID[0]
    worms[j * wh:(j + 1) * wh, i * ww:(i + 1) * ww] = shot(f'w{k}', SAMP['worm'], WCELL)
save(room[..., :3], 'room', 90); save(wet, 'wet', 70); save(head, 'head', 88); save(dep, 'depth', 95); save(worms, 'worms', 88)
# обычная картинка: комната, первый кадр червей, голова прямо
post = room[..., :3].copy()
def over(img, cell, r):
    x0, y0, w, h = cell; top = FULL[1] - y0 - h; r = np.concatenate([r[..., :3] * r[..., 3:], r[..., 3:]], -1).reshape(h, UP, w, UP, 4).mean((1, 3))
    post[top:top + h, x0:x0 + w] = r[..., :3] + post[top:top + h, x0:x0 + w] * (1 - r[..., 3:])
over(post, WCELL, worms[:wh, :ww]); c0 = (GRID[0] // 2, GRID[1] // 2); over(post, CELL, head[c0[1] * ch:(c0[1] + 1) * ch, c0[0] * cw:(c0[0] + 1) * cw])
save(post, 'poster', 90, os.path.join(ROOT, 'ZombieNotes', 'images', 'drain-hosts.webp'))
pj = lambda b: [round(float(v), 4) for v in project(to_s(np.array(b[:])))]
LAB = dict(CELL=CELL, GRID=GRID, STEP=STEP, C=[round(float(v), 4) for v in C], Y0=round(Y0, 4), Y1=round(Y1, 4), WCELL=WCELL, WGRID=WGRID, WN=WN,
           HEAD=pj(Hw), LAMP=pj(LAMP), LEAF=pj((0, GY - .2, LEAF - .03)), GUIDE=pj((OPEN, GY - .3, 1.)), WATER=pj((0, -.6, 0)),
           RINGS=[pj(q) + [round(FULL[1] / (2 * TAN * (q[1] - to_b(CAM)[1])), 1)] for q in ((-.42, 1.3, 0), (.5, .15, 0), (.15, 2.6, 0))])          # круги от капель: пиксель, пикселей на метр
open(os.path.join(OUT, 'lab.json'), 'w').write(json.dumps(LAB)); print('LAB', json.dumps(LAB))
