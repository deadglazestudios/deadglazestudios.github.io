# Картинки статьи Feeding Dead: карточка, три стадии и фон для превью в соцсетях (Blender 4.5, Cycles).
#   blender -b --factory-startup -P _src/kiosk/portrait.py -- ПАПКА [test|full]
# Тела берутся из zombies.py (мертвец, ветеран) и morph.py (морф). Ночь, снег, тёплый свет из двери слева, холодный контровой сзади.
# Пишет в ПАПКУ: feeding-dead.webp 900x1200, feeding-dead-stage-1..3.webp 600x800, og-art.png 1200x630 (подпись кладёт og.html).
# На сайте из этого скрипта теперь только стадии 1 и 2. Карточка, стадия 3 и фон превью идут из fd_portrait.py (утверждённый морф Охотник).
import bpy, sys, math, os, random
from mathutils import Vector as V
HERE = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index('-P') + 1]))
OUT, MODE = (sys.argv[sys.argv.index('--') + 1:] + ['test'])[:2]
os.makedirs(OUT, exist_ok=True)

# тела: zombies.py до съёмки (он же сбрасывает сцену), morph.py целиком как библиотека
src = open(os.path.join(HERE, 'zombies.py'), encoding='utf-8').read()
Z = {'__name__': 'zombies'}; exec(src[:src.index('# ---------- съёмка ----------')], Z)
M = {'__name__': 'morph', 'MORPH_LIB': True}; exec(open(os.path.join(HERE, 'morph.py'), encoding='utf-8').read(), M)
sc = bpy.context.scene; PI = math.pi; random.seed(7)

def tint(m, c):                                     # серые материалы из атласов окрашиваем
    for n in m.node_tree.nodes:
        if n.type == 'VALTORGB':
            for e in n.color_ramp.elements: e.color = tuple(e.color[i] * c[i] for i in range(3)) + (1,)
def hexc(h): return tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
tint(Z['SKIN'], (.75, .72, .6)); tint(Z['TOP'], (.9, .78, .65)); tint(Z['LEG'], (.7, .74, .82)); tint(Z['VEST'], (.9, .85, .7))
MM = M['materials'](); tint(MM['skin'], (.72, .66, .56)); tint(MM['rag'], (.8, .72, .6)); tint(MM['cav'], (1.2, .7, .6)); tint(MM['tooth'], (1.0, .95, .8)); tint(MM['eye'], (1.0, .98, .85))

# ---------- двор ----------
def obj(name, me, mat=None):
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if mat: me.materials.append(mat)
    return o
