# Зомби для киоска: скелет из суставов, по нему каждый кадр строится тело, потом кадры собираются в атлас.
#   blender -b --factory-startup -P _src/kiosk/zombies.py -- ПАПКА [test|full]
# На каждый кадр четыре серых слоя: свет сзади слева, сзади справа, спереди и маска. Свет смешивает kiosk.js.
import bpy, sys, math, random, os
import numpy as np
from mathutils import Vector, Matrix, noise
OUT, MODE = (sys.argv[sys.argv.index('--') + 1:] + ['test'])[:2]
CELL_W, CELL_H, COLS = 256, 320, 12
SPAN = 2.2                                             # высота ячейки в метрах, ступни на 0.12 м выше низа
S, C, PI = math.sin, math.cos, math.pi

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
V = Vector

def mat(name, a, b, scale, rough=.8, bump=.5):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; p = t.nodes['Principled BSDF']
    at = t.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'rest'
    n = t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 8; n.inputs['Roughness'].default_value = .65; t.links.new(at.outputs['Vector'], n.inputs['Vector'])
    r = t.nodes.new('ShaderNodeValToRGB'); e = r.color_ramp.elements; e[0].position = .38; e[1].position = .64; e[0].color = (a, a, a, 1); e[1].color = (b, b, b, 1)
    t.links.new(n.outputs['Fac'], r.inputs[0]); t.links.new(r.outputs[0], p.inputs['Base Color']); p.inputs['Roughness'].default_value = rough
    w = t.nodes.new('ShaderNodeTexNoise'); w.inputs['Scale'].default_value = scale * 2.5; w.inputs['Detail'].default_value = 5; w.inputs['Distortion'].default_value = 1.2; t.links.new(at.outputs['Vector'], w.inputs['Vector'])
    u = t.nodes.new('ShaderNodeBump'); u.inputs['Strength'].default_value = bump; u.inputs['Distance'].default_value = .02; t.links.new(w.outputs['Fac'], u.inputs['Height']); t.links.new(u.outputs[0], p.inputs['Normal']); return m
SKIN = mat('skin', .12, .42, 9, .5); TOP = mat('top', .07, .24, 6); LEG = mat('leg', .05, .15, 6); SHOE = mat('shoe', .03, .08, 8, .5); HAIR = mat('hair', .015, .04, 30, .7); VEST = mat('vest', .3, .55, 7, .6)

# ---------- поза ----------
# Персонаж смотрит по -Y. Углы в радианах, вперёд положительные.
def rot(v, ax, a): return Matrix.Rotation(a, 3, ax) @ v
def pose(k, ph):
    """k: параметры походки, ph: фаза 0..1. Возвращает суставы в метрах."""
    w = ph * 2 * PI; J = {}; run = k.get('run', 0); amp = k['step']; limp = k.get('limp', 0)
    lean = k['lean']; sway = k['sway'] * S(w); up = k['bob'] * C(2 * w)
    hipz = k['hip'] + up - limp * .03 * max(0, S(w)); pel = V((sway, 0, hipz)); J['pel'] = pel
    tw = k['twist'] * S(w)
    spine = rot(rot(V((0, 0, .46)), 'X', lean), 'Y', -sway * 1.4 + k.get('tilt', 0)); J['chest'] = pel + spine
    J['mid'] = pel + spine * .45 + V((0, .03, 0)); nk = rot(spine.normalized() * .09, 'X', k['head'] * .5); J['neck'] = J['chest'] + nk
    J['hd'] = J['neck'] + rot(rot(V((0, -.06, .125)), 'X', lean * .5 + k['head']), 'Y', k.get('htilt', 0) + .05 * S(w + 1)); J['hdir'] = rot(rot(V((0, -1, 0)), 'X', lean * .5 + k['head']), 'Z', k.get('look', 0) + .12 * S(w * 1 + 2))
    for s, n in ((1, 'L'), (-1, 'R')):
        p = w if s > 0 else w + PI; a = amp * (1 - limp * .55 * (s < 0))
        hip = pel + rot(V((s * .095, 0, -.03)), 'Z', tw * .6)
        th = a * S(p) + k.get('thigh', 0); knee = k['knee'] + (max(0., C(p + .35)) ** 1.5) * k['lift'] * (1 - .7 * limp * (s < 0))
        turn = s * .12 + k.get('toe', 0) * (s < 0)
        d = rot(rot(V((0, 0, -.43)), 'X', -th), 'Y', -s * .03); kn = hip + d
        d2 = rot(rot(V((0, 0, -.41)), 'X', -th + knee), 'Y', s * .01); an = kn + d2
        fa = -th * .35 + knee * .55 - (max(0, -S(p)) * .35 if amp > .1 else 0); ft = rot(rot(V((0, -.17, -.035)), 'X', fa), 'Z', turn)
        J['hip' + n], J['kn' + n], J['an' + n], J['to' + n] = hip, kn, an, an + ft
        sh = J['chest'] + rot(V((s * .168, -.015, -.045 - .05 * s * k.get('drop', 0))), 'Z', -tw); J['sh' + n] = sh
        fw, out, el = k['arm' + n]; sw = k['swing'] * S(p + PI)
        d = rot(rot(V((0, 0, -.29)), 'Y', -s * out), 'X', -(fw + sw)); e = sh + d
        d = rot(rot(V((0, 0, -.25)), 'Y', -s * out * .3), 'X', -(fw + sw + el + .12 * S(p + 2))); h = e + d
        J['el' + n], J['wr' + n] = e, h; J['hn' + n] = d.normalized()
    low = min(min(J['an' + n].z - .075, J['to' + n].z - .035) for n in 'LR')
    if run: low = min(low, .0) if run > 1 else low - k.get('air', 0) * max(0, S(2 * w + .6))
    for a in J:
        if a != 'hdir' and not a.startswith('hn'): J[a] = J[a] - V((0, 0, low))
    return J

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
    vs, fs = [], []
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
        import bmesh; b = bmesh.new(); b.from_mesh(m2); bmesh.ops.delete(b, geom=[v for v in b.verts if rag(v.co)], context='VERTS'); b.to_mesh(m2); b.free()
        so = o.modifiers.new('so', 'SOLIDIFY'); so.thickness = .008
    m2.materials.clear(); m2.materials.append(m)
    for p in m2.polygons: p.use_smooth = True
    return o

