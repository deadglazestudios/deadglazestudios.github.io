# Коллектор под городом: место Drain Hosts. Выполняется внутри scene.py (место sewer),
# поэтому box, cyl, ball, N, M, cols, cur и остальное берутся оттуда.
# Камера в киоске смотрит по +Y. Киоск стоит на бровке (z = 0). Дальше поперёк кадра течёт канал: вода на z = -0.45, дно на -1.2.
# За каналом вторая бровка и дальняя стена: сводчатый тоннель с решёткой, сливная труба, из которой льётся, скобы к люку.
# Слой «lampL» один: рабочая лампа в решётке на дальней стене. Из люка сверху падает холодный столб света. Числа повторены в kiosk.js.
NEAR, FAR, BACK = 6.0, 13.0, 16.0              # край ближней бровки, край дальней, дальняя стена
WATER, BED = -.45, -1.2
LAMP_S = (-2.2, 15.72, 2.9)                    # рабочая лампа
HATCH = (-.6, 15.0)                            # люк в своде: x, y
SPRING, RV, VY = 3.4, (BACK - WALL) / 2, (BACK + WALL) / 2      # свод: пята, радиус, ось

# ---------- материалы ----------
def sbrick(name, ceil=False, slime=1.):
    """мокрый кирпич: тёмный, у воды зелёная слизь, по стенам потёки"""
    n = N(name); x, y, z = n.xyz(); cv = n.new('ShaderNodeCombineXYZ')
    if ceil: n.link(x, cv.inputs[0]); n.link(n.math('ADD', y, z), cv.inputs[1])
    else: n.link(n.math('ADD', x, y), cv.inputs[0]); n.link(z, cv.inputs[1])
    br = n.new('ShaderNodeTexBrick'); n.link(cv.outputs[0], br.inputs['Vector'])
    for k, v in (('Scale', 1), ('Mortar Size', .008), ('Mortar Smooth', .2), ('Brick Width', .25), ('Row Height', .075), ('Bias', .1)): br.inputs[k].default_value = v
    br.inputs['Color1'].default_value = hexc('5a3a2a'); br.inputs['Color2'].default_value = hexc('3e2c22'); br.inputs['Mortar'].default_value = hexc('1e1d18')
    big = n.noise(.6, 8); drip = n.noise(1.2, 7, stretch=(6, 6, .25)); f = n.noise(30, 4)
    c = n.mix(n.ramp(n.math('ADD', n.math('MULTIPLY', big, .6), n.math('MULTIPLY', drip, .4)), .35, .7), br.outputs['Color'], hexc('201a14'))
    wet = n.ramp(drip, .5, .66)
    if not ceil:
        sl = n.math('MULTIPLY', n.ramp(n.math('ADD', n.math('MULTIPLY', z, -1.4), n.math('MULTIPLY', big, .6)), -.2, .5), slime)      # слизь ниже 0.3 м
        c = n.mix(sl, c, n.mix(f, hexc('2c3420'), hexc('171d12'))); wet = n.math('MAXIMUM', wet, sl)
    c = n.mix(n.math('MULTIPLY', wet, .55), c, hexc('120e0a'))
    n.set('Base Color', c); r = n.new('ShaderNodeMapRange'); n.link(wet, r.inputs[0]); r.inputs[3].default_value = .8; r.inputs[4].default_value = .12; n.set('Roughness', r.outputs[0])
    n.bump(n.math('SUBTRACT', n.math('MULTIPLY', f, .3), n.math('MULTIPLY', n.math('SUBTRACT', 1, br.outputs['Fac']), .9)), .55, .01); return n.m

def water_mat():
    """чёрная вода канала: почти зеркало, мелкая рябь, на ней плёнка"""
    n = N('water'); a = n.noise(.9, 6); f = n.noise(9, 4, stretch=(1, .35, 1))
    n.set('Base Color', n.mix(n.ramp(a, .35, .7), hexc('0b0d09'), hexc('1a1a10'))); n.set('Roughness', n.math('ADD', .015, n.math('MULTIPLY', n.ramp(a, .55, .75), .2)))
    n.set('Specular IOR Level', .7); n.bump(n.math('ADD', f, n.math('MULTIPLY', a, .4)), .05, .01); n.aov(n.math('ADD', n.math('MULTIPLY', a, 0.), 1.)); return n.m