def material(name, col, rough=.8, emit=None, strength=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = col + (1,); p.inputs['Roughness'].default_value = rough
    if emit: p.inputs['Emission Color'].default_value = emit + (1,); p.inputs['Emission Strength'].default_value = strength
    return m
def box(name, c, s, mat):
    me = bpy.data.meshes.new(name); x, y, z = s; vs = [(c[0] + i * x / 2, c[1] + j * y / 2, c[2] + k * z / 2) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
    me.from_pydata(vs, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]); return obj(name, me, mat)

SNOW = bpy.data.materials.new('snow'); SNOW.use_nodes = True; t = SNOW.node_tree; p = t.nodes['Principled BSDF']
p.inputs['Base Color'].default_value = (.4, .42, .46, 1); p.inputs['Roughness'].default_value = .95; p.inputs['Specular IOR Level'].default_value = .2
n = t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 60; n.inputs['Detail'].default_value = 6
b = t.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value = .35; b.inputs['Distance'].default_value = .004; t.links.new(n.outputs['Fac'], b.inputs['Height']); t.links.new(b.outputs[0], p.inputs['Normal'])
bpy.ops.mesh.primitive_grid_add(x_subdivisions=220, y_subdivisions=220, size=24, location=(0, 8, 0)); g = bpy.context.object; g.data.materials.append(SNOW)
tx = bpy.data.textures.new('drift', 'CLOUDS'); tx.noise_scale = 1.3; d = g.modifiers.new('d', 'DISPLACE'); d.texture = tx; d.strength = .08; d.mid_level = .25
for pl in g.data.polygons: pl.use_smooth = True

WALL = material('wall', (.07, .068, .064), .9); DARK = material('glass', (.01, .011, .012), .15)
LIT = material('lit', (.0, .0, .0), .5, (1., .5, .18), 5.)
for x0, y0, w, h, rot in ((-9, 24, 30, 27, 0), (9, 33, 26, 30, .35)):       # две девятиэтажки на заднем плане
    box('house', (x0, y0, h / 2), (w, 12, h), WALL)
    for fl in range(9):
        for k in range(int(w / 3)):
            wx = x0 - w / 2 + 1.5 + k * 3; wz = 1.4 + fl * 2.8
            lit = (x0 < 0 and (fl, k) == (1, 8)) or (x0 > 0 and (fl, k) == (2, 1))
            box('win', (wx, y0 - 6.01, wz + .7), (1.4, .02, 1.4), LIT if lit else DARK)
            if lit:                                  # горящее окно: рама крестом, у края занавеска
                for c, sz in (((wx, y0 - 6.03, wz + .9), (1.4, .05, .06)), ((wx + .15, y0 - 6.03, wz + .7), (.06, .05, 1.4)), ((wx - .5, y0 - 6.05, wz + .7), (.35, .02, 1.35))): box('frame', c, sz, WALL)
            box('sill', (wx, y0 - 6.1, wz - .02), (1.6, .25, .05), SNOW)
FLAKE = material('flake', (.9, .92, .95), .6)
def flakes(cam, n):                                   # падающий снег в кадре
    import bmesh; from mathutils import Matrix; bm = bmesh.new()
    for i in range(n):
        dist = random.uniform(.9, 12); u, v = random.uniform(-.75, .75), random.uniform(-.75, .75)
        c = cam.location + (cam.matrix_world.to_3x3() @ V((u * dist * .55, v * dist * .55, -dist))); r = random.uniform(.0025, .006) * (1 + dist * .08)
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r, matrix=Matrix.Translation(c) @ Matrix.Diagonal((1, 1, 1.5, 1)))
    me = bpy.data.meshes.new('flakes'); bm.to_mesh(me); bm.free(); return obj('flakes', me, FLAKE)

def area(loc, aim, e, size, col, spread=180):
    d = bpy.data.lights.new('l', 'AREA'); d.energy = e; d.size = size; d.color = col; d.spread = math.radians(spread); o = bpy.data.objects.new('l', d); o.location = loc
    o.rotation_euler = (V(aim) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o); return o
area((-3.4, -1.0, 1.25), (0, 0, .65), 120, .8, (1., .58, .28), 55)                # тёплый свет из двери киоска
area((1.6, 3.4, 2.4), (0, 0, .8), 110, 1.2, (.7, .76, .86), 75)                # небо и луна сзади
moon = bpy.data.lights.new('moon', 'SUN'); moon.energy = 1.; moon.color = (.72, .78, .9); moon.angle = math.radians(2)
mo = bpy.data.objects.new('moon', moon); sc.collection.objects.link(mo); mo.rotation_euler = V((.35, -1, 1.1)).to_track_quat('Z', 'Y').to_euler()
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.0035, .0038, .0045, 1)

pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
for dv in pr.devices: dv.use = dv.type == 'OPTIX'
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'GPU'; cy.samples = 64 if MODE == 'test' else 512; cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_use_gpu = True
cy.max_bounces = 6; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = -3.6
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = 1.6

