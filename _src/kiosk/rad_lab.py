# Живая сцена статьи Radiation Walkers: облучённый стоит ночью на лётном поле, мы смотрим на него из тёмного ангара
# через щель между створками ворот. За ним военный транспортник с открытой дверью, по трапу сходят другие пассажиры, а в ангаре
# старый телевизор показывает танцевальную передачу: дань уважения Nightmare City, 1980 (Blender 4.5, Cycles).
#   blender -b --factory-startup -P _src/kiosk/rad_lab.py -- [look|test|full]
# Тело берётся из rad_body.py (утверждённая модель). Пишет в ZombieNotes/images/lab/airfield/
# файлы для ZombieNotes/livescene.js:
#   room.webp    поле, самолёт и тело без головы (голова есть только в тенях и отражениях)
#   wet.webp     где лужи: там рябь и круги от мороси
#   head.webp    голова в 9 x 5 поворотах, с прозрачностью; depth.webp: её глубина (z = v - 0.5 + C.z)
#   lab.json     числа сцены: ячейки, шея, свечения, туман, пыль
# и ZombieNotes/images/radiation-walkers.webp: обычная картинка, если сцена не запустилась.
# look: один кадр целиком во временную папку, ничего не пишет. Координаты livescene.js: x вправо, y вверх, z к камере (Blender: x, z, -y).
import bpy, sys, math, os, json
import numpy as np
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index('-P') + 1]))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, 'ZombieNotes', 'images', 'lab', 'airfield'); os.makedirs(OUT, exist_ok=True)
MODE = (sys.argv[sys.argv.index('--') + 1:] + ['test'])[0] if '--' in sys.argv else 'test'
import tempfile; TMP = os.path.join(tempfile.gettempdir(), 'zn-radlab'); os.makedirs(TMP, exist_ok=True)
ARGV = sys.argv; sys.argv = ARGV[:ARGV.index('-P') + 2] + ['--', TMP, 'test']
RB = {'__name__': 'rad_body'}; exec(open(os.path.join(HERE, 'rad_body.py'), encoding='utf-8').read().split('# ---------- съёмка ----------')[0], RB); sys.argv = ARGV   # сам очищает сцену и строит модель
sc = bpy.context.scene; PI = math.pi
FULL = (900, 1200); CAM = np.array((0., 1.1, 3.1)); TAN, SHIFT = .385, -.04        # как в livescene.js
GRID, STEP = (9, 5), (.21, .2)
UP = 2                                                                                                   # голова в двойном разрешении: при приближении лицо не мылится
SAMP = dict(base=512, head=160) if MODE == 'full' else dict(base=64, head=24)

def to_s(b): b = np.asarray(b, np.float64); return np.stack([b[..., 0], b[..., 2], -b[..., 1]], -1)
def to_b(s): s = np.asarray(s, np.float64); return np.stack([s[..., 0], -s[..., 2], s[..., 1]], -1)
def project(s):
    """точка livescene.js -> пиксель кадра 900 x 1200, y снизу"""
    d = s - CAM; d = d / -d[..., 2:3]
    return np.stack([(d[..., 0] / (TAN * .75) * .5 + .5) * FULL[0], ((d[..., 1] - SHIFT) / TAN * .5 + .5) * FULL[1]], -1)

