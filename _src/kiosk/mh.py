# Общая основа новых персонажей: человек MakeHuman (расширение MPFB 2 для Blender, ассеты CC0) с пропорциями манекена Ch36
# (Mixamo, рост 1.773 м, скелет Mixamo). Подключается из других скриптов: exec(open('mh.py').read(), G).
# Нужно один раз: расширение MPFB 2 из extensions.blender.org и пакет makehuman_system_assets_cc0, распакованный в его папку данных
# (Blender/4.5/extensions/.user/blender_org/mpfb/data). Скрипты запускаются как обычно: blender -b --factory-startup -P ...
import bpy, os, math, addon_utils
import numpy as np
from mathutils import Vector as V
addon_utils.enable('bl_ext.blender_org.mpfb', default_set=True)
from bl_ext.blender_org.mpfb.services.humanservice import HumanService
from bl_ext.blender_org.mpfb.services.targetservice import TargetService

HEIGHT = 1.773                                                                                  # рост манекена Ch36
ASSETS = os.path.join(bpy.utils.user_resource('EXTENSIONS'), '.user', 'blender_org', 'mpfb', 'data')
UNITS = os.path.join(os.path.dirname(TargetService.target_full_path('neck-scale-vert-incr')), '..', 'expression', 'units', 'caucasian')
PARTS = dict(eyes=('Eyes', 'eyes/high-poly/high-poly.mhclo'), eyes_low=('Eyes', 'eyes/low-poly/low-poly.mhclo'), teeth=('Teeth', 'teeth/teeth_base/teeth_base.mhclo'),
             tongue=('Tongue', 'tongue/tongue01/tongue01.mhclo'), eyebrows=('Eyebrows', 'eyebrows/eyebrow001/eyebrow001.mhclo'),
             lashes=('Eyelashes', 'eyelashes/eyelashes01/eyelashes01.mhclo'), worksuit=('Clothes', 'clothes/male_worksuit01/male_worksuit01.mhclo'))

def human(macro=None, targets=None, units=None, parts=('eyes', 'teeth', 'tongue')):
    """Человек MakeHuman: macro (пол, возраст, мышцы, вес...), targets (имя -> вес: форма лица и тела), units (мимика: имя -> вес),
    parts (глаза, зубы, язык, одежда). Возвращает (тело, {часть: объект}, {сустав: точка}); всё ещё с ключами формы, см. bake()."""
    m = TargetService.get_default_macro_info_dict(); m.update(gender=1., age=.55, muscle=.45, weight=.35, height=.55, proportions=.6)
    m['race'] = dict(asian=0., caucasian=1., african=0.); m.update({k: v for k, v in (macro or {}).items() if k != 'race'})
    bm = HumanService.create_human(macro_detail_dict=m)
    for name, w in (targets or {}).items():
        p = TargetService.target_full_path(name); assert p, name; TargetService.load_target(bm, p, weight=w)
    for name, w in (units or {}).items(): TargetService.load_target(bm, os.path.normpath(os.path.join(UNITS, name + '.target.gz')), weight=w)
    objs = {}
    for k in parts:
        kind, f = PARTS[k]; objs[k] = HumanService.add_mhclo_asset(os.path.join(ASSETS, f), bm, asset_type=kind, subdiv_levels=0, set_up_rigging=False)
    return bm, objs, joints(bm)

def joints(bm):
    """центры суставов MakeHuman (кубики joint-*) с учётом всех ключей формы"""
    mask = [md for md in bm.modifiers if md.type == 'MASK']
    for md in mask: md.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get(); ev = bm.evaluated_get(dg); me = ev.to_mesh()
    co = np.array([v.co[:] for v in me.vertices]); out = {}
    for g in bm.vertex_groups:
        if g.name.startswith('joint-') or g.name in ('lips', 'ears'):
            idx = [v.index for v in bm.data.vertices if any(e.group == g.index and e.weight > .5 for e in v.groups)]
            if idx: out[g.name] = co[idx].mean(0)
            if g.name in ('lips', 'ears'): out[g.name + '-pts'] = co[idx]
    ev.to_mesh_clear()
    for md in mask: md.show_viewport = True
    return out

def bake(objs):
    """ключи формы и модификаторы впечатываются в сетку; всё масштабируется до роста Ch36 (подошвы на нуле). Возвращает коэффициент."""
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        o.modifiers.clear(); o.shape_key_clear() if o.data.shape_keys else None; old = o.data; o.data = me
        if old.users == 0: bpy.data.meshes.remove(old)
    body = objs[0]; z = np.array([(body.matrix_world @ v.co).z for v in body.data.vertices]); k = HEIGHT / (z.max() - z.min()); z0 = z.min()
    for o in objs:
        o.parent = None; mw = o.matrix_world.copy(); o.data.transform(mw); o.matrix_world.identity()
        co = np.array([v.co[:] for v in o.data.vertices]); co[:, 2] -= z0; co *= k; o.data.vertices.foreach_set('co', co.ravel()); o.data.update()
    return k, z0

def coords(o): a = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get('co', a); return a.reshape(-1, 3)
def set_coords(o, a): o.data.vertices.foreach_set('co', np.asarray(a, np.float64).ravel()); o.data.update()
def normals(o): o.data.update(); a = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get('normal', a); return a.reshape(-1, 3)
def attr(o, name, vals):
    a = o.data.attributes.get(name) or o.data.attributes.new(name, 'FLOAT', 'POINT'); a.data.foreach_set('value', np.asarray(vals, np.float32))
def mindist(P, pts):
    """расстояние от каждой точки P до ближайшей из pts (kd-дерево: без огромных матриц на плотной сетке)"""
    from mathutils.kdtree import KDTree
    kd = KDTree(len(pts))
    for i, q in enumerate(pts): kd.insert(q, i)
    kd.balance(); return np.array([kd.find(q)[2] for q in P])
def smooth(x, a, b):
    t = np.clip((np.asarray(x) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
