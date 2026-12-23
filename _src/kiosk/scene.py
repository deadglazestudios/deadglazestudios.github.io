# Киоск-лаборатория в порту: модель и просчёт света (Blender 4.5, Cycles).
#   blender -b --factory-startup -P _src/kiosk/scene.py -- ПАПКА papers.png [test|full] [port|blocks|sewer]
# Место: port (порт, Cordyceps Infected), blocks (двор девятиэтажек, Feeding Dead, снаружи строит blocks.py) или sewer (коллектор, Drain Hosts, sewer.py). Комната везде одна.
# Единицы: метры. Камера внутри киоска смотрит по +Y на стену с дверью. Числа камеры повторены в kiosk.js.
import bpy, sys, math, random, os
from mathutils import Vector
ARGS = sys.argv[sys.argv.index('--') + 1:]; OUT, PAPERS, MODE, PLACE = (ARGS + ['test', 'port'][len(ARGS) - 2:])[:4]
HERE = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index('-P') + 1]))
random.seed(4)
R = random.uniform

CAM = (0, -1.4, 1.5); HALF_W = 7.4 / 2 / 4.6; W, H = 2560, 1216        # широкий кадр
BOARD = (1.625, 3.16, 1.52); CLOSE_D = 1.5; CLOSE_W = 3.0; CW, CH = 3072, 1944
LAMP = (0.75, 14.5, 3.45)
WALL = 3.2

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
cols = {}
for n in ('in', 'out', 'lampL', 'restL'):
    c = bpy.data.collections.new(n); sc.collection.children.link(c); cols[n] = c
cur = ['in']

# ---------- материалы ----------
def hexc(h):
    return tuple(((int(h[i:i + 2], 16) / 255) ** 2.2) for i in (0, 2, 4)) + (1,)

class N:
    def __init__(s, name):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.b = s.t.nodes['Principled BSDF']
        s.pos = s.new('ShaderNodeNewGeometry').outputs['Position']
    def new(s, t, **k):
        n = s.t.nodes.new(t)
        for a, v in k.items(): setattr(n, a, v)
        return n
    def link(s, a, b): s.t.links.new(a, b)
    def noise(s, scale, detail=8, vec=None, rough=.6, stretch=None):
        n = s.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail; n.inputs['Roughness'].default_value = rough
        v = vec or s.pos
        if stretch:
            m = s.new('ShaderNodeVectorMath', operation='MULTIPLY'); m.inputs[1].default_value = stretch; s.link(v, m.inputs[0]); v = m.outputs[0]
        s.link(v, n.inputs['Vector']); return n.outputs['Fac']
    def ramp(s, f, a, b, ca=(0, 0, 0, 1), cb=(1, 1, 1, 1)):
        r = s.new('ShaderNodeValToRGB'); e = r.color_ramp.elements; e[0].position = a; e[1].position = b; e[0].color = ca; e[1].color = cb
        s.link(f, r.inputs[0]); return r.outputs[0]
    def math(s, op, a, b=0.):
        m = s.new('ShaderNodeMath', operation=op)
        for i, v in enumerate((a, b)):
            if hasattr(v, 'links'): s.link(v, m.inputs[i])
            else: m.inputs[i].default_value = v
        return m.outputs[0]
    def mix(s, f, a, b):
        m = s.new('ShaderNodeMix', data_type='RGBA'); i = m.inputs
        for sock, v in ((i[0], f), (i[6], a), (i[7], b)):
            if hasattr(v, 'links'): s.link(v, sock)
            else: sock.default_value = v
        return m.outputs[2]
    def set(s, name, v):
        if hasattr(v, 'links'): s.link(v, s.b.inputs[name])
        else: s.b.inputs[name].default_value = v
    def bump(s, h, st=.4, d=.01):
        b = s.new('ShaderNodeBump'); b.inputs['Strength'].default_value = st; b.inputs['Distance'].default_value = d; s.link(h, b.inputs['Height']); s.link(b.outputs[0], s.b.inputs['Normal'])
    def aov(s, v):
        a = s.new('ShaderNodeOutputAOV'); a.aov_name = 'wet'; s.link(v, a.inputs['Value'])
    def xyz(s):
        n = s.new('ShaderNodeSeparateXYZ'); s.link(s.pos, n.inputs[0]); return n.outputs

def worn(name, c1, c2, rust=.5, scale=3, rough=(.45, .85), metal=0., bump=.35, c3='5a2a12'):
    """крашеный металл или дерево: краска, грязь потёками, ржавчина"""
    n = N(name); a = n.noise(scale); d = n.noise(2.2, 6, stretch=(3, 3, .35)); f = n.noise(scale * 9)
    c = n.mix(n.ramp(d, .35, .7), hexc(c1), hexc(c2))
    r = n.ramp(n.math('ADD', n.math('MULTIPLY', a, .75), n.math('MULTIPLY', f, .25)), .72 - rust * .42, .78 - rust * .42)
    c = n.mix(r, c, n.mix(f, hexc(c3), hexc('1d100a')))
    n.set('Base Color', c); n.set('Metallic', metal)
    q = n.new('ShaderNodeMapRange'); n.link(r, q.inputs[0]); q.inputs[3].default_value, q.inputs[4].default_value = rough; n.set('Roughness', q.outputs[0])
    n.bump(n.math('ADD', n.math('MULTIPLY', r, .5), f), bump, .006); return n.m

def plain(name, c, rough=.5, metal=0., emit=0., ec=None):
    n = N(name); f = n.noise(14); n.set('Base Color', n.mix(n.ramp(f, .3, .75), hexc(c), tuple(v * .45 for v in hexc(c)[:3]) + (1,)))
    n.set('Roughness', rough); n.set('Metallic', metal)
    if emit: n.set('Emission Color', hexc(ec or c)); n.set('Emission Strength', emit)
    return n.m