# ---------- материалы ----------
def nodes(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; return m, t, t.nodes['Principled BSDF']
def noise(t, vec, scale, detail=6, stretch=None, dist=0.):
    n = t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail; n.inputs['Distortion'].default_value = dist
    if stretch:
        vm = t.nodes.new('ShaderNodeVectorMath'); vm.operation = 'MULTIPLY'; vm.inputs[1].default_value = stretch; t.links.new(vec, vm.inputs[0]); vec = vm.outputs[0]
    t.links.new(vec, n.inputs['Vector']); return n.outputs['Fac']
def ramp(t, fac, a, b, ca, cb):
    r = t.nodes.new('ShaderNodeValToRGB'); e = r.color_ramp.elements; e[0].position, e[1].position = a, b; e[0].color = ca + (1,); e[1].color = cb + (1,); t.links.new(fac, r.inputs[0]); return r.outputs[0]
def mul(t, a, b):
    mx = t.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1; t.links.new(a, mx.inputs[6]); t.links.new(b, mx.inputs[7]); return mx.outputs[2]
def mix(t, f, a, b):
    mx = t.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; t.links.new(f, mx.inputs[0])
    for i, c in ((6, a), (7, b)):
        if isinstance(c, tuple): mx.inputs[i].default_value = c + (1,)
        else: t.links.new(c, mx.inputs[i])
    return mx.outputs[2]
def mrange(t, f, a, b, lo, hi):
    r = t.nodes.new('ShaderNodeMapRange'); t.links.new(f, r.inputs[0]); r.inputs[1].default_value = a; r.inputs[2].default_value = b; r.inputs[3].default_value = lo; r.inputs[4].default_value = hi; return r.outputs[0]
def bump(t, p, h, s, d=.02):
    b = t.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value = s; b.inputs['Distance'].default_value = d; t.links.new(h, b.inputs['Height']); t.links.new(b.outputs[0], p.inputs['Normal'])
def plain(name, c, rough=.6, metal=0., emit=None, es=0.):
    m, t, p = nodes(name); p.inputs['Base Color'].default_value = c + (1,); p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal
    if emit: p.inputs['Emission Color'].default_value = emit + (1,); p.inputs['Emission Strength'].default_value = es
    return m
def apron():
    """бетон лётного поля: плиты 6 x 6 м со швами, мокрый, в масляных пятнах"""
    m, t, p = nodes('apron'); tc = t.nodes.new('ShaderNodeTexCoord'); o = tc.outputs['Object']
    br = t.nodes.new('ShaderNodeTexBrick'); t.links.new(o, br.inputs['Vector'])
    for k, v in (('Scale', 1.), ('Mortar Size', .05), ('Brick Width', 6.), ('Row Height', 6.), ('Mortar Smooth', .3)): br.inputs[k].default_value = v
    br.offset = 0.; br.squash = 1.
    br.inputs['Color1'].default_value = (.15, .145, .13, 1); br.inputs['Color2'].default_value = (.12, .118, .11, 1); br.inputs['Mortar'].default_value = (.02, .02, .018, 1)
    big = noise(t, o, .35, 8); sm = noise(t, o, 4., 6); oil = noise(t, o, .9, 4, dist=1.5)
    c = mul(t, br.outputs['Color'], ramp(t, big, .3, .7, (.45, .45, .42), (1.1, 1.08, 1.)))
    c = mul(t, c, ramp(t, oil, .55, .72, (1, 1, 1), (.25, .24, .22)))
    t.links.new(c, p.inputs['Base Color'])
    t.links.new(mrange(t, big, .35, .65, .3, .75), p.inputs['Roughness'])                                  # сыро: местами блестит
    bump(t, p, sm, .15, .01); return m
def corrugated(name, k=1.):
    """гофрированная сталь ворот ангара: краска облезла, ржавые потёки"""
    m, t, p = nodes(name); tc = t.nodes.new('ShaderNodeTexCoord'); o = tc.outputs['Object']
    w = t.nodes.new('ShaderNodeTexWave'); w.inputs['Scale'].default_value = 6.; w.wave_profile = 'SIN'; w.bands_direction = 'X'; t.links.new(o, w.inputs['Vector'])
    st = noise(t, o, 3., 8, (1, 1, .12)); sp = noise(t, o, 14., 6)
    c = ramp(t, st, .4, .72, (.05 * k, .058 * k, .05 * k), (.11 * k, .06 * k, .03 * k))
    c = mul(t, c, ramp(t, sp, .3, .7, (.6, .6, .6), (1.1, 1.05, 1.)))
    t.links.new(c, p.inputs['Base Color']); p.inputs['Metallic'].default_value = .4
    t.links.new(mrange(t, st, .3, .8, .35, .75), p.inputs['Roughness'])
    bump(t, p, w.outputs['Fac'], .6, .03); return m
def paint():
    """краска транспортника: тёмная серо-зелёная, панели обшивки, потёки"""
    m, t, p = nodes('paint'); tc = t.nodes.new('ShaderNodeTexCoord'); o = tc.outputs['Object']
    br = t.nodes.new('ShaderNodeTexBrick'); t.links.new(o, br.inputs['Vector'])
    for k, v in (('Scale', 1.), ('Mortar Size', .008), ('Brick Width', 1.6), ('Row Height', .7)): br.inputs[k].default_value = v
    br.inputs['Color1'].default_value = (.06, .068, .058, 1); br.inputs['Color2'].default_value = (.052, .06, .05, 1); br.inputs['Mortar'].default_value = (.02, .022, .02, 1)
    st = noise(t, o, 1.5, 6, (1, 1, .2))
    c = mul(t, br.outputs['Color'], ramp(t, st, .4, .7, (1, 1, 1), (.6, .62, .58)))
    t.links.new(c, p.inputs['Base Color']); p.inputs['Roughness'].default_value = .42; p.inputs['Metallic'].default_value = .15
    bump(t, p, br.outputs['Fac'], .15, .004); return m
def water():
    m, t, p = nodes('water'); p.inputs['Base Color'].default_value = (.01, .01, .01, 1); p.inputs['Roughness'].default_value = .04; p.inputs['Specular IOR Level'].default_value = .8
    tc = t.nodes.new('ShaderNodeTexCoord'); n = noise(t, tc.outputs['Object'], 6., 4)
    bump(t, p, n, .04, .005); return m
def fog():
    m = bpy.data.materials.new('fog'); m.use_nodes = True; t = m.node_tree; t.nodes.remove(t.nodes['Principled BSDF'])
    v = t.nodes.new('ShaderNodeVolumePrincipled'); v.inputs['Density'].default_value = .014; v.inputs['Anisotropy'].default_value = .55; v.inputs['Color'].default_value = (.9, .9, .88, 1)
    t.links.new(v.outputs[0], t.nodes['Material Output'].inputs['Volume']); return m
AP, DOOR, DOOR2, PAINT, WA, FOG = apron(), corrugated('door'), corrugated('door2', .75), paint(), water(), fog()
STEEL, RUB = plain('steel', (.05, .05, .048), .35, .8), plain('rubber', (.012, .012, .011), .5)
YEL, BLK = plain('yellow', (.55, .38, .03), .45), plain('black', (.012, .011, .01), .5)
INNER = plain('inner', (.02, .02, .02), .9, emit=(.78, 1., .82), es=1.5)                                # нутро самолёта: мертвенный люминесцентный свет
TREE = plain('trees', (.004, .004, .004), 1.)
EDGE = plain('edge', (0, 0, 0), .5, emit=(.25, .45, 1.), es=10.); SODIUM = plain('sodium', (0, 0, 0), .5, emit=(1., .55, .2), es=60.)

# ---------- лётное поле ----------
# Камера стоит в тёмном ангаре. В 2.1 м перед ней створки ворот, между ними щель 0.85 м. Снаружи мокрый бетон, лужи,
# в 15 м военный транспортник: открытая дверь светится, к ней трап. Над ним мачта прожектора бьёт в туман, по краю
# рулёжки синие огни. Облучённый выходит к нам на бетон сразу за воротами. Справа внизу, в ангаре, телевизор на ящике.
ROOM = []
def link(o, m):
    o.data.materials.clear(); o.data.materials.append(m)
    for f in o.data.polygons: f.use_smooth = True
    ROOM.append(o); return o
def box(a, b, m, smooth=False):
    bpy.ops.mesh.primitive_cube_add(size=1, location=tuple((a[i] + b[i]) / 2 for i in range(3))); o = bpy.context.object
    o.scale = tuple(b[i] - a[i] for i in range(3)); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.polygons.foreach_set('use_smooth', [smooth] * len(o.data.polygons)); o.data.materials.append(m); ROOM.append(o); return o
def cyl(loc, r, depth, rot, m, n=32, fill='NGON'):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=depth, location=loc, rotation=rot, end_fill_type=fill); return link(bpy.context.object, m)
def ball(loc, r, m, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=r, location=loc); o = bpy.context.object; o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); return link(o, m)
def mesh(name, vs, fs, m):
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.data.materials.append(m); ROOM.append(o); return o