def grating():
    """решётчатый настил: дырки прозрачные"""
    n = N('grating'); x, y, z = n.xyz(); k = 1 / .05
    a = n.math('ABSOLUTE', n.math('SUBTRACT', n.math('FRACT', n.math('MULTIPLY', x, k)), .5)); b = n.math('ABSOLUTE', n.math('SUBTRACT', n.math('FRACT', n.math('MULTIPLY', y, k)), .5))
    n.set('Alpha', n.math('GREATER_THAN', n.math('MAXIMUM', a, b), .34)); n.set('Base Color', hexc('3a2c20')); n.set('Metallic', .7); n.set('Roughness', .55); return n.m

M.update(sbrick=sbrick('sbrick'), sceil=sbrick('sceil', True), sdry=sbrick('sdry', slime=0.), water=water_mat(), grating=grating(),
         pipe=worn('pipe', '4a3a2a', '2a2018', .7, 2, metal=.5), rail=worn('rail', '5a4a32', '2e2418', .6, 4, metal=.6),
         flow=plain('flow', '2a2a20', .05), foam=plain('foam', '6a6a5a', .6), bag=plain('bag', '0e0e0c', .25))

# ---------- коллектор ----------
cur[0] = 'out'
box((-16, WALL + .16, -.4), (16, NEAR, 0), M['quay'], 0)                                  # ближняя бровка
box((-16, FAR, -.4), (16, BACK, 0), M['quay'], 0)                                         # дальняя бровка
box((-16, NEAR - .3, BED - .2), (16, NEAR, -.4), M['sbrick'], 0); box((-16, FAR, BED - .2), (16, FAR + .3, -.4), M['sbrick'], 0)
box((-16, NEAR, BED - .3), (16, FAR, BED), M['sdry'], 0)                                  # дно
box((-16, NEAR, WATER - .02), (16, FAR, WATER), M['water'], 0)
box((-16, NEAR - .14, -.06), (16, NEAR, .02), M['steel'], .01); box((-16, FAR, -.06), (16, FAR + .14, .02), M['steel'], .01)      # стальной уголок по краям
# дальняя стена: тоннель слева, сливная труба, скобы к люку
TUN = (-8.6, -5.4, 3.1)                                                                   # x0, x1, высота арки
def wall_with_holes():
    xs = [-16, TUN[0], TUN[1], 16]
    box((-16, BACK, 0), (TUN[0], BACK + .5, SPRING + .2), M['sbrick'], 0); box((TUN[1], BACK, 0), (16, BACK + .5, SPRING + .2), M['sbrick'], 0)
    box((TUN[0], BACK, TUN[2]), (TUN[1], BACK + .5, SPRING + .2), M['sbrick'], 0)
wall_with_holes()
cx = (TUN[0] + TUN[1]) / 2
bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=(TUN[1] - TUN[0]) / 2, depth=6, location=(cx, BACK + 3.2, TUN[2] - (TUN[1] - TUN[0]) / 2), rotation=(math.pi / 2, 0, 0)); link(bpy.context.object, M['sbrick'])
box((TUN[0], BACK + .5, -.4), (TUN[1], BACK + 6, -.3), M['water'], 0); box((TUN[0] - .2, BACK + 6, -1), (TUN[1] + .2, BACK + 6.3, 4), M['black'], 0)
for i in range(15): cyl((TUN[0] + .1 + i * .214, BACK + .1, 0), (TUN[0] + .1 + i * .214, BACK + .1, TUN[2] - .05), .02, M['rail'], v=8)
for z in (.6, 1.7, 2.7): box((TUN[0], BACK + .05, z), (TUN[1], BACK + .15, z + .06), M['rail'], .005)
PX, PZ, PR = 1.7, .55, .72                                                                # сливная труба в стене, ниже бровки, из неё льётся
box((PX - 1.2, BACK - .02, -.4), (PX + 1.2, BACK + .02, 0), M['sbrick'], 0)
cyl((PX, BACK - .3, PZ), (PX, BACK + 2, PZ), PR + .08, M['pipe']); cyl((PX, BACK - .31, PZ), (PX, BACK + 2.1, PZ), PR, M['black'])
for k in range(6): a = k * math.pi / 5; cyl((PX - PR * math.cos(a), BACK - .33, PZ - PR * math.sin(a) * .2), (PX - PR * math.cos(a) * .8, BACK - .33, PZ + PR * math.sin(a)), .018, M['rail'], v=6)
box((PX - .5, BACK - .9, -.02), (PX + .5, BACK - .3, .02), M['flow'], 0)                 # струя по бровке и вниз в канал
box((PX - .45, FAR - .04, WATER), (PX + .45, FAR + .02, 0), M['flow'], 0)
for i in range(16): ball((PX + R(-.6, .6), FAR - R(.05, .7), WATER + .01), R(.05, .14), M['foam'], (1, 1, .25))
for i in range(int((SPRING + 5) / .35)):                                                 # скобы к люку
    z = .35 + i * .35; cyl((HATCH[0] - .22, BACK - .02, z), (HATCH[0] - .22, BACK - .2, z), .014, M['rail'], v=6); cyl((HATCH[0] + .22, BACK - .02, z), (HATCH[0] + .22, BACK - .2, z), .014, M['rail'], v=6); cyl((HATCH[0] - .22, BACK - .2, z), (HATCH[0] + .22, BACK - .2, z), .014, M['rail'], v=6)