def glass_mat(name, dirt=.5, tint='6b5a3c', refl=.9, frost=0.):
    """чистое место прозрачно, грязь ловит свет фонаря, зимой на стекле иней"""
    n = N(name); t = n.t
    tr = n.new('ShaderNodeBsdfTransparent'); tl = n.new('ShaderNodeBsdfTranslucent'); df = n.new('ShaderNodeBsdfDiffuse'); gl = n.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = .06
    tl.inputs[0].default_value = df.inputs[0].default_value = hexc(tint)
    a = n.noise(1.6, 9); drip = n.noise(1.3, 6, stretch=(9, 9, .5)); f = n.noise(40, 3)
    d = n.math('MULTIPLY', n.math('ADD', n.math('MULTIPLY', n.ramp(a, .42, .75), .6), n.math('MULTIPLY', n.ramp(drip, .5, .75), .5)), n.math('ADD', n.math('MULTIPLY', f, .6), .5))
    d = n.math('MULTIPLY', n.math('ADD', d, .03), dirt)
    m0 = n.new('ShaderNodeMixShader'); n.link(df.outputs[0], m0.inputs[1]); n.link(tl.outputs[0], m0.inputs[2])
    m1 = n.new('ShaderNodeMixShader'); n.link(d, m1.inputs[0]); n.link(tr.outputs[0], m1.inputs[1]); n.link(m0.outputs[0], m1.inputs[2])
    if frost:
        fr = n.math('MULTIPLY', n.ramp(n.math('ADD', n.math('MULTIPLY', n.noise(2.4, 10, rough=.7), .75), n.math('MULTIPLY', n.noise(55, 4), .25)), .5, .64), frost)
        ft = n.new('ShaderNodeBsdfTranslucent'); ft.inputs[0].default_value = hexc('c9c7bd'); fd = n.new('ShaderNodeBsdfDiffuse'); fd.inputs[0].default_value = hexc('b9b7ad')
        mf = n.new('ShaderNodeMixShader'); mf.inputs[0].default_value = .5; n.link(ft.outputs[0], mf.inputs[1]); n.link(fd.outputs[0], mf.inputs[2])
        m3 = n.new('ShaderNodeMixShader'); n.link(fr, m3.inputs[0]); n.link(m1.outputs[0], m3.inputs[1]); n.link(mf.outputs[0], m3.inputs[2]); m1 = m3
    lw = n.new('ShaderNodeLayerWeight'); lw.inputs[0].default_value = .25
    m2 = n.new('ShaderNodeMixShader'); n.link(n.math('MULTIPLY', lw.outputs['Fresnel'], refl), m2.inputs[0]); n.link(m1.outputs[0], m2.inputs[1]); n.link(gl.outputs[0], m2.inputs[2])
    out = t.nodes['Material Output']; n.link(m2.outputs[0], out.inputs[0]); return n.m

def wall_mat():
    n = N('wall'); x, y, z = n.xyz()
    cv = n.new('ShaderNodeCombineXYZ'); n.link(n.math('ADD', x, y), cv.inputs[0]); n.link(z, cv.inputs[1])
    br = n.new('ShaderNodeTexBrick', offset=0.); n.link(cv.outputs[0], br.inputs['Vector'])
    for k, v in (('Scale', 1), ('Mortar Size', .004), ('Mortar Smooth', .3), ('Brick Width', .15), ('Row Height', .15), ('Bias', 0)): br.inputs[k].default_value = v
    br.inputs['Color1'].default_value = hexc('a59a7c'); br.inputs['Color2'].default_value = hexc('8c8266'); br.inputs['Mortar'].default_value = hexc('2a2219')
    big = n.noise(1.1, 9); drip = n.noise(1.5, 7, stretch=(5, 5, .3)); f = n.noise(26, 5)
    grime = n.ramp(n.math('ADD', n.math('MULTIPLY', big, .5), n.math('MULTIPLY', drip, .5)), .42, .68)
    tile = n.mix(n.math('MULTIPLY', grime, .85), br.outputs['Color'], hexc('2e2214'))
    peel = n.ramp(n.noise(1.7, 10, rough=.65), .5, .53)                       # облезлая краска поверх штукатурки
    paint = n.mix(grime, hexc('6d6748'), hexc('3a3222')); plaster = n.mix(f, hexc('8d7c5e'), hexc('4c3f2c'))
    up = n.math('GREATER_THAN', z, 1.2)
    c = n.mix(up, tile, n.mix(n.math('MULTIPLY', drip, .7), n.mix(peel, paint, plaster), hexc('1d150d')))
    n.set('Base Color', c); r = n.new('ShaderNodeMapRange'); n.link(n.math('MAXIMUM', up, grime), r.inputs[0]); r.inputs[3].default_value = .22; r.inputs[4].default_value = .85; n.set('Roughness', r.outputs[0])
    h = n.math('ADD', n.math('MULTIPLY', f, .25), n.math('ADD', n.math('MULTIPLY', n.math('MULTIPLY', up, peel), -.6), n.math('MULTIPLY', n.math('MULTIPLY', br.outputs['Fac'], n.math('SUBTRACT', 1, up)), -.8)))
    n.bump(h, .6, .008); return n.m

def ground_mat(inside):
    n = N('floor' if inside else 'quay'); x, y, z = n.xyz()
    a = n.noise(.55 if not inside else .8, 7); f = n.noise(18, 8); m = n.noise(3, 8)
    wet = n.ramp(n.math('ADD', n.math('MULTIPLY', a, .85), n.math('MULTIPLY', m, .15)), .47 if not inside else .52, .56 if not inside else .62)
    if inside:
        ck = n.new('ShaderNodeTexChecker'); ck.inputs['Scale'].default_value = 1 / .3; n.link(n.pos, ck.inputs['Vector'])
        ck.inputs[1].default_value = hexc('85795c'); ck.inputs[2].default_value = hexc('3c2a1c')
        cv = n.new('ShaderNodeVectorMath', operation='MODULO'); cv.inputs[1].default_value = (.3, .3, .3); ad = n.new('ShaderNodeVectorMath'); ad.inputs[1].default_value = (30, 30, 0.1); n.link(n.pos, ad.inputs[0]); n.link(ad.outputs[0], cv.inputs[0])
        s = n.new('ShaderNodeSeparateXYZ'); n.link(cv.outputs[0], s.inputs[0])
        seam = n.math('LESS_THAN', n.math('MINIMUM', s.outputs[0], s.outputs[1]), .006)
        base = n.mix(n.ramp(n.math('ADD', n.math('MULTIPLY', m, .6), n.math('MULTIPLY', f, .4)), .38, .66), ck.outputs[0], hexc('1f160e')); base = n.mix(seam, base, hexc('100b07'))
        h = n.math('SUBTRACT', n.math('MULTIPLY', f, .3), seam)
    else:
        v = n.new('ShaderNodeTexVoronoi', feature='DISTANCE_TO_EDGE'); v.inputs['Scale'].default_value = .55
        w = n.new('ShaderNodeVectorMath'); nn = n.new('ShaderNodeTexNoise'); nn.inputs['Scale'].default_value = 2; n.link(n.pos, nn.inputs['Vector']); n.link(n.pos, w.inputs[0]); n.link(nn.outputs['Color'], w.inputs[1]); n.link(w.outputs[0], v.inputs['Vector'])
        crack = n.math('LESS_THAN', v.outputs[0], .012)
        base = n.mix(f, hexc('5b5243'), hexc('2a241b')); base = n.mix(n.ramp(m, .4, .7), base, hexc('352c20')); base = n.mix(crack, base, hexc('0e0a07'))
        h = n.math('SUBTRACT', f, crack)
    base = n.mix(n.math('MULTIPLY', wet, .72), base, hexc('0b0805'))
    n.set('Base Color', base); r = n.new('ShaderNodeMapRange'); n.link(wet, r.inputs[0]); r.inputs[3].default_value = .55 if not inside else .42; r.inputs[4].default_value = .035; n.set('Roughness', r.outputs[0])
    b = n.new('ShaderNodeBump'); n.link(n.math('MULTIPLY', h, n.math('SUBTRACT', 1, n.math('MULTIPLY', wet, .96))), b.inputs['Height']); b.inputs['Strength'].default_value = .7; b.inputs['Distance'].default_value = .012; n.link(b.outputs[0], n.b.inputs['Normal'])
    n.aov(wet); return n.m