GY, OL, OR = -1.0, -.43, .41                # плоскость ворот, края щели
box((-8, GY - .1, -.1), (OL, GY, 7), DOOR); box((OR, GY - .1, -.1), (8, GY, 7), DOOR2)                  # створки
for x, s in ((OL, -1), (OR, 1)):
    box((x + s * .05, GY - .14, -.1), (x + s * .002, GY + .02, 7), STEEL)                                 # торцевой швеллер створки
    box((x - .004, GY - .1, -.1), (x + .004, GY + .015, 7), RUB)                                          # резиновый уплотнитель
    for z in np.arange(.25, 2.2, .45): ball((x + s * .025, GY - .15, z), .011, STEEL)                    # заклёпки
box((-8, GY - .05, -.04), (8, GY + .05, .01), STEEL)                                                     # рельс ворот
box((-8, -6, -.2), (8, GY, 0), AP)                                                                       # пол ангара
# знак радиационной опасности на правой створке
SX, SZ, SR = OR + .09, 1.32, .065
box((SX - .075, GY - .108, SZ - .075), (SX + .075, GY - .1, SZ + .075), YEL)
def sector(a0):
    vs = [(SX + math.cos(a) * r, GY - .11, SZ + math.sin(a) * r) for r in (.012, SR) for a in np.linspace(a0, a0 + PI / 3, 9)]
    return mesh('tref', vs, [(i, i + 1, i + 10, i + 9) for i in range(8)], BLK)