# свод поперёк кадра с рёбрами, в своде шахта люка
def vault(x0, x1, mat, inset=0., th=.4, seg=40, hole=None):
    vs, fs = [], []
    for i in range(seg + 1):
        a = math.pi * i / seg; r = RV - inset; y, z = VY - r * math.cos(a), SPRING + r * math.sin(a)
        vs += [(x0, y, z), (x1, y, z)]
    fs = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(seg) if not (hole and hole[0] < (vs[2 * i][1] + vs[2 * i + 2][1]) / 2 < hole[1])]
    me = bpy.data.meshes.new('v'); me.from_pydata(vs, [], fs); o = bpy.data.objects.new('v', me); cols['out'].objects.link(o); me.materials.append(mat)
    if th: m = o.modifiers.new('s', 'SOLIDIFY'); m.thickness = th
    return o
vault(-16, HATCH[0] - .45, M['sceil']); vault(HATCH[0] + .45, 16, M['sceil']); vault(HATCH[0] - .45, HATCH[0] + .45, M['sceil'], hole=(HATCH[1] - .45, HATCH[1] + .45))
for x in (-12, -7.5, -3.2, 2.2, 6.8, 11.5): vault(x - .3, x + .3, M['sdry'], .22, .25)
box((-16, WALL, 3.0), (-15.6, BACK, SPRING + RV), M['sbrick'], 0); box((15.6, WALL, 3.0), (16, BACK, SPRING + RV), M['sbrick'], 0)
box((-16, WALL - .02, 3.1), (16, WALL + .16, SPRING + RV), M['sbrick'], 0)             # стена над киоском
hz = SPRING + math.sqrt(max(RV * RV - (HATCH[1] - VY) ** 2, 0))
cyl((HATCH[0], HATCH[1], hz - .3), (HATCH[0], HATCH[1], hz + 4), .45, M['sdry'], v=24)
cyl((HATCH[0], HATCH[1], hz + 4), (HATCH[0], HATCH[1], hz + 4.06), .44, plain('sky', '000000', .5, emit=1.4, ec='9fb4ad'))
# трубы, кабели, перила, мостик
cyl((-16, BACK - .35, 2.35), (16, BACK - .35, 2.35), .28, M['pipe']); cyl((-16, BACK - .25, 1.75), (16, BACK - .25, 1.75), .1, M['pipe'])
for x in (-14, -10, -6.2, -3.6, 4.2, 8, 12): box((x - .05, BACK - .65, 2.0), (x + .05, BACK, 2.1), M['rail'], .005)              # кронштейны трубы
sag((-16, BACK - .1, 3.0), (16, BACK - .1, 3.0), .25, .012, M['black']); sag((-16, BACK - .12, 3.15), (2, BACK - .12, 2.9), .35, .009, M['black'])
for i, x in enumerate(range(-14, 15, 2)):                                                # перила вдоль ближнего края, местами выломаны
    if i in (5, 6, 11): continue
    cyl((x, NEAR - .12, 0), (x, NEAR - .12, 1.0), .022, M['rail'], v=8)
    if i not in (4, 10): cyl((x, NEAR - .12, .98), (x + 2, NEAR - .12, .98), .02, M['rail'], v=8); cyl((x, NEAR - .12, .5), (x + 2, NEAR - .12, .5), .016, M['rail'], v=8)