def zombie(J, look):
    c = J['chest']; pel = J['pel']; mid = J['mid']; up = (c - pel).normalized(); coat = look.get('coat'); fat = look.get('fat', 1)
    sk, tp, lg, sh, hr = [], [], [], [], []
    f = J['hdir'].normalized(); x = Matrix.Rotation(look.get('ht', 0), 3, f) @ f.cross(V((0, 0, 1))).normalized(); z = x.cross(f); M = Matrix((x, -f, z)).transposed(); hd = J['hd']
    M = M * 1.13; H = lambda a, b, cc: hd + M @ V((a, b, cc))
    sk += [ell(H(0, .015, .035), (.074, .093, .088), M), ell(H(0, -.035, -.045), (.05, .058, .062), M), ell(H(0, -.055, -.095 - look.get('jaw', .01)), (.033, .035, .022), M), cap(H(0, -.088, .012), H(0, -.101, -.026), .011, .015), cap(H(-.045, -.07, .022), H(.045, -.07, .022), .017, .017)]
    sk += [ell(H(s * .076, .012, -.01), (.012, .022, .032), M) for s in (-1, 1)]
    sk += [cap(c + up * .03, hd + V((0, .01, -.03)), .066, .056)]; sk += [cap(c + V((s * .12, .01, -.02)), c + up * .075, .05, .05) for s in (-1, 1)]
    for n, s in (('L', 1), ('R', -1)):
        a, e, w, hn = J['sh' + n], J['el' + n], J['wr' + n], J['hn' + n]
        sk += [cap(e, w, .036, .025)]; side = hn.cross(V((s, 0, 0))).normalized(); p = w + hn * .075; sk += [cap(w, p, .026, .033, flat=.8)]
        for i in range(4):
            q = p + side * (i - 1.5) * .025; cu = look.get('curl', .5); d1 = (hn + V((-s * cu * .3, -cu * .3, -cu * .2))).normalized(); d2 = (hn + V((-s * cu * .7, cu * .1, -cu * .9))).normalized(); m1 = q + d1 * .04
            sk += [cap(q, m1, .0095, .0088, 8), cap(m1 , m1 + (d2 + side * (i - 1.5) * .18) * .05, .0088, .006, 8)]
        sk += [cap(w + hn * .03 + side * .02, w + hn * .075 + side * .055, .013, .01, 8)]
        sl = e.lerp(w, look.get('sleeve', .8)); tp += [cap(c + (a - c) * .4 + up * .01, a, .085, .063), cap(a, e, .061, .05), cap(e, sl, .053, .049 if not coat else .058)]
        h, k, an, to = J['hip' + n], J['kn' + n], J['an' + n], J['to' + n]
        lg += [cap(h + V((0, .015, .02)), k, .092 * fat, .064), cap(k, an + V((0, 0, .035)), .063, .062)]
        sh += [cap(an, an + (to - an) * .2 + V((0, .03, -.02)), .05, .045), cap(an + V((0, .02, -.03)), to, .043, .04), cap(an + V((0, 0, .05)), an, .05, .05)]
    lg += [ell(pel, (.155 * fat, .12 * fat, .11))]
    tp += [ell(c - up * .09, (.165 * fat, .115 * fat, .18)), ell(mid, (.148 * fat, .112 * fat * fat, .19)), ell(pel + up * .05, (.16 * fat, .125 * fat, .13)), cap(c + V((-.1, .02, 0)), c + V((.1, .02, 0)), .078, .078)]
    if coat:
        for n in 'LR': h, k = J['hip' + n], J['kn' + n]; tp += [cap(h + V((0, .02, .02)), h.lerp(k, coat) + V((0, .035, 0)), .125, .15)]
    if look.get('hood'): tp += [ell(H(0, .03, .02), (.1, .105, .118), M), cap(c + up * .06, hd, .09, .085)]
    org = pel.copy(); obs = []
    if look.get('hood'): sk = sk  # лицо выступает из капюшона
    obs.append(build('skin', sk, SKIN, .0075, 3, .004, 22, org)); z0 = J['pel'].z
    hem = lambda p: p.z < z0 - (coat and .43 * coat or .06) - .05 * noise.noise(V((p.x * 9, p.y * 9, 3)) ) - .035 * noise.noise(V((p.x * 31, p.y * 31, 1)))
    obs.append(build('top', tp, TOP, .012, 4, .022, 8, org, hem))
    obs.append(build('leg', lg, LEG, .012, 4, .016, 9, org)); obs.append(build('shoe', sh, SHOE, .01, 3, .003, 12, org))
    if look.get('hair'): obs.append(build('hair', [ell(H(0, .028, .05), (.081, .095, .085), M)] + [cap(H(S(i * 2.4) * .06, .03 + .05 * C(i * 2.4), .06), H(S(i * 2.4) * .085, .05 + .05 * C(i * 2.4), -.03 - look['hair'] * ((i * 37 % 10) / 10)), .02, .008, 8) for i in range(13)], HAIR, .008, 2, .012, 30, org))
    if look.get('vest'): obs.append(build('vest', [ell(c - up * .09, (.18, .13, .185)), ell(mid, (.163, .127, .17))], VEST, .012, 3, .012, 8, org))
    if look.get('cap'): obs.append(build('cap', [ell(H(0, .01, .07), (.088, .105, .068), M), ell(H(0, -.1, .06), (.065, .07, .012), M)], VEST, .009, 2, 0, 1, org))
    return obs