for k in range(3): sector(PI / 3 + k * 2 * PI / 3)                                                    # три лопасти по 60°
ball((SX, GY - .11, SZ), .009, BLK, (1, .2, 1))
# поле и лужи (лужи отдельно: по ним маска воды)
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 60, 0)); o = bpy.context.object; o.scale = (240, 122, 1); bpy.ops.object.transform_apply(scale=True); link(o, AP)
import mathutils.noise as mn
for k, (x, y, rx, ry) in enumerate(((-.3, -.3, .38, .2), (.5, .75, .45, .22), (-.55, 2.3, 1.1, .45), (.9, 5.5, 1.8, .7), (-1.8, 9., 2.2, .9), (.6, 12.5, 3., 1.1))):
    ring = [(x + math.cos(a) * rx * r, y + math.sin(a) * ry * r, .003) for a in np.linspace(0, 2 * PI, 72, endpoint=False)
            for r in [.75 + .45 * mn.noise(V((math.cos(a) * 1.6 + k * 7, math.sin(a) * 1.6, k)))]]        # рваный край лужи
    mesh('puddle', [(x, y, .003)] + ring, [(0, 1 + i, 1 + (i + 1) % 72) for i in range(72)], WA)
# транспортник: фюзеляж вдоль x, высокое крыло, мотогондолы, обтекатели шасси, дверь и трап
FY, FZ, FR = 26., 3.1, 2.05
cyl((-13, FY, FZ), FR, 28, (0, PI / 2, 0), PAINT, 64)                                                    # нос справа, хвост за кадром слева
ball((1., FY, FZ - .15), FR, PAINT, (2.3, 1, .93))                                                          # нос
GLASS = plain('glass', (.004, .005, .005), .05)
for x0, x1 in ((1.5, 2.4), (2.5, 3.2)): box((x0, FY - 1.45, 3.85), (x1, FY - 1.15, 4.15), GLASS)         # стёкла кабины
for s_ in (-1, 1): cyl((-6.5, FY + s_ * 1.55, 1.35), .7, 7, (0, PI / 2, 0), PAINT, 32)                     # обтекатели шасси
box((-7.2, FY - 18, FZ + 1.75), (-3.6, FY + 18, FZ + 2.05), PAINT)                                       # крыло
for y in (FY - 5.5, FY - 11.):
    cyl((-5.5, y, FZ + 1.2), .62, 3.4, (0, PI / 2, 0), PAINT, 32); cyl((-3.85, y, FZ + 1.2), .5, .1, (0, PI / 2, 0), BLK, 32)   # мотогондола и воздухозаборник
    box((-6.9, y - .12, FZ + 1.4), (-4.5, y + .12, FZ + 1.8), PAINT)                                       # пилон
BEACON = V((-2.6, FY, FZ + FR + .12)); ball(BEACON, .09, plain('beacon', (0, 0, 0), .5, emit=(1., .1, .05), es=25.))     # красный проблесковый маяк
DX, DW, DZ0, DZ1 = -3.3, 1.0, 1.75, 3.65    # дверь: левее облучённого
dy = FY - FR * math.cos(math.asin(((DZ0 + DZ1) / 2 - FZ) / FR)) - .02
box((DX - DW / 2, dy - .05, DZ0), (DX + DW / 2, dy + .4, DZ1), INNER)                                     # проём светится изнутри
box((DX - DW / 2 - .06, dy - .09, DZ1), (DX + DW / 2 + .06, dy - .02, DZ1 + .9), PAINT)                    # створка двери откинута вверх
for i in range(9):                                                                                        # трап к нам
    z = DZ0 - (i + 1) * DZ0 / 9; box((DX - .5, dy - .35 - i * .3, z - .03), (DX + .5, dy - .05 - i * .3, z), STEEL)
for s in (-1, 1):
    x = DX + s * .53; mesh('rail', [(x - .02, dy - .1, DZ0), (x + .02, dy - .1, DZ0), (x + .02, dy - 2.9, .0), (x - .02, dy - 2.9, .0)], [(0, 1, 2, 3)], STEEL)
    cyl((x, dy - 1.5, DZ0 * .5 + .9), .018, 3.3, (math.atan2(2.8, DZ0) - PI, 0, 0), STEEL, 8)            # поручни
LAMPS = []
for y in np.arange(5., 70., 7.):
    for x in (-4.2, 4.6):
        ball((x, y, .25), .07, EDGE); cyl((x, y, .12), .03, .24, (0, 0, 0), STEEL, 8); LAMPS.append((x, y, .25))   # синие огни рулёжки
MAST = V((7.5, 28., 15.))
box((MAST.x - .15, MAST.y - .15, 0), (MAST.x + .15, MAST.y + .15, MAST.z), STEEL)
for x in (-.5, 0, .5): ball((MAST.x + x, MAST.y - .3, MAST.z + .2), .18, SODIUM)
box((-80, 95, 0), (80, 100, 7), TREE)                                                                     # лес за полем
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 40.4, 12)); o = bpy.context.object; o.scale = (120, 79, 24); bpy.ops.object.transform_apply(scale=True)
o.data.materials.append(FOG); FOGO = o                                                                     # туман снаружи: начинается за спиной облучённого

