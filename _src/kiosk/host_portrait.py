# Картинки статьи Drain Hosts: карточка, три силуэта и фон для превью в соцсетях (Blender 4.5, Cycles).
#   blender -b --factory-startup -P _src/kiosk/host_portrait.py -- ПАПКА [test|full]
# Тела берутся из host.py. Кирпичный коллектор, вода по голень, холодный серо-зелёный свет сверху из люка, тёплая лампа далеко сзади.
# Пишет в ПАПКУ: drain-hosts.webp 900x1200, drain-hosts-form-1..3.webp 600x800, og-art.png 1200x630 (подпись кладёт og.html).
import bpy, sys, math, os, random
from mathutils import Vector as V
HERE = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index('-P') + 1]))
OUT, MODE = (sys.argv[sys.argv.index('--') + 1:] + ['test'])[:2]
os.makedirs(OUT, exist_ok=True)
Hh = {'__name__': 'host', 'HOST_LIB': True}; exec(open(os.path.join(HERE, 'host.py'), encoding='utf-8').read(), Hh)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; PI = math.pi; random.seed(5)
WATER_Z = .4

def tint(m, c, rough=None):
    for n in m.node_tree.nodes:
        if n.type == 'VALTORGB':
            for e in n.color_ramp.elements: e.color = tuple(e.color[i] * c[i] for i in range(3)) + (1,)
    if rough is not None: m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = rough
MM = Hh['materials']()
tint(MM['skin'], (.62, .68, .6), .32); tint(MM['rag'], (.62, .64, .56)); tint(MM['cav'], (.8, .7, .65)); tint(MM['tooth'], (.95, .9, .78)); tint(MM['eye'], (.85, .9, .82), .08)
tint(MM['worm'], (1.0, .86, .8), .2); tint(MM['boot'], (.9, .9, .9))

# ---------- коллектор ----------
def nodes(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; return m, t, t.nodes['Principled BSDF']
def brick():
    m, t, p = nodes('brick'); tc = t.nodes.new('ShaderNodeTexCoord'); br = t.nodes.new('ShaderNodeTexBrick'); t.links.new(tc.outputs['Object'], br.inputs['Vector'])
    for k, v in (('Scale', 1.), ('Mortar Size', .012), ('Brick Width', .25), ('Row Height', .075)): br.inputs[k].default_value = v
    br.inputs['Color1'].default_value = (.09, .07, .05, 1); br.inputs['Color2'].default_value = (.06, .055, .045, 1); br.inputs['Mortar'].default_value = (.025, .027, .022, 1)
    n = t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 1.6; n.inputs['Detail'].default_value = 8; t.links.new(tc.outputs['Object'], n.inputs['Vector'])
    r = t.nodes.new('ShaderNodeValToRGB'); e = r.color_ramp.elements; e[0].position = .4; e[1].position = .62; e[0].color = (.2, .26, .2, 1); e[1].color = (1, 1, 1, 1); t.links.new(n.outputs['Fac'], r.inputs[0])
    mx = t.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1; t.links.new(br.outputs['Color'], mx.inputs[6]); t.links.new(r.outputs[0], mx.inputs[7]); t.links.new(mx.outputs[2], p.inputs['Base Color'])
    rr = t.nodes.new('ShaderNodeMapRange'); t.links.new(n.outputs['Fac'], rr.inputs[0]); rr.inputs[3].default_value = .2; rr.inputs[4].default_value = .75; t.links.new(rr.outputs[0], p.inputs['Roughness'])
    b = t.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value = .5; b.inputs['Distance'].default_value = .02; t.links.new(br.outputs['Fac'], b.inputs['Height']); t.links.new(b.outputs[0], p.inputs['Normal']); return m
def water():
    m, t, p = nodes('water'); p.inputs['Base Color'].default_value = (.008, .011, .009, 1); p.inputs['Roughness'].default_value = .03; p.inputs['Specular IOR Level'].default_value = .8
    n = t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 3.5; n.inputs['Detail'].default_value = 4
    w = t.nodes.new('ShaderNodeTexWave'); w.wave_type = 'RINGS'; w.inputs['Scale'].default_value = 1.4; w.inputs['Distortion'].default_value = 2
    a = t.nodes.new('ShaderNodeMath'); a.operation = 'ADD'; t.links.new(n.outputs['Fac'], a.inputs[0]); t.links.new(w.outputs['Fac'], a.inputs[1])
    b = t.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value = .08; b.inputs['Distance'].default_value = .01; t.links.new(a.outputs[0], b.inputs['Height']); t.links.new(b.outputs[0], p.inputs['Normal']); return m
def plain(name, c, rough=.6, metal=0., emit=None, es=0.):
    m, t, p = nodes(name); p.inputs['Base Color'].default_value = c + (1,); p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal
    if emit: p.inputs['Emission Color'].default_value = emit + (1,); p.inputs['Emission Strength'].default_value = es
    return m
BR, WA, PIPE, RUST = brick(), water(), plain('pipe', (.05, .05, .045), .4, .7), plain('rust', (.08, .035, .015), .8)
def link(o, m):
    o.data.materials.clear(); o.data.materials.append(m)
    for f in o.data.polygons: f.use_smooth = True
    return o
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=2.4, depth=40, location=(0, 14, .2), rotation=(PI / 2, 0, 0)); link(bpy.context.object, BR)    # свод
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 14, WATER_Z)); o = bpy.context.object; o.scale = (4.2, 40, 1); link(o, WA)
for s in (-1, 1):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(s * 1.85, 14, .5)); o = bpy.context.object; o.scale = (.9, 40, .6); link(o, BR)                   # бровки вдоль стен
    for z, r in ((1.7, .09), (1.95, .05)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=r, depth=40, location=(s * 2.0, 14, z), rotation=(PI / 2, 0, 0)); link(bpy.context.object, PIPE if r < .07 else RUST)