# ---------- кто и как ходит ----------
hang = dict(armL=(.12, .12, .25), armR=(.05, .1, .2)); reach = dict(armL=(1.25, .12, .25), armR=(1.0, .05, .45))
sh_ = dict(step=.34, knee=.12, lift=.5, hip=.86, lean=.16, sway=.035, bob=.012, twist=.16, head=.35, swing=.16)
A = dict(coat=.95, hair=0, jaw=.02); B = dict(sleeve=.75, hair=.1, jaw=.015); CC = dict(vest=1, cap=1, sleeve=.9, fat=1.12); D = dict(hood=1, sleeve=.95)
# имя, кадров, походка, вид, поворот корпуса (0 лицом к камере, 90 идёт вправо)
ANIM = [
    ('walkA', 18, dict(sh_, **hang, limp=1, drop=1, tilt=.07, htilt=.3), A, 90),
    ('walkB', 18, dict(sh_, **reach, limp=.4, step=.3, htilt=-.2), B, 78),
    ('run', 14, dict(step=.78, knee=.35, lift=1.35, hip=.84, lean=.42, sway=.02, bob=.03, twist=.3, head=-.25, swing=.75, armL=(.5, .2, .9), armR=(.35, .25, 1.1), run=1, air=.07), D, 90),
    ('come', 18, dict(sh_, **dict(hang, armL=(.7, .12, .5)), limp=.8, drop=-1.5, htilt=-.5, tilt=-.12), CC, 12),
    ('idleA', 14, dict(step=.0, knee=.3, lift=0, hip=.84, toe=-.5, lean=.34, sway=.045, bob=.004, twist=.08, head=.5, swing=.05, htilt=.55, drop=1.6, tilt=.12, **hang), B, 25),
    ('idleB', 14, dict(step=.0, knee=.1, lift=0, hip=.87, lean=.1, sway=.04, bob=.004, twist=.09, head=.2, swing=.06, htilt=-.6, drop=-1.6, tilt=-.1, armL=(.1, .1, .2), armR=(.3, .12, .7)), A, 200),
]
NF = sum(a[1] for a in ANIM)