cyl((-2.0, NEAR - .12, .98), (-1.3, NEAR + .3, .3), .02, M['rail'], v=8)                # погнутый кусок
BX = (-2.6, -1.6)                                                                         # мостик через канал
box((BX[0], NEAR, -.08), (BX[1], FAR, -.02), M['grating'], 0)
for xx in BX:
    box((xx - .03, NEAR, -.2), (xx + .03, FAR, -.02), M['rail'], .005)
    for y in (NEAR, (NEAR + FAR) / 2, FAR): cyl((xx, y, -.02), (xx, y, 1.0), .02, M['rail'], v=8)
    cyl((xx, NEAR, 1.0), (xx, FAR, 1.0), .02, M['rail'], v=8)
cyl(((BX[0] + BX[1]) / 2, (NEAR + FAR) / 2, BED), ((BX[0] + BX[1]) / 2, (NEAR + FAR) / 2, -.2), .08, M['rail'], v=10)
# хлам: мешки и бочка у киоска, бочка в воде, табличка
for x, y, s in ((-3.6, 4.2, .35), (-3.1, 4.5, .28), (-3.9, 4.75, .3), (3.2, 4.1, .32)): ball((x, y, s * .6), s, M['bag'], (1, .9, .7))
cyl((2.6, 4.6, 0), (2.6, 4.6, .88), .29, M['c1']); cyl((4.8, 10.6, WATER - .3), (5.3, 11.3, WATER + .12), .29, M['c2'])
card((0, 1820, 1500, 220), (-.4 + 3.4, BACK - .01, 3.55), 1.9, .28, M['stencil'], 0, 0)
cur[0] = 'in'
for x, y, sx, sy, sz in ((-.35, 3.1, .45, .12, .012), (.3, 3.05, .3, .1, .01)): ball((x, y, -.004), 1, M['water'], (sx, sy, sz))   # лужа у двери
cur[0] = 'out'

# ================= СВЕТ (коллектор) =================
lamp('POINT', 'lampL', (LAMP_S[0], LAMP_S[1] - .75, LAMP_S[2]), 1100, 'e6c48a', shadow_soft_size=.06)
cur[0] = 'lampL'; ball((LAMP_S[0], LAMP_S[1] - .75, LAMP_S[2]), .06, plain('bulb', '402010', .5, emit=55, ec='ffb868')).visible_shadow = False
bl = cols['lampL'].objects[-1]; bl.visible_diffuse = False
cur[0] = 'out'
ly = LAMP_S[1] - .75                                                                     # лампа на кронштейне перед трубами
cyl((LAMP_S[0], BACK, LAMP_S[2] + .2), (LAMP_S[0], ly, LAMP_S[2] + .2), .02, M['rail'], v=8); cyl((LAMP_S[0], ly, LAMP_S[2] + .2), (LAMP_S[0], ly, LAMP_S[2] + .1), .02, M['rail'], v=8)
cyl((LAMP_S[0], ly, LAMP_S[2] + .12), (LAMP_S[0], ly, LAMP_S[2] + .04), .07, M['dark'], .1, 16)
for k in range(4): a = k * math.pi / 4; cyl((LAMP_S[0] + .08 * math.cos(a), ly + .08 * math.sin(a), LAMP_S[2] + .05), (LAMP_S[0] + .08 * math.cos(a), ly + .08 * math.sin(a), LAMP_S[2] - .1), .005, M['rail'], v=5)
sag((LAMP_S[0], BACK - .05, LAMP_S[2] + .3), (LAMP_S[0] + 3, BACK - .1, 3.1), .2, .008, M['black'])
lamp('SPOT', 'restL', (HATCH[0], HATCH[1], hz + 3.5), 6000, 'b4ccc4', (HATCH[0], HATCH[1] - .4, 0), spot_size=math.radians(22), spot_blend=.6, shadow_soft_size=.2)
lamp('AREA', 'restL', (14, 9.5, 2.4), 600, '8fa8a0', (0, 9.5, 0), size=2.5)                # отсвет из бокового тоннеля
lamp('AREA', 'restL', (0, 9.5, 8.5), 60, '9db2aa', (0, 9.5, 0), size=8)
wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True; nt = wd.node_tree; bg = nt.nodes['Background']; bg.inputs[0].default_value = (.004, .005, .0045, 1)