for y in (4, 9, 14, 19, 24):                                                                                      # рёбра свода
    bpy.ops.mesh.primitive_torus_add(major_radius=2.36, minor_radius=.09, location=(0, y, .2), rotation=(PI / 2, 0, 0)); link(bpy.context.object, BR)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 26, 1.2)); o = bpy.context.object; o.scale = (4, .2, 2); link(o, BR)                        # торец с решёткой
for i in range(13):
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=.025, depth=1.6, location=(-.9 + i * .15, 25.8, 1.2)); link(bpy.context.object, RUST)
LAMPC = plain('lamp', (0, 0, 0), .5, emit=(1., .62, .3), es=40.)
bpy.ops.mesh.primitive_uv_sphere_add(radius=.06, location=(1.7, 22, 2.1)); link(bpy.context.object, LAMPC)

def light(kind, loc, aim, e, col, **k):
    d = bpy.data.lights.new('l', kind); d.energy = e; d.color = col
    for a, v in k.items(): setattr(d, a, v)
    o = bpy.data.objects.new('l', d); o.location = loc; o.rotation_euler = (V(aim) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; o.visible_glossy = kind != 'AREA'; sc.collection.objects.link(o); return o
light('SPOT', (.25, .4, 2.3), (0, .1, .6), 150, (.62, .76, .68), spot_size=math.radians(55), spot_blend=.9, shadow_soft_size=.25)             # люк сверху
light('AREA', (-1.4, -1.6, 2.2), (0, 0, 1.2), 110, (.6, .72, .66), size=.9)                                                                       # холодный свет спереди слева
light('POINT', (1.7, 22, 2.1), (0, 0, 0), 160, (1., .62, .3), shadow_soft_size=.05)                                                               # лампа в конце коллектора
light('AREA', (1.0, 2.0, 1.9), (0, 0, 1.2), 140, (1., .68, .4), size=.5)                                                                          # контровой: отблеск лампы
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; wn = sc.world.node_tree; wn.nodes['Background'].inputs[0].default_value = (.0015, .002, .0017, 1)
vs = wn.nodes.new('ShaderNodeVolumeScatter'); vs.inputs['Density'].default_value = .015; vs.inputs['Color'].default_value = (.8, .9, .85, 1); wn.links.new(vs.outputs[0], wn.nodes['World Output'].inputs['Volume'])

pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
for dv in pr.devices: dv.use = dv.type == 'OPTIX'
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'GPU'; cy.samples = 64 if MODE == 'test' else 512; cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_use_gpu = True
cy.max_bounces = 6; cy.volume_step_rate = 4; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = -.6
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = 2.0

# ---------- кадры ----------
def place(J, pp, yaw, x=0., y=0.):
    obs = Hh['host'](J, MM, .006 if MODE != 'test' else .009, fine=True)
    low = min(min(J['to' + s].z, J['an' + s].z - .06) for s in 'LR') - .035
    e = bpy.data.objects.new('e', None); sc.collection.objects.link(e)
    for o in obs: o.parent = e
    e.location = (x, y, -low + .02); e.rotation_euler = (0, 0, math.radians(yaw)); return [e] + obs
def shoot(name, w, h, at, frm, lens):
    sc.render.resolution_x, sc.render.resolution_y = (w, h) if MODE != 'test' else (w // 2, h // 2)
    cam.location = frm; cam.rotation_euler = (V(at) - V(frm)).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens; cam.data.dof.focus_distance = (V(at) - V(frm)).length
    sc.render.image_settings.file_format = 'PNG' if name.endswith('png') else 'WEBP'; sc.render.image_settings.quality = 88
    sc.render.filepath = os.path.join(OUT, name); bpy.ops.render.render(write_still=True); print('SHOT', name, flush=True)
def clear(obs):
    for o in obs:
        me = o.data; bpy.data.objects.remove(o)
        if me: bpy.data.meshes.remove(me)
P_, pose, SEEP, VAULT, CLOT = Hh['P_'], Hh['pose'], Hh['SEEP'], Hh['VAULT'], Hh['CLOT']
def stand(pp, **k):
    p = P_(**k); q = {n: p[n] for n in Hh['LIMB']}; r = dict(q, th=q['th'] - .1, ua=q['ua'] - .08, kb=q['kb'] + .04); return pose(p, q, r, pp)

card = stand(SEEP, lean=.42, hunch=.3, neck=.75, hp=.12, look=-.95, jaw=.4, bulge=.55, worm=.9, ua=.25, eb=.3, th=.05, kb=.12)
o = place(card, SEEP, 18); shoot('drain-hosts.webp', 900, 1200, (0, 0, 1.25), (.55, -2.4, 1.35), 50); clear(o)
o = place(stand(SEEP, lean=.6, hunch=.38, neck=.8, hp=-.12, look=-.25, jaw=.25, bulge=.3, worm=.2, ua=.22, eb=.2, th=.06, kb=.14), SEEP, -40)
shoot('drain-hosts-form-1.webp', 600, 800, (0, 0, 1.0), (.4, -3.6, 1.15), 50); clear(o)
o = place(stand(VAULT, lean=.12, hunch=.18, neck=.5, hp=.0, look=-.4, jaw=.15, bulge=.5, worm=.3, ua=.1, eb=.35, th=0., kb=.06), VAULT, -35)
shoot('drain-hosts-form-2.webp', 600, 800, (0, 0, 1.3), (.4, -4.2, 1.3), 50); clear(o)
o = place(stand(CLOT, lean=.42, hunch=.32, neck=.6, hp=-.05, look=-.3, jaw=.2, bulge=.7, worm=.25, ua=.2, eb=.18, th=.05, kb=.15), CLOT, -30)
shoot('drain-hosts-form-3.webp', 600, 800, (0, 0, 1.15), (.4, -4.0, 1.2), 50); clear(o)
o = place(card, SEEP, 22, x=.6); shoot('og-art.png', 1200, 630, (.2, 0, 1.2), (-.5, -3.0, 1.25), 40); clear(o)