# ---------- съёмка ----------
pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
for d in pr.devices: d.use = d.type == 'OPTIX'
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'GPU'; cy.samples = 48; cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_use_gpu = True; cy.max_bounces = 3
sc.render.film_transparent = True; sc.render.resolution_x, sc.render.resolution_y = CELL_W * 2, CELL_H * 2; sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_mode = 'RGBA'
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; BG = sc.world.node_tree.nodes['Background']; BG.inputs[0].default_value = (1, 1, 1, 1)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; cam.data.ortho_scale = SPAN; cam.data.sensor_fit = 'VERTICAL'; cam.location = (0, -8, SPAN / 2 - .12); cam.rotation_euler = (PI / 2 , 0, 0)
def area(loc, e, size):
    d = bpy.data.lights.new('l', 'AREA'); d.energy = e; d.size = size; o = bpy.data.objects.new('l', d); o.location = loc; o.rotation_euler = (V((0, 0, 1)) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o); return o
LT = [[area((-3.2, 4.2, 3.2), 900, .4)], [area((3.2, 4.2, 3.2), 900, .4)], [area((-.8, -5, 2.6), 260, 3)]]
for o in sum(LT, []): o.visible_camera = False
todo = []
for name, n, k, look, yaw in ANIM:
    fr = range(n) if MODE == 'full' else [0, int(n * .3)]
    todo += [(k, look, yaw, i / n) for i in fr]
rows = math.ceil(len(todo) / COLS); sheets = [np.zeros((rows * CELL_H, COLS * CELL_W), np.float32) for _ in range(4)]; tmp = os.path.join(OUT, 'z.exr')
for idx, (k, look, yaw, ph) in enumerate(todo):
    obs = zombie(pose(k, ph), dict(look, ht=k.get('htilt', 0))); e = bpy.data.objects.new('e', None); sc.collection.objects.link(e)
    for o in obs: o.parent = e
    e.rotation_euler = (0, 0, math.radians(yaw)); r, c_ = divmod(idx, COLS); y0 = (rows - 1 - r) * CELL_H; x0 = c_ * CELL_W
    for li in range(3):
        for j, g in enumerate(LT):
            for o in g: o.hide_render = j != li
        BG.inputs[1].default_value = .25 if li == 2 else 0
        sc.render.filepath = tmp; bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(tmp); im.colorspace_settings.name = 'Non-Color'; a = np.empty(CELL_W * CELL_H * 16, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
        a = a.reshape(CELL_H * 2, CELL_W * 2, 4).reshape(CELL_H, 2, CELL_W, 2, 4).mean((1, 3)); sheets[li][y0:y0 + CELL_H, x0:x0 + CELL_W] = a[..., :3].mean(-1)
        if li == 2: sheets[3][y0:y0 + CELL_H, x0:x0 + CELL_W] = a[..., 3]
    for o in obs + [e]:
        me = o.data; bpy.data.objects.remove(o)
        if me: bpy.data.meshes.remove(me)
    if idx % 12 == 0: print('FRAME', idx, len(todo), flush=True)
np.save(os.path.join(OUT, 'zombies.npy'), np.stack(sheets)); print('LAYOUT', [(a[0], a[1]) for a in ANIM], COLS, rows)
q = np.clip(np.concatenate([sheets[0] * .7 + sheets[2] * .5, sheets[3] * .6]), 0, 1) ** .45; h, w = q.shape; o = np.ones((h, w, 4), np.float32); o[..., :3] = q[..., None]
i = bpy.data.images.new('p', w, h); i.colorspace_settings.name = 'Non-Color'; i.pixels.foreach_set(o.ravel()); i.filepath_raw = os.path.join(OUT, 'zombies.png'); i.file_format = 'PNG'; i.save()