# телевизор на ящике: он всё ещё показывает танцы
def dance():
    """кадр передачи: студия, трое танцуют; каждую секунду livescene.js отражает его по горизонтали, и поза меняется"""
    w, h = 240, 180; y, x = np.mgrid[0:h, 0:w].astype(np.float64); x = (x - w / 2) / h; y = y / h                                 # y снизу вверх, экран 4:3
    im = np.empty((h, w, 3)); im[:] = (.5, .42, .34); im *= (.55 + .6 * np.exp(-((x * 1.3) ** 2 + (y - .75) ** 2) * 3))[..., None]
    im[y < .26] = (.3, .22, .17); im[(y < .26) & (np.abs(y - .2) < .012)] *= 1.5
    for i in range(7): im += np.exp(-((x + .57 - i * .19) ** 2 + (y - .92) ** 2) * 1800)[..., None] * np.array((1., .85, .6))        # ряд ламп
    def limb(a, b, r, c):
        a, b = np.array(a), np.array(b); d = b - a; u = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / (d @ d), 0, 1); im[np.hypot(x - a[0] - u * d[0], y - a[1] - u * d[1]) < r] = c
    for cx, k, suit in ((-.4, .9, (.5, .16, .12)), (.4, .9, (.2, .27, .36)), (0, 1.1, (.75, .66, .5))):
        P = lambda a, b: (cx + a * k, .13 + b * k); sk_ = (.5, .33, .24)
        limb(P(.0, .33), P(-.05, .18), .028 * k, suit); limb(P(-.05, .18), P(-.04, .02), .02 * k, suit)                            # опорная нога
        limb(P(.0, .33), P(.12, .25), .028 * k, suit); limb(P(.12, .25), P(.17, .1), .02 * k, suit)                               # нога в сторону
        limb(P(.0, .34), P(-.03, .52), .043 * k, suit); limb(P(-.05, .54), P(-.16, .6), .016 * k, sk_); limb(P(-.16, .6), P(-.14, .73), .014 * k, sk_)
        limb(P(.01, .54), P(.12, .49), .016 * k, sk_); limb(P(.12, .49), P(.2, .56), .014 * k, sk_); limb(P(-.035, .62), P(-.035, .635), .04 * k, (.12, .07, .05)); limb(P(-.03, .612), P(-.03, .62), .03 * k, sk_)
    for _ in range(3): im = (im + np.roll(im, 1, 0) + np.roll(im, -1, 0) + np.roll(im, 1, 1) + np.roll(im, -1, 1)) / 5             # мыльная картинка старого эфира
    im[:, :, 0] = np.roll(im[:, :, 0], 2, 1); im[:, :, 2] = np.roll(im[:, :, 2], -2, 1)                                             # цвета разъехались
    g_ = im.mean(-1, keepdims=True); im = (g_ + (im - g_) * .6) * (1 - .75 * np.clip(np.hypot(x / .67, (y - .5) / .5) - .55, 0, 1) ** 1.5)[..., None]
    im += np.random.default_rng(4).normal(0, .035, (h, w, 1)); im *= (.8 + .2 * np.cos(y * h * PI * .5))[..., None]; a = np.ones((h, w, 4), np.float32); a[..., :3] = np.clip(im, 0, 1)
    i = bpy.data.images.new('dance', w, h); i.pixels.foreach_set(a.ravel()); i.pack(); return i