IMG = bpy.data.images.load(PAPERS)
def paper_mat(name, alpha=False, rough=.8, emit=0.):
    n = N(name); t = n.new('ShaderNodeTexImage', image=IMG); g = n.noise(5, 8); c = n.mix(n.math('MULTIPLY', n.ramp(g, .5, .8), .55), t.outputs[0], hexc('4a341c'))
    n.set('Base Color', c); n.set('Roughness', rough)
    if alpha: n.link(n.math('MULTIPLY', t.outputs[1], n.ramp(n.noise(4, 9, rough=.75), .42, .5)), n.b.inputs['Alpha'])
    return n.m

# ---------- геометрия ----------
def link(o, mat=None, smooth=False):
    for c in o.users_collection: c.objects.unlink(o)
    cols[cur[0]].objects.link(o)
    if mat: o.data.materials.clear(); o.data.materials.append(mat)
    if smooth:
        for p in o.data.polygons: p.use_smooth = True
    return o

def box(a, b, mat, bev=.004, rot=None):
    c = [(p + q) / 2 for p, q in zip(a, b)]; bpy.ops.mesh.primitive_cube_add(size=1, location=c); o = bpy.context.object
    o.scale = [max(abs(q - p), 1e-4) for p, q in zip(a, b)]; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if rot: o.rotation_euler = rot
    if bev: m = o.modifiers.new('b', 'BEVEL'); m.width = bev; m.segments = 2
    return link(o, mat)

def cyl(p, q, r, mat, r2=None, v=24):
    p, q = Vector(p), Vector(q); d = q - p
    bpy.ops.mesh.primitive_cone_add(vertices=v, radius1=r, radius2=r if r2 is None else r2, depth=d.length, location=(p + q) / 2); o = bpy.context.object
    o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler(); link(o, mat)
    for f in o.data.polygons: f.use_smooth = len(f.vertices) == 4
    return o

def ball(p, r, mat, s=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=p, segments=24, ring_count=14); o = bpy.context.object; o.scale = s; return link(o, mat, True)