print('LIGHTS', [(o.name, o.data.type, round(o.data.energy, 3)) for o in sc.objects if o.type == 'LIGHT'], sc.view_settings.exposure, flush=True)
# ---------- кадры ----------
def place(obs, x=0., y=0., yaw=0., z=0.):
    e = bpy.data.objects.new('e', None); sc.collection.objects.link(e)
    for o in obs: o.parent = e
    e.location = (x, y, z); e.rotation_euler = (0, 0, math.radians(yaw)); return [e] + obs
def dead(look_k, look, yaw):
    J = Z['pose'](look_k, .2); return place(Z['zombie'](J, dict(look, ht=look_k.get('htilt', 0))), yaw=yaw)
def morph_(p, yaw, z=0.):
    J = M['pose'](*p); low = min(J[k].z for k in J if k[:2] in ('kn', 'to', 'bl') and isinstance(J[k], V)) - .012
    obs = M['morph'](J, MM, .006 if MODE != 'test' else .009, fine=True)
    e = place(obs, yaw=yaw, z=z - low); c = (J['P'] + J['C']) / 2; e[0].location.x -= c.x * math.cos(math.radians(yaw)); e[0].location.y -= c.x * math.sin(math.radians(yaw)); return e
def shoot(name, w, h, at, frm, lens, fl):
    sc.render.resolution_x, sc.render.resolution_y = (w, h) if MODE != 'test' else (w // 2, h // 2)
    cam.location = frm; cam.rotation_euler = (V(at) - V(frm)).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens; cam.data.dof.focus_distance = (V(at) - V(frm)).length
    bpy.context.view_layer.update(); f = flakes(cam, fl)
    sc.render.image_settings.file_format = 'PNG' if name.endswith('png') else 'WEBP'; sc.render.image_settings.quality = 88
    sc.render.filepath = os.path.join(OUT, name); bpy.ops.render.render(write_still=True); print('SHOT', name, flush=True)
    bpy.data.objects.remove(f)
def clear(obs):
    for o in obs:
        me = o.data; bpy.data.objects.remove(o)
        if me: bpy.data.meshes.remove(me)

hang = dict(armL=(.12, .12, .25), armR=(.05, .1, .2))
DEAD = dict(step=0., knee=.12, lift=0, hip=.87, lean=.12, sway=.03, bob=0, twist=.05, head=.3, swing=0, htilt=.25, drop=.8, tilt=.05, **hang)
VET = dict(step=0., knee=.38, lift=0, hip=.79, lean=.55, sway=.02, bob=0, twist=.12, head=.05, swing=0, htilt=-.15, armL=(.55, .2, .55), armR=(.35, .18, .75))

def perch_(gape, look):
    p, _, _ = M['perch'](.0); p = dict(p, gape=gape, look=look, hp=.05); return p, p, p
def walk_(u, gape, hp=-.2, look=0.):
    p, a, b = M['walk'](u); p['gape'] = gape; p['hp'] = hp; p['look'] = look; return p, a, b

o = morph_(walk_(.55, .6, .25, -.7), -42); shoot('feeding-dead.webp', 900, 1200, (.05, 0, .55), (.2, -2.6, .42), 50, 220); clear(o)
o = dead(DEAD, dict(coat=.95, hair=0, jaw=.03), 18); shoot('feeding-dead-stage-1.webp', 600, 800, (0, 0, .95), (.3, -3.9, 1.05), 50, 160); clear(o)
o = dead(VET, dict(sleeve=.7, hair=.06, jaw=.05, fat=.9), 26); shoot('feeding-dead-stage-2.webp', 600, 800, (0, 0, .85), (.3, -3.7, 1.), 50, 160); clear(o)
o = morph_(walk_(.3, .35), -22); shoot('feeding-dead-stage-3.webp', 600, 800, (0, 0, .55), (.4, -3.1, .75), 50, 160); clear(o)
o = morph_(walk_(.8, .7, .2, -.6), -38); o[0].location.x += .55; shoot('og-art.png', 1200, 630, (.15, 0, .55), (-.55, -3.1, .5), 40, 220); clear(o)