TX, TY, TZ = .375, -1.32, .5; SW, SH = .188, .141; SC = (TX - .034, TZ + .1)                              # центр низа корпуса; экран и его центр
WOOD, PLAST, CHROME = plain('wood', (.09, .045, .022), .4), plain('plastic', (.03, .028, .025), .45), plain('chrome', (.5, .48, .44), .25, 1.)
box((TX - .22, TY - .02, 0), (TX + .24, TY + .36, TZ), plain('crate', (.06, .045, .03), .8))
box((TX - .15, TY, TZ), (TX + .15, TY + .24, TZ + .2), WOOD); box((TX - .142, TY - .006, TZ + .01), (TX + .142, TY, TZ + .19), PLAST)
SCR, t, p = nodes('screen'); tx = t.nodes.new('ShaderNodeTexImage'); tx.image = dance(); t.links.new(tx.outputs[0], p.inputs['Emission Color']); p.inputs['Emission Strength'].default_value = 1.6; p.inputs['Base Color'].default_value = (.01, .01, .01, 1); p.inputs['Roughness'].default_value = .15
o = mesh('screen', [(SC[0] + a * SW / 2, TY - .008, SC[1] + b * SH / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(0, 1, 2, 3)], SCR)
uv = o.data.uv_layers.new(); uv.data.foreach_set('uv', (0, 0, 1, 0, 1, 1, 0, 1))
for z in (.155, .11): cyl((TX + .098, TY - .014, TZ + z), .016, .018, (PI / 2, 0, 0), CHROME, 20)         # ручки каналов и громкости
for z in np.arange(.03, .08, .011): box((TX + .078, TY - .009, TZ + z), (TX + .13, TY - .005, TZ + z + .004), BLK)   # динамик
for a in (-.5, .42): cyl((TX - .02 + math.sin(a) * .07, TY + .12, TZ + .2 + math.cos(a) * .07), .0022, .14, (0, a, 0), CHROME, 8)   # усы антенны

def light(kind, loc, aim, e, col, **k):
    d = bpy.data.lights.new('l', kind); d.energy = e; d.color = col
    for a, v in k.items(): setattr(d, a, v)
    o = bpy.data.objects.new('l', d); o.location = loc; o.rotation_euler = (V(aim) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; o.visible_glossy = kind != 'AREA'; sc.collection.objects.link(o); return o
light('SPOT', MAST + V((0, -.4, 0)), (-3, 22, 0), 3e4, (1., .58, .26), spot_size=math.radians(55), spot_blend=.4, shadow_soft_size=.6)   # прожектор на мачте
light('AREA', (DX, dy + 1.2, (DZ0 + DZ1) / 2), (DX, dy - 3, 1.), 300, (.75, 1., .8), size=1.)                                      # свет из двери самолёта
light('SPOT', (2.2, -.4, 2.8), (0, -.35, 1.5), 260, (.95, .62, .32), spot_size=math.radians(25), spot_blend=.7, shadow_soft_size=.25)   # фонарь на углу ангара: контровой справа
light('SPOT', (-.35, -2.5, 1.5), (.1, -.35, 1.5), 190, (.95, .78, .6), spot_size=math.radians(18), spot_blend=.8, shadow_soft_size=.2)   # лицо: дежурная лампа в ангаре за нами
light("AREA", (0, -5, 3.2), (0, -1, 0), 22, (1., .7, .45), size=3)                                                                    # ангар еле освещён изнутри
light('AREA', (-.25, -2.4, .5), (.1, -.2, .5), 5, (1., .72, .48), size=.6)                                                              # ноги: отсвет с пола ангара
light('AREA', (SC[0], TY - .03, SC[1]), (SC[0], TY - 1, SC[1] + .1), .6, (1., .85, .68), size=.16)                                                    # отсвет экрана
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.006, .0045, .004, 1)

# ---------- облучённый: модель из rad_body.py, голова отдельно ----------
AT = V((.1, -.2, 0)); body = RB['body']; Gm, JH = RB['Gm'], RB['H']; joint = lambda n: V(RB['app'](Gm[n], JH[n])) + AT
def place(o, M, flip=False):
    q = o.copy(); q.data = o.data.copy(); q.data.transform(M); sc.collection.objects.link(q)
    if flip: q.data.flip_normals()
    q.data.update(); return q
def crowd(x, y, z, yaw, k=1., flip=False, axe=True):
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, 'Z') @ Matrix.Diagonal((-k if flip else k, k, k, 1))
    for o in RB['OBJ'] + (RB['AXE'] if axe else []): ROOM.append(place(o, M, flip))
step = lambda i: (dy - .2 - i * .3, DZ0 - (i + 1) * DZ0 / 9)                                              # ступень трапа: где и на какой высоте
crowd(DX + .05, *step(0), 10, .97, True, False); crowd(DX - .12, *step(5), -14, 1.03)                   # один в дверях, один на трапе
crowd(-2.35, 20., 0, 14, 1., True); crowd(4.35, 22., 0, -16, 1.02, True)   # двое уже на поле
skull = body.copy(); skull.data = body.data.copy(); sc.collection.objects.link(skull); q_ = RB['coords'](body); up = (q_[:, 2] > 1.25) & (np.abs(q_[:, 0]) < .14)   # голова и кисти: разные куски одной сетки
RB['edit'](body, up); RB['edit'](skull, ~up)
HEAD = [skull] + [RB['P'][n] for n in ('eyes', 'teeth', 'tongue')]; BODY = [body, RB['SUIT'], RB['SHOES']] + RB['AXE']
for o in HEAD + BODY: o.data.transform(Matrix.Translation(AT)); o.data.update()
Nw, Hw = joint('Neck').lerp(joint('Head'), .5), V(RB['HC_']) + AT
sk = RB['coords'](skull); face = sk[(np.abs(sk[:, 0] - Hw.x) < .03) & (sk[:, 1] < Hw.y + .03)]; chin = face[:, 2].min()
C = to_s(Nw); Y1 = chin + .012; Y0 = Y1 - .06                                                         # шея: ниже Y0 не вращается, выше Y1 вращается целиком
print('ШЕЯ', 'сустав шеи', joint('Neck')[:], 'головы', joint('Head')[:], 'подбородок', chin, 'низ сетки', sk[:, 2].min(), 'глаза', Hw[:], flush=True)
HEAD0 = [np.array([v.co[:] for v in o.data.vertices]) for o in HEAD]