def wire(pts, r, mat, kind='NURBS'):
    cu = bpy.data.curves.new('w', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 2; cu.resolution_u = 12
    s = cu.splines.new('NURBS' if kind == 'NURBS' else 'POLY'); s.points.add(len(pts) - 1)
    for a, p in zip(s.points, pts): a.co = (*p, 1)
    if kind == 'NURBS': s.use_endpoint_u = True; s.order_u = 3
    o = bpy.data.objects.new('w', cu); cols[cur[0]].objects.link(o); cu.materials.append(mat); return o

def sag(a, b, d, r, mat, k=14):
    a, b = Vector(a), Vector(b); return wire([tuple(a.lerp(b, i / k) - Vector((0, 0, d * 4 * (i / k) * (1 - i / k)))) for i in range(k + 1)], r, mat)

def card(px, centre, w, h, mat, rz=0., curl=.01, axis='y'):
    """лист бумаги: px = прямоугольник (x, y, w, h) на papers.png"""
    n = 10; vs, fs, uv = [], [], []
    for j in range(n + 1):
        for i in range(n + 1):
            u, v = i / n, j / n; x, z = (u - .5) * w, (v - .5) * h
            off = -curl * ((2 * u - 1) ** 2 * (.3 + .7 * (1 - v))) ** 1.5 - .002
            x, z = x * math.cos(rz) - z * math.sin(rz), x * math.sin(rz) + z * math.cos(rz)
            vs.append((centre[0] + x, centre[1] + off, centre[2] + z) if axis == 'y' else (centre[0] + off, centre[1] - x, centre[2] + z)); uv.append((u, v))
    for j in range(n):
        for i in range(n): a = j * (n + 1) + i; fs.append((a, a + 1, a + n + 2, a + n + 1))
    me = bpy.data.meshes.new('card'); me.from_pydata(vs, [], fs); l = me.uv_layers.new()
    for p in me.polygons:
        p.use_smooth = True
        for k in p.loop_indices:
            u, v = uv[me.loops[k].vertex_index]; l.data[k].uv = ((px[0] + u * px[2]) / 4096, 1 - (px[1] + (1 - v) * px[3]) / 2048)
    o = bpy.data.objects.new('card', me); cols[cur[0]].objects.link(o); me.materials.append(mat); return o

def liquid(name, c1, c2):
    """мутная жидкость: темнее к краям и кверху, внутри что-то плавает"""
    n = N(name); f = n.noise(16, 6); g = n.noise(38, 4); lw = n.new('ShaderNodeLayerWeight'); lw.inputs[0].default_value = .35
    c = n.mix(n.ramp(n.math('ADD', n.math('MULTIPLY', f, .7), n.math('MULTIPLY', g, .3)), .42, .56), hexc('1c0d05'), n.mix(lw.outputs['Facing'], hexc(c2), hexc(c1)))
    n.set('Base Color', c); n.set('Roughness', .12); n.set('Emission Color', c); n.set('Emission Strength', .07); return n.m

# ---------- набор материалов ----------
M = dict(
    wall=wall_mat(), floor=ground_mat(True), quay=ground_mat(False),
    frame=worn('frame', '6f6a58', '3b352a', .45), dark=worn('dark', '2b2620', '17130f', .4), steel=worn('steel', '77705f', '48402f', .3, metal=.7, rough=(.3, .75)),
    wood=worn('wood', '5a3d22', '2f1e10', .2, 5), glass=glass_mat('glass', .34, '8a744c', .28, .8 if PLACE == 'blocks' else 0), jar=glass_mat('jar', .12, '8a744a', 1.0), black=plain('black', '14110d', .6), rubber=plain('rubber', '100e0c', .9),
    paper=paper_mat('paper'), stencil=paper_mat('stencil', True), white=plain('white', '8e836a', .5), red=plain('red', '7d1c10', .5), string=plain('string', '9c1f12', .8),
    c1=worn('c1', '7a3018', '43180c', .5, 1.2), c2=worn('c2', '8a6a2c', '4a3715', .45, 1.2), c3=worn('c3', '3f4632', '23271b', .5, 1.2), c4=worn('c4', '6a5f4c', '3a3226', .55, 1.2),
    amber=liquid('amber', '8a4208', 'd07a1c'), murk=liquid('murk', '33300f', '7d7428'), fung=plain('fung', '8a6238', .85), skin=plain('spec', 'a08560', .5),
    screen=plain('screen', '120a03', .2, emit=.35, ec='ff9a30'))

def cork():
    n = N('cork'); f = n.noise(70, 4); v = n.noise(22, 8); b = n.noise(2, 6)
    n.set('Base Color', n.mix(n.ramp(b, .4, .75), n.mix(n.ramp(n.math('ADD', n.math('MULTIPLY', f, .5), n.math('MULTIPLY', v, .5)), .32, .72), hexc('4a3220'), hexc('8f6a42')), hexc('3a2412')))
    n.set('Roughness', .95); n.bump(f, .6, .004); return n.m

# ================= ВНУТРИ =================
DOOR = (-1.0, .7, 0, 2.3); WA = (-3.15, -1.35, .95, 2.25); WB = (2.6, 3.9, 1.05, 2.25)
xs = sorted({-4.2, 4.6, *DOOR[:2], *WA[:2], *WB[:2]})
for a, b in zip(xs, xs[1:]):
    hole = next((h for h in (DOOR, WA, WB) if h[0] <= a and b <= h[1]), None)
    for z0, z1 in ([(0, 3)] if not hole else [(0, hole[2]), (hole[3], 3)]):
        if z1 > z0: box((a, WALL, z0), (b, WALL + .16, z1), M['wall'], 0)
box((-4.2, -2.6, -.1), (4.6, WALL + .16, 0), M['floor'], 0)
box((-4.3, -2.6, 0), (-4.2, WALL, 3), M['wall'], 0); box((4.6, -2.6, 0), (4.7, WALL, 3), M['wall'], 0)
box((-4.2, -2.7, 0), (4.6, -2.6, 3), M['wall'], 0); box((-4.2, -2.6, 3), (4.6, WALL + .3, 3.1), M['c4'], 0)
cur[0] = 'in'
def frame(x0, x1, z0, z1, y0, y1, w, mat, sill=True):
    box((x0, y0, z0), (x0 + w, y1, z1), mat); box((x1 - w, y0, z0), (x1, y1, z1), mat); box((x0, y0, z1 - w), (x1, y1, z1), mat)
    if sill: box((x0, y0, z0), (x1, y1, z0 + w), mat)
def leaf(hx, z0, z1, w, side, ang, mullion=None, handle=False, y=WALL + .12):
    """створка на петле в точке hx, распахнута наружу на угол ang"""
    before = set(bpy.data.objects); s = side; f = .055 if handle else .04
    def b(u0, u1, a, c, m, bev=.004): return box((min(s * u0, s * u1), -.02, a), (max(s * u0, s * u1), .02, c), m, bev)
    b(0, f, z0, z1, M['frame']); b(w - f, w, z0, z1, M['frame']); b(0, w, z1 - f, z1, M['frame']); b(0, w, z0, z0 + (.16 if handle else f), M['frame'])
    if mullion: b(0, w, mullion, mullion + .035, M['frame'])
    g = box((min(s * f, s * (w - f)), -.003, z0 + f), (max(s * f, s * (w - f)), .003, z1 - f), M['glass'], 0)
    if handle:
        for yy in (-.05, .05): cyl((s * (w - .09), yy, .85), (s * (w - .09), yy, 1.3), .012, M['steel'])
    e = bpy.data.objects.new('h', None); cols['in'].objects.link(e)
    for o in set(bpy.data.objects) - before - {e}: o.parent = e
    e.location = (hx, y, 0); e.rotation_euler = (0, 0, s * ang); return e
frame(*DOOR, WALL - .02, WALL + .18, .05, M['frame'], False); box((DOOR[0], WALL - .03, 0), (DOOR[1], WALL + .2, .025), M['steel'])
L1 = leaf(DOOR[0] + .05, .03, 2.24, .79, 1, math.radians(79), 1.02, True); L2 = leaf(DOOR[1] - .05, .03, 2.24, .79, -1, math.radians(83), 1.02, True)
frame(*WA, WALL - .02, WALL + .18, .05, M['frame']); frame(*WB, WALL - .02, WALL + .18, .05, M['frame'])
box((WA[0] - .06, WALL - .16, WA[2] - .035), (WA[1] + .06, WALL + .02, WA[2]), M['white']); box((WB[0] - .06, WALL - .16, WB[2] - .035), (WB[1] + .06, WALL + .02, WB[2]), M['white'])
leaf(WA[0] + .05, WA[2] + .05, WA[3] - .05, .84, 1, math.radians(72), 1.85); leaf(WA[1] - .05, WA[2] + .05, WA[3] - .05, .84, -1, math.radians(112), 1.85)
leaf(WB[0] + .05, WB[2] + .05, WB[3] - .05, .6, 1, math.radians(108)); leaf(WB[1] - .05, WB[2] + .05, WB[3] - .05, .6, -1, math.radians(80))
# табличка на двери
t = card((1920, 0, 640, 300), (.4, -.03, 1.56), .3, .14, M['paper'], .06, .004); t.parent = L1
wire([(-.1 + .4, -.03, 1.62), (.4, -.035, 1.72), (.5, -.03, 1.635)], .0015, M['black'], 'P').parent = L1

# вывеска над дверью и доской
fnt = bpy.data.fonts.load('C:/Windows/Fonts/impact.ttf')
def text(s, size, loc, mat, ex=.02, rot=0.):
    c = bpy.data.curves.new('t', 'FONT'); c.body = s; c.font = fnt; c.size = size; c.extrude = ex; c.bevel_depth = .003; c.align_x = 'CENTER'
    o = bpy.data.objects.new('t', c); o.location = loc; o.rotation_euler = (math.pi / 2, rot, 0); cols[cur[0]].objects.link(o); c.materials.append(mat); return o
def letter_mat(k):
    n = N('letter%d' % k); f = n.noise(7, 8); n.set('Base Color', hexc('b98a44')); n.set('Roughness', .5); n.set('Emission Color', hexc('e8983c'))
    n.link(n.math('MULTIPLY', n.ramp(f, .3, .62), [.75, .12][k]), n.b.inputs['Emission Strength']); return n.m
LM = [letter_mat(0), letter_mat(1)]
box((-.95, WALL - .035, 2.42), (2.35, WALL, 2.83), M['dark'], .01)
widths = dict(Z=.19, O=.21, M=.275, B=.21, I=.115, E=.17, N=.215, T=.18, S=.2); word = 'ZOMBIENOTES'; gap = .055
x = .7 - (sum(widths[c] for c in word) + gap * (len(word) - 1)) / 2
for i, c in enumerate(word):
    tl = c == 'T'; text(c, .365, (x + widths[c] / 2, WALL - .062, 2.485 - (.02 if tl else 0)), LM[1 if i in (4,) or tl else 0], .022, .1 if tl else 0); x += widths[c] + gap

# доска расследований
cur[0] = 'in'; bx, by, bz = BOARD; bw, bh = 1.35, 1.05
box((bx - bw / 2, by, bz - bh / 2), (bx + bw / 2, WALL, bz + bh / 2), cork(), 0)
for a, b in (((-bw / 2 - .035, -bh / 2 - .035), (-bw / 2, bh / 2 + .035)), ((bw / 2, -bh / 2 - .035), (bw / 2 + .035, bh / 2 + .035)), ((-bw / 2, bh / 2), (bw / 2, bh / 2 + .035)), ((-bw / 2, -bh / 2 - .035), (bw / 2, -bh / 2))):
    box((bx + a[0], by - .02, bz + a[1]), (bx + b[0], WALL, bz + b[1]), M['wood'])
def pin(x, z): ball((bx + x, by - .022, bz + z), .009, M['red']); cyl((bx + x, by, bz + z), (bx + x, by - .02, bz + z), .0015, M['steel'])
# x, z центра, ширина, высота, поворот: фото 1..4 повторены в kiosk.js
PHOTOS = [(-.5, .04, .255, .355, .035), (-.17, -.03, .255, .355, -.03), (.17, .05, .255, .355, .025), (.5, -.04, .255, .355, -.04)]
card((0, 680, 900, 600), (bx - .33, by - .001, bz + .36), .46, .3, M['paper'], -.02)
card((1890, 680, 520, 640), (bx + .54, by - .001, bz + .345), .25, .3, M['paper'], .05)
card((2440, 680, 560, 300), (bx + .12, by - .004, bz + .375), .28, .15, M['paper'], .05)
card((930, 680, 480, 420), (bx - .46, by - .002, bz - .35), .23, .2, M['paper'], -.05); card((1440, 680, 420, 420), (bx + .13, by - .002, bz - .36), .2, .2, M['paper'], .06)
card((1920, 330, 900, 200), (bx + .47, by - .001, bz - .39), .3, .066, M['paper'], -.02, .0)
for i, (x, z, w, h, r) in enumerate(PHOTOS): card((480 * i, 0, 460, 640), (bx + x, by - .006, bz + z), w, h, M['paper'], r, .014)
pins = [(x - math.sin(r) * h * .46, z + h * .46) for x, z, w, h, r in PHOTOS]; hub = (.12, .318)
for p in pins + [hub, (-.54, .48), (.545, .212), (-.46, -.265), (.13, -.272), (-.2, .3)]: pin(*p)
def thread(a, b): sag((bx + a[0], by - .024, bz + a[1]), (bx + b[0], by - .024, bz + b[1]), .012, .0021, M['string'])
for p in pins: thread(p, hub)
thread(pins[0], (-.2, .3)); thread(pins[3], (.545, .212)); thread((-.46, -.265), (.13, -.272))
# лампа над доской
cyl((bx, WALL, 2.27), (bx, WALL - .46, 2.3), .009, M['steel']); cyl((bx, WALL - .46, 2.34), (bx, WALL - .46, 2.22), .035, M['dark'], .085)

# стол под левым окном
box((-3.6, 2.45, .84), (-1.2, WALL, .88), M['steel'], .006); box((-3.55, 2.55, .08), (-1.25, WALL, .84), M['c3'], .006)
for i in range(4): box((-3.52 + i * .57, 2.535, .14), (-3.52 + i * .57 + .53, 2.56, .78), M['c3'], .008); box((-3.1 + i * .57, 2.52, .6), (-3.08 + i * .57, 2.54, .72), M['steel'])
def jar(x, y, z, r, h, liq, lv=.7, spec=True):
    cyl((x, y, z), (x, y, z + h), r, M['jar']); cyl((x, y, z + .004), (x, y, z + h * lv), r * .93, M[liq]); cyl((x, y, z + h), (x, y, z + h + .018), r * 1.04, M['dark'])
def flask(x, y, z, s, liq):
    cyl((x, y, z), (x, y, z + .13 * s), .065 * s, M['jar'], .018 * s); cyl((x, y, z + .13 * s), (x, y, z + .2 * s), .018 * s, M['jar']); cyl((x, y, z + .003), (x, y, z + .06 * s), .06 * s, M[liq], .04 * s)
for x, y, r, h, l in ((-3.3, 2.95, .07, .2, 'murk'), (-3.1, 3.0, .055, .16, 'amber'), (-2.52, 3.02, .075, .24, 'amber'), (-1.95, 3.0, .06, .18, 'murk'), (-1.5, 2.98, .07, .22, 'amber'), (-1.34, 2.85, .045, .13, 'murk')): jar(x, y, .88, r, h, l)
flask(-2.72, 2.85, .88, 1.15, 'amber'); flask(-2.3, 2.95, .88, .95, 'murk'); flask(-1.72, 2.8, .88, 1.2, 'amber')
for i in range(6): cyl((-2.2 + i * .035, 2.72, .9), (-2.2 + i * .035, 2.72, 1.03), .009, M['jar']); cyl((-2.2 + i * .035, 2.72, .905), (-2.2 + i * .035, 2.72, .94 + .01 * (i % 3)), .0075, M['amber'])
box((-2.24, 2.69, .95), (-1.98, 2.75, .965), M['wood'])
# микроскоп
box((-2.98, 2.68, .88), (-2.82, 2.9, .905), M['black'], .01); cyl((-2.9, 2.87, .9), (-2.9, 2.84, 1.16), .022, M['black']); cyl((-2.9, 2.7, 1.28), (-2.9, 2.79, 1.02), .022, M['black']); box((-2.95, 2.7, .985), (-2.85, 2.84, .995), M['steel'])
# полка-витрина под правым окном, как в ларьке
box((2.5, 2.7, 0), (4.3, WALL, .06), M['dark']); box((2.5, 2.7, .95), (4.3, WALL, .99), M['steel'])
for x in (2.5, 4.27): box((x, 2.7, 0), (x + .03, WALL, .95), M['frame'])
box((2.53, 2.75, .48), (4.27, WALL, .5), M['steel']); box((2.53, 2.705, .06), (4.27, 2.712, .95), M['jar'], 0)
for zz in (.06, .5):
    for i in range(7): jar(2.64 + i * .19 + R(-.02, .02), 2.95 + R(-.07, .07), zz, R(.05, .075), R(.17, .3), random.choice(['amber', 'murk', 'amber']), R(.55, .85))
jar(2.72, 2.95, .99, .07, .22, 'amber'); jar(3.3, 3.0, .99, .06, .16, 'murk')
# мелочи: стул, ящики, трубы, провода
box((-3.9, WALL - .1, 0), (-3.82, WALL - .02, 3), M['steel']); cyl((-1.18, WALL - .05, 0), (-1.18, WALL - .05, 3), .022, M['steel'])
sag((-4.2, WALL - .06, 2.75), (-1.0, WALL - .05, 2.7), .12, .008, M['black']); sag((-1.2, 2.6, 3), (2.9, 2.9, 2.98), .28, .009, M['black']); sag((bx, WALL - .02, 2.28), (2.5, WALL - .02, 2.9), .06, .006, M['black'])
box((.92, 2.75, 0), (1.42, 3.15, .34), M['wood'], .006, (0, 0, .1)); box((1.5, 2.8, 0), (1.95, 3.15, .27), M['c2'], .006, (0, 0, -.12)); box((.98, 2.8, .34), (1.35, 3.1, .6), M['c4'], .006, (0, 0, -.1))
for i in range(9):
    x, y, a = R(-1.6, 1.6), R(.9, 2.9), R(0, 6); o = box((x - .1, y - .14, .002), (x + .1, y + .14, .003), M['white'], 0, (R(-.02, .02), 0, a))

if PLACE == 'port':
    # ================= СНАРУЖИ =================
    cur[0] = 'out'
    box((-90, WALL + .16, -.3), (90, 42, -.03), M['quay'], 0)
    def container(x, y, z, rot, mat, L=6.06, txt=None):
        before = set(bpy.data.objects); Wd, Hh = 2.44, 2.59; vs, fs = [], []
        n = int(L / .07); prof = [(-L / 2 + i * L / n, .035 if i % 4 in (1, 2) else 0) for i in range(n + 1)]
        for sgn in (-1, 1):
            k = len(vs)
            for px, o in prof: vs += [(px, sgn * (Wd / 2 - o), .12), (px, sgn * (Wd / 2 - o), Hh - .1)]
            fs += [(k + 2 * i, k + 2 * i + 2, k + 2 * i + 3, k + 2 * i + 1) for i in range(n)]
        me = bpy.data.meshes.new('c'); me.from_pydata(vs, [], fs); o = bpy.data.objects.new('c', me); cols['out'].objects.link(o); me.materials.append(mat)
        for sx in (-1, 1):
            for sy in (-1, 1): box((sx * L / 2 - .08, sy * Wd / 2 - .06, 0), (sx * L / 2 + .08, sy * Wd / 2 + .06, Hh), mat, .01)
            box((sx * (L / 2 - .04) - .02, -Wd / 2, .1), (sx * (L / 2 - .04) + .02, Wd / 2, Hh), mat, 0)
            for yy in (-.75, -.35, .35, .75): cyl((sx * (L / 2 + .02), yy, .15), (sx * (L / 2 + .02), yy, Hh - .15), .02, M['steel'])
            box((sx * L / 2 - .01, -.01, .1), (sx * L / 2 + .01, .01, Hh - .1), M['black'], 0)
        for sy in (-1, 1):
            for zz in (.06, Hh - .06): box((-L / 2, sy * Wd / 2 - .05, zz - .06), (L / 2, sy * Wd / 2 + .05, zz + .06), mat, .01)
        box((-L / 2, -Wd / 2, Hh - .06), (L / 2, Wd / 2, Hh - .02), mat, 0)
        if txt: card(txt, (0, -Wd / 2 - .02, 1.45), 2.9, .77, M['stencil'], 0, 0)
        e = bpy.data.objects.new('e', None); cols['out'].objects.link(e)
        for ob in set(bpy.data.objects) - before - {e}: ob.parent = e
        e.location = (x, y, z); e.rotation_euler = (0, 0, rot)
    P04, S17 = (0, 1400, 1500, 400), (1600, 1400, 1500, 400)
    container(-7.2, 19.5, 0, .1, M['c1'], 12.2, P04); container(-8, 19.8, 2.6, .05, M['c3'], 12.2); container(-13.5, 12.5, 0, 1.35, M['c2'], 6.06); container(-11.5, 14.6, 2.6, .1, M['c4'], 6.06)
    container(8.6, 20.5, 0, -.12, M['c2'], 12.2, S17); container(10.2, 20.6, 2.6, -.05, M['c1'], 12.2); container(12.2, 11.5, 0, -1.2, M['c3'], 6.06); container(2.2, 31, 0, .02, M['c4'], 12.2)
    # фонарь
    lx, ly, lz = LAMP
    cyl((lx + .95, ly + .05, 0), (lx + .95, ly + .05, 3.75), .06, M['steel'], .045); cyl((lx + .95, ly + .05, 3.72), (lx, ly, 3.72), .03, M['steel']); cyl((lx, ly, 3.74), (lx, ly, 3.5), .05, M['dark'], .2); cyl((lx + .95, ly + .05, 0), (lx + .95, ly + .05, .5), .11, M['dark'])
    # забор из сетки с колючкой
    def mesh_mat():
        n = N('link'); x, y, z = n.xyz(); k = 1 / .075
        a = n.math('ABSOLUTE', n.math('SUBTRACT', n.math('FRACT', n.math('MULTIPLY', n.math('ADD', x, z), k)), .5)); b = n.math('ABSOLUTE', n.math('SUBTRACT', n.math('FRACT', n.math('MULTIPLY', n.math('SUBTRACT', x, z), k)), .5))
        n.set('Alpha', n.math('LESS_THAN', n.math('MINIMUM', a, b), .05)); n.set('Base Color', hexc('6a5c48')); n.set('Metallic', .6); n.set('Roughness', .5); return n.m
    FM = mesh_mat()
    for x0, x1 in ((-12, -2.1), (3.4, 14)):
        box((x0, 16.5, .05), (x1, 16.502, 2.2), FM, 0); k = int((x1 - x0) / 2.4)
        for i in range(k + 1):
            x = x0 + (x1 - x0) * i / k; cyl((x, 16.52, 0), (x, 16.52, 2.25), .03, M['steel']); cyl((x, 16.52, 2.25), (x, 16.25, 2.55), .02, M['steel'])
        cyl((x0, 16.52, 2.2), (x1, 16.52, 2.2), .02, M['steel'])
        for j in range(3): sag((x0, 16.5 - .09 * j, 2.3 + .1 * j), (x1, 16.5 - .09 * j, 2.3 + .1 * j), .03, .006, M['steel'])
    # распахнутая створка ворот
    box((-2.1, 16.4, .05), (-.4, 16.402, 2.1), FM, 0, (0, 0, .55))
    # хлам на причале
    def barrel(x, y, m, lay=0):
        if lay: cyl((x, y, .29), (x + .85 * math.cos(lay), y + .85 * math.sin(lay), .29), .29, m); return
        cyl((x, y, 0), (x, y, .88), .29, m)
        for z in (.3, .58, .87): cyl((x, y, z - .012), (x, y, z + .012), .302, m)
    barrel(-3.4, 11.2, M['c1']); barrel(-4.05, 11.6, M['c2']); barrel(-3.6, 12.2, M['c3']); barrel(4.2, 10.4, M['c1'], .6); barrel(5.2, 12.4, M['c4'])
    for i in range(5): box((-6.6, 9.6, .14 * i), (-5.3, 10.7, .14 * i + .03), M['wood'], .004); [box((-6.6 + k * .6, 9.6, .14 * i + .03), (-6.5 + k * .6, 10.7, .14 * i + .14), M['wood'], .004) for k in range(3)]
    for x, y, z in ((3.2, 13.3, 0), (3.25, 13.35, .2), (3.9, 13.5, 0)):
        bpy.ops.mesh.primitive_torus_add(location=(x, y, z + .1), major_radius=.27, minor_radius=.1); link(bpy.context.object, M['rubber'], True)
    for x in (-1.9, 2.5): cyl((x, 18.2, 0), (x, 18.2, .42), .16, M['dark']); cyl((x, 18.2, .42), (x, 18.2, .52), .25, M['dark'])
    for i in range(70): s = R(.012, .035); x, y = R(3, 8) * random.choice((-1, 1)), R(6, 15); box((x, y, -.03), (x + s * 2, y + s, -.03 + s), M['c4'], .004, (R(0, 1), R(0, 1), R(0, 3)))
    # ЛЭП: столбы и провода
    for (x, y, hh) in ((-4.6, 24, 7.2), (6.0, 27, 7.4), (-16, 30, 9)):
        cyl((x, y, 0), (x, y, hh), .13, M['wood'], .09); box((x - 1.1, y - .06, hh - .5), (x + 1.1, y + .06, hh - .38), M['wood']);
    for k in (-1, 0, 1):
        sag((-4.6 + k, 24, 6.75), (6 + k, 27, 6.95), 1.4, .018, M['black']); sag((-16 + k, 30, 8.6), (-4.6 + k, 24, 6.75), 1.4, .018, M['black']); sag((6 + k, 27, 6.95), (22 + k, 30, 8), 1.5, .018, M['black'])
    def beam(a, b, t): cyl(a, b, t, M['dark'], v=4)
    def pylon(x, y, h):
        w = h * .11
        lv = [0, .28, .5, .66, .78, .88, 1]; ww = [w * (1 - v * .86) for v in lv]
        for s in (-1, 1):
            for a, b, p, q in zip(lv, lv[1:], ww, ww[1:]): beam((x + s * p, y, a * h), (x + s * q, y, b * h), .16); beam((x + s * p, y, a * h), (x - s * q, y, b * h), .09)
            for v, l in ((.7, .2), (.82, .26), (.93, .17)): beam((x, y, v * h + .03 * h), (x + s * l * h, y, v * h), .12); beam((x, y, v * h), (x + s * l * h, y, v * h), .12)
    pylon(-21, 95, 22); pylon(34, 120, 25)
    for v, l in ((.7, .2), (.82, .26)):
        for s in (-1, 1): sag((-21 + s * l * 22, 95, v * 22), (34 + s * l * 25, 120, v * 25), 4, .05, M['black']); sag((-90, 70, v * 22), (-21 + s * l * 22, 95, v * 22), 4, .05, M['black'])
    # портовый кран и вода за причалом
    def crane(x, y, s, boom):
        for a in (-1, 1):
            for b in (-1, 1): beam((x + a * 4 * s, y + b * 4 * s, 0), (x + a * 2 * s, y + b * 2 * s, 11 * s), .42 * s)
            beam((x + a * 4 * s, y, 4 * s), (x - a * 2.6 * s, y, 9 * s), .22 * s)
        box((x - 2.6 * s, y - 2 * s, 11 * s), (x + 2.6 * s, y + 2 * s, 14 * s), M['dark'], 0)
        top = (x, y, 20 * s); beam((x - s, y, 14 * s), top, .3 * s); beam((x + s, y, 14 * s), top, .3 * s); tip = (x + boom * 15 * s, y, 21 * s)
        beam((x + boom * s, y, 14 * s), tip, .3 * s); beam((x + boom * s, y, 15.6 * s), tip, .22 * s); beam(top, tip, .1 * s); beam(tip, (tip[0], y, 8 * s), .07 * s)
        for i in range(7): u, v = i / 7, (i + 1) / 7; beam((x + boom * (1 + 14 * u) * s, y, (14 + 7 * u) * s), (x + boom * (1 + 14 * v) * s, y, (15.6 + 5.4 * v) * s), .12 * s)
        ball((tip[0], y, 21.5 * s), .5 * s, RED); ball((x, y, 20.5 * s), .45 * s, RED)
    RED = plain('beacon', '300000', .5, emit=9, ec='ff2a10'); DIM = plain('farlamp', '302010', .5, emit=7, ec='ffa040')
    crane(6, 140, 1.0, -1); crane(17, 170, 1.15, 1); crane(52, 150, 1.0, -1); crane(-62, 150, 1.1, 1)
    box((-60, 150, 0), (30, 158, 6), M['dark'], 0); box((-20, 150, 6), (-8, 157, 13), M['dark'], 0); box((-400, 42, -1.2), (400, 900, -1), plain('water', '0a0806', .12), 0)
    for x, y, z in ((-14, 149, 11), (-30, 149, 7), (24, 160, 5), (70, 200, 6), (-80, 190, 8)): ball((x, y, z), .28, DIM)

# ================= СВЕТ =================
def lamp(kind, col, loc, power, c, tgt=None, **k):
    d = bpy.data.lights.new('l', kind); d.energy = power; d.color = hexc(c)[:3]
    for a, v in k.items(): setattr(d, a, v)
    o = bpy.data.objects.new('l', d); o.location = loc; cols[col].objects.link(o)
    if tgt: o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o
lamp('SPOT', 'restL', (bx, WALL - .46, 2.2), 42, 'ffb269', (bx, WALL - .02, 1.4), spot_size=2.5, spot_blend=.9, shadow_soft_size=.05)
lamp('AREA', 'restL', (-2.4, 1.2, 2.9), 16, 'd9a060', (-2.3, 2.9, .9), size=.5)
lamp('AREA', 'restL', (0, -2.2, 2.6), 30, 'b58a5c', (.3, 3, .9), size=2.2)
lamp('AREA', 'restL', (3.4, 2.95, .93), 3, 'ffa040', (3.4, 2.95, 0), size=1., size_y=.2, shape='RECTANGLE')
if PLACE == 'port':
    lamp('POINT', 'lampL', LAMP, 1500, 'ffb05c', shadow_soft_size=.07)
    cur[0] = 'lampL'; ball((lx, ly, lz + .03), .085, plain('bulb', '402010', .5, emit=60, ec='ffb868')).visible_shadow = False
    bl = cols['lampL'].objects[-1]; bl.visible_diffuse = False
    wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True; nt = wd.node_tree; bg = nt.nodes['Background']
    g = nt.nodes.new('ShaderNodeTexCoord'); sp = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(g.outputs['Generated'], sp.inputs[0])
    rp = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(sp.outputs[2], rp.inputs[0]); e = rp.color_ramp.elements
    e[0].position = 0; e[0].color = (.12, .05, .018, 1); e[1].position = .35; e[1].color = (.010, .0075, .006, 1); m = e.new(.1); m.color = (.05, .024, .012, 1)
    cl = nt.nodes.new('ShaderNodeTexNoise'); cl.inputs['Scale'].default_value = 5; cl.inputs['Detail'].default_value = 8; mp = nt.nodes.new('ShaderNodeVectorMath'); mp.operation = 'MULTIPLY'; mp.inputs[1].default_value = (1, 1, 4)
    nt.links.new(g.outputs['Generated'], mp.inputs[0]); nt.links.new(mp.outputs[0], cl.inputs['Vector'])
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = .75; nt.links.new(rp.outputs[0], mx.inputs[6]); nt.links.new(cl.outputs['Fac'], mx.inputs[7]); nt.links.new(mx.outputs[2], bg.inputs[0])
else:
    exec(open(os.path.join(HERE, PLACE + '.py'), encoding='utf-8').read())               # blocks.py или sewer.py

# ================= ПРОСЧЁТ =================
pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
for d in pr.devices: d.use = d.type == 'OPTIX'
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'GPU'; cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_use_gpu = True
cy.sample_clamp_indirect = 4; cy.max_bounces = 8; cy.transparent_max_bounces = 24; cy.film_transparent_glass = True; cy.film_transparent_roughness = .1; cy.samples = 128 if MODE == 'test' else 1500; cy.adaptive_threshold = .01
sc.render.film_transparent = True; sc.render.use_persistent_data = True
vl = sc.view_layers[0]; vl.use_pass_z = True; a = vl.aovs.add(); a.name = 'wet'; a.type = 'VALUE'
sc.use_nodes = True; nt = sc.node_tree; nt.nodes.clear(); rl = nt.nodes.new('CompositorNodeRLayers'); fo = nt.nodes.new('CompositorNodeOutputFile')
fo.base_path = OUT; fo.format.file_format = 'OPEN_EXR'; fo.format.color_depth = '32'; fo.format.color_mode = 'RGBA'; fo.file_slots.clear()
for n, s in (('rgb', 'Image'), ('z', 'Depth'), ('wet', 'wet')): fo.file_slots.new(n); nt.links.new(rl.outputs[s], fo.inputs[-1])
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.rotation_euler = (math.pi / 2, 0, 0); cam.data.clip_end = 2000; cam.data.sensor_fit = 'HORIZONTAL'; cam.data.clip_start = .05
def shot(name, vis, light, pos, half, w, h):
    cam.location = pos; cam.data.angle = 2 * math.atan(half); k = .4 if MODE == 'test' else 1
    sc.render.resolution_x, sc.render.resolution_y = int(w * k), int(h * k)
    for c in ('in', 'out', 'lampL'):
        for o in cols[c].objects: o.visible_camera = vis == 'all' or (c == 'in') == (vis == 'in')
    sc.render.film_transparent = vis == 'in'
    cols['lampL'].hide_render = light == 'rest'; cols['restL'].hide_render = light == 'lamp'; bg.inputs[1].default_value = 0 if light == 'lamp' else 1
    for m in bpy.data.materials:                        # светящиеся вещи принадлежат слою «rest»
        if m.name == 'bulb' or not m.use_nodes: continue
        for l in [l for l in m.node_tree.links if l.to_socket.name == 'Emission Strength']: em[m.name] = (l.from_socket, l.to_socket); m.node_tree.links.remove(l)
        s = m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']; em0.setdefault(m.name, s.default_value)
        s.default_value = 0 if light == 'lamp' else em0[m.name]
        if light == 'rest' and m.name in em: m.node_tree.links.new(*em[m.name])
    for s in fo.file_slots: s.path = f'{name}_{s.path.split("_")[-1]}'
    bpy.ops.render.render(); print('SHOT', name, flush=True)
em, em0 = {}, {}
for v in ('in', 'out'):
    for l in ('lamp', 'rest'): shot(f'{v}{l}', v, l, CAM, HALF_W, W, H)
shot('closeall', 'all', 'all', (bx, by - CLOSE_D, bz), CLOSE_W / 2 / CLOSE_D, CW, CH)