def rmat(yaw, pitch, roll=0.):
    cy, sy, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(-pitch), math.sin(-pitch), math.cos(roll), math.sin(roll)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]); rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]]); rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return ry @ rx @ rz
def head_at(yaw, pitch, apply=True):
    """голова повёрнута так же, как её поворачивает livescene.js: шея плавно переходит от тела к голове"""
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

# ---------- съёмка ----------
pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
for dv in pr.devices: dv.use = dv.type == 'OPTIX'
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'GPU'; cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_use_gpu = True; cy.max_bounces = 6
cy.volume_step_rate = 4.; cy.volume_bounces = 0
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .3
sc.render.resolution_x, sc.render.resolution_y = FULL; sc.render.resolution_percentage = 100
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.location = tuple(to_b(CAM)); cam.rotation_euler = (PI / 2, 0, 0); cd = cam.data; cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 24; cd.lens = 12 / TAN; cd.shift_y = SHIFT / (2 * TAN)
cd.clip_start = .05; cd.clip_end = 400
DEPTH = plain('depth', (0, 0, 0)); t = DEPTH.node_tree; cdn = t.nodes.new('ShaderNodeCameraData'); mth = t.nodes.new('ShaderNodeMath'); mth.operation = 'SUBTRACT'
mth.inputs[0].default_value = CAM[2] - C[2] + .5; t.links.new(cdn.outputs['View Z Depth'], mth.inputs[1]); em = t.nodes.new('ShaderNodeEmission'); t.links.new(mth.outputs[0], em.inputs['Strength'])
t.links.new(em.outputs[0], t.nodes['Material Output'].inputs['Surface'])                                # z (livescene.js) - C.z + 0.5

def show(room=True, body='cam', head='off', water_hold=False):
    """cam: видно камере; shade: только в тенях и отражениях; hold: вырезает дырку; off: нет"""
    def vis(o, how):
        o.hide_render = how == 'off'; o.visible_camera = how in ('cam', 'hold'); o.is_holdout = how == 'hold'
    for o in ROOM: vis(o, 'cam' if room else 'shade')
    for o in ROOM:
        if o.data.materials and o.data.materials[0] == WA: vis(o, 'hold' if water_hold else ('cam' if room else 'shade'))
    FOGO.hide_render = not room or water_hold
    for o in BODY: vis(o, body)
    for o in HEAD: vis(o, head)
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
def fill(d, m):
    """фон вокруг головы получает глубину её ближайшего края: иначе при повороте вокруг головы виден полупрозрачный ореол"""
    if m.all() or min(d.shape) < 2: return np.where(m, d, (d * m).sum() / max(m.sum(), 1))
    h, w = d.shape; H2, W2 = (h + 1) // 2, (w + 1) // 2; a, b = np.zeros((H2 * 2, W2 * 2)), np.zeros((H2 * 2, W2 * 2)); a[:h, :w] = d * m; b[:h, :w] = m
    a, b = a.reshape(H2, 2, W2, 2).sum((1, 3)), b.reshape(H2, 2, W2, 2).sum((1, 3)); lo = fill(a / np.maximum(b, 1), b > 0)
    return np.where(m, d, lo.repeat(2, 0).repeat(2, 1)[:h, :w])
def save(a, name, q=88, path=None):
    h, w = a.shape[:2]; o = np.ones((h, w, 4), np.float32)
    if a.ndim == 2: o[..., :3] = a[..., None]
    else: o[..., :a.shape[2]] = a
    alpha = a.ndim == 3 and a.shape[2] == 4
    i = bpy.data.images.new(name, w, h, alpha=alpha); i.colorspace_settings.name = 'Non-Color'; i.pixels.foreach_set(np.clip(o[::-1], 0, 1).ravel())
    p = path or os.path.join(OUT, name + '.webp'); i.file_format = 'WEBP'; i.save(filepath=p, quality=q); bpy.data.images.remove(i)
    print('FILE', os.path.relpath(p, ROOT), w, h, os.path.getsize(p) // 1024, 'KB', flush=True)

pj = lambda b: [round(float(v), 4) for v in project(to_s(np.array(b[:])))]
if MODE == 'look':                                                                                      # проба: один кадр целиком, ничего не пишет
    show(room=True, body='cam', head='cam'); a = shot('look', 96, transparent=False); save(a[..., :3], 'look', 90, os.path.join(TMP, 'look.webp'))
    print('LOOKFILE', os.path.join(TMP, 'look.png')); print('LAB', json.dumps(dict(CELL=CELL, HEAD=pj(Hw), DOOR=pj((DX, dy, (DZ0 + DZ1) / 2))))); sys.exit()
head_at(0, 0)
show(room=True, body='cam', head='shade'); room = shot('room', SAMP['base'], transparent=False)
show(room=True, body='cam', head='cam', water_hold=True); wet = 1 - shot('wet', 1, denoise=False)[..., 3]
cw, ch = CELL[2] * UP, CELL[3] * UP; head = np.zeros((ch * GRID[1], cw * GRID[0], 4), np.float32); dep = np.zeros((ch * GRID[1], cw * GRID[0]), np.float32)
show(room=False, body='hold', head='cam')
for j in range(GRID[1]):
    for i in range(GRID[0]):
        head_at((i - (GRID[0] - 1) / 2) * STEP[0], (j - (GRID[1] - 1) / 2) * STEP[1])
        head[j * ch:(j + 1) * ch, i * cw:(i + 1) * cw] = shot(f'h{i}{j}', SAMP['head'], CELL)
        bpy.context.view_layer.material_override = DEPTH; f = cy.filter_width; cy.filter_width = .01
        d = shot(f'd{i}{j}', 1, CELL, exr=True, denoise=False); bpy.context.view_layer.material_override = None; cy.filter_width = f
        dep[j * ch:(j + 1) * ch, i * cw:(i + 1) * cw] = fill(d[..., 0], d[..., 3] > .5)
head_at(0, 0)
save(room[..., :3], 'room', 90); save(wet, 'wet', 70); save(head, 'head', 88); save(dep, 'depth', 95)
# обычная картинка: поле и голова прямо
post = room[..., :3].copy()
def over(cell, r):
    x0, y0, w, h = cell; top = FULL[1] - y0 - h; r = np.concatenate([r[..., :3] * r[..., 3:], r[..., 3:]], -1).reshape(h, UP, w, UP, 4).mean((1, 3))
    post[top:top + h, x0:x0 + w] = r[..., :3] + post[top:top + h, x0:x0 + w] * (1 - r[..., 3:])
c0 = (GRID[0] // 2, GRID[1] // 2); over(CELL, head[c0[1] * ch:(c0[1] + 1) * ch, c0[0] * cw:(c0[0] + 1) * cw])
save(post, 'poster', 90, os.path.join(ROOT, 'ZombieNotes', 'images', 'radiation-walkers.webp'))
ppm = lambda q: round(FULL[1] / (2 * TAN * (q[1] - to_b(CAM)[1])), 1)
door, mast = pj((DX, dy - .1, (DZ0 + DZ1) / 2)), pj(MAST)
tv = [pj((SC[0] + a * SW / 2, TY - .008, SC[1] + a * SH / 2)) for a in (-1, 1)]
LAB = dict(CELL=CELL, GRID=GRID, STEP=STEP, C=[round(float(v), 4) for v in C], Y0=round(Y0, 4), Y1=round(Y1, 4), WCELL=[0, 0, 2, 2], WGRID=[1, 1], WN=0,
           HEAD=pj(Hw), tv=tv[0] + tv[1], wet=1, ripple=.6, zoom=1.8, spring=[26, 8.], twitch=1.3,
           # свечения: [x, y, спад, r, g, b, сила, вид]: 1 мигает (люминесцентная лампа), 2 вспыхивает (маяк), 0 ровно; огни за телом не светят поверх него
           glows=[door + [5., .75, 1., .8, 1.4, 1], pj(BEACON) + [16., 1., .12, .06, 1.6, 2]] + [pj(q) + [14., .25, .45, 1., .9, 0] for q in LAMPS if 150 < pj(q)[0] < 310 or 590 < pj(q)[0] < 750],
           rings=[pj(q) + [ppm(q), per, sd] for q, per, sd in (((-.3, -.35, 0), 1.7, 0.), ((.5, .7, 0), 2.3, .4), ((-.4, 2.2, 0), 1.9, .7), ((-.9, 2.3, 0), 2.6, .2), ((.7, 5.4, 0), 2.1, .55))],
           fog=[.5, .32, .18, .05], dust=[1., .7, .45, .55])
open(os.path.join(OUT, 'lab.json'), 'w').write(json.dumps(LAB)); print('LAB', json.dumps(LAB))
