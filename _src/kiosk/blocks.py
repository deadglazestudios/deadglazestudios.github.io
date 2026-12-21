# Двор панельных девятиэтажек зимней ночью: место Feeding Dead. Выполняется внутри scene.py (место blocks),
# поэтому box, cyl, ball, N, M, cols, cur и остальное берутся оттуда.
# Камера в киоске смотрит по +Y. Дом A стоит напротив (фасад y = 38), дом B слева (фасад x = -14), гаражи справа.
# Слой «lampL» здесь один: керосиновая лампа в единственном живом окне (дом A, 2-й этаж). Числа повторены в kiosk.js.
from mathutils import noise as mnoise

BAY, FL, PL = 3.0, 2.8, 1.0                      # шаг окон, высота этажа, цоколь
WW, WH, SILL = 1.45, 1.45, .85                   # окно и высота подоконника над полом
SNOW = hexc('c3c5c0')
LIT_X, LIT_Y, LIT_F = 2.5, 38.0, 1               # живое окно: центр по x, фасад, этаж (0 = первый)

# ---------- материалы ----------
def topsnow(n, c, k=1.):
    """снег на всём, что смотрит вверх"""
    s = n.new('ShaderNodeSeparateXYZ'); n.link(n.pos.node.outputs['Normal'], s.inputs[0])
    f = n.ramp(n.math('ADD', s.outputs[2], n.math('MULTIPLY', n.noise(7, 6), .3)), .72, .8)
    if k != 1: f = n.math('MULTIPLY', f, k)
    return n.mix(f, c, SNOW), f

def coat(name, c1, c2, scale=3., rough=.75, metal=0., rust=.25, k=1., c3='4a2a16'):
    """краска или голый материал: пятна, потёки, ржавчина, сверху снег"""
    n = N(name); a = n.noise(scale); d = n.noise(2.2, 6, stretch=(3, 3, .35)); f = n.noise(scale * 8)
    c = n.mix(n.ramp(d, .35, .7), hexc(c1), hexc(c2))
    c = n.mix(n.ramp(n.math('ADD', n.math('MULTIPLY', a, .75), n.math('MULTIPLY', f, .25)), .72 - rust * .42, .78 - rust * .42), c, hexc(c3))
    c, s = topsnow(n, c, k); n.set('Base Color', c); n.set('Roughness', rough); n.set('Metallic', n.math('MULTIPLY', n.math('SUBTRACT', 1, s), metal))
    n.bump(n.math('ADD', a, n.math('MULTIPLY', f, .5)), .3, .006); return n.m

def panel_mat(name, c1='8d897e', c2='625f56'):
    """бетонные панели: швы по сетке окон, каждая панель своего оттенка, потёки"""
    n = N(name); x, y, z = n.xyz(); u = n.math('ADD', x, y); v = n.math('SUBTRACT', z, PL)
    fu = n.math('FRACT', n.math('DIVIDE', u, BAY)); fv = n.math('FRACT', n.math('DIVIDE', v, FL))
    edge = lambda f, s: n.math('LESS_THAN', n.math('MULTIPLY', n.math('MINIMUM', f, n.math('SUBTRACT', 1, f)), s), .02)
    seam = n.math('MAXIMUM', edge(fu, BAY), edge(fv, FL))
    cell = n.new('ShaderNodeCombineXYZ'); n.link(n.math('FLOOR', n.math('DIVIDE', u, BAY)), cell.inputs[0]); n.link(n.math('FLOOR', n.math('DIVIDE', v, FL)), cell.inputs[1])
    tone = n.noise(.731, 2, vec=cell.outputs[0]); big = n.noise(.35, 6); drip = n.noise(1.1, 7, stretch=(7, 7, .22)); f = n.noise(28, 4)
    c = n.mix(n.ramp(n.math('ADD', n.math('MULTIPLY', tone, .65), n.math('MULTIPLY', big, .35)), .3, .72), hexc(c2), hexc(c1))
    c = n.mix(n.math('MULTIPLY', n.ramp(drip, .52, .74), .75), c, hexc('2a251e'))
    c = n.mix(seam, c, hexc('1b1915'))
    c, s = topsnow(n, c); n.set('Base Color', c); n.set('Roughness', .92)
    n.bump(n.math('SUBTRACT', n.math('MULTIPLY', f, .3), seam), .5, .01); return n.m

def far_mat(name):
    """дальний фасад одной картинкой: сетка тёмных окон, на отливах снег"""
    n = N(name); x, y, z = n.xyz(); u = n.math('ADD', x, y); v = n.math('SUBTRACT', z, PL)
    fu = n.math('FRACT', n.math('DIVIDE', u, BAY)); fv = n.math('MULTIPLY', n.math('FRACT', n.math('DIVIDE', v, FL)), FL)
    wu = n.math('LESS_THAN', n.math('ABSOLUTE', n.math('SUBTRACT', fu, .5)), WW / 2 / BAY)
    up = n.math('GREATER_THAN', v, 0.)
    win = n.math('MULTIPLY', n.math('MULTIPLY', wu, up), n.math('MULTIPLY', n.math('GREATER_THAN', fv, SILL), n.math('LESS_THAN', fv, SILL + WH)))
    sill = n.math('MULTIPLY', n.math('MULTIPLY', n.math('LESS_THAN', n.math('ABSOLUTE', n.math('SUBTRACT', fu, .5)), (WW / 2 + .07) / BAY), up), n.math('MULTIPLY', n.math('GREATER_THAN', fv, SILL - .07), n.math('LESS_THAN', fv, SILL)))
    cell = n.new('ShaderNodeCombineXYZ'); n.link(n.math('FLOOR', n.math('DIVIDE', u, BAY)), cell.inputs[0]); n.link(n.math('FLOOR', n.math('DIVIDE', v, FL)), cell.inputs[1])
    r = n.noise(1.37, 2, vec=cell.outputs[0]); big = n.noise(.3, 5)
    wall = n.mix(n.ramp(big, .3, .7), hexc('5f5c54'), hexc('817d72')); glass = n.mix(n.ramp(r, .35, .75), hexc('060607'), hexc('1a140f'))
    c = n.mix(win, wall, glass); c = n.mix(sill, c, SNOW); c, s = topsnow(n, c)
    n.set('Base Color', c); rr = n.new('ShaderNodeMapRange'); n.link(win, rr.inputs[0]); rr.inputs[3].default_value = .9; rr.inputs[4].default_value = .12; n.set('Roughness', rr.outputs[0]); return n.m

def winglass():
    """стекло тёмного окна: каждое чуть своё, кое-где за ним штора"""
    n = N('winglass'); r = n.new('ShaderNodeObjectInfo').outputs['Random']
    c = n.mix(n.ramp(r, .2, .9), hexc('040405'), hexc('120f0c')); c = n.mix(n.math('GREATER_THAN', r, .8), c, hexc('2a1a10'))
    n.set('Base Color', c); m = n.new('ShaderNodeMapRange'); n.link(r, m.inputs[0]); m.inputs[3].default_value = .03; m.inputs[4].default_value = .3; n.set('Roughness', m.outputs[0]); return n.m

def snow_mat(name='snow'):
    n = N(name); a = n.noise(1.2, 8); f = n.noise(40, 4)
    n.set('Base Color', n.mix(n.ramp(a, .3, .8), hexc('b4b6b0'), hexc('cfd1cc'))); n.set('Roughness', .72)
    n.bump(n.math('ADD', a, n.math('MULTIPLY', f, .4)), .3, .02); return n.m

def snow_ground():
    """снег во дворе: свежий, тропинка от киоска к подъезду, на ней наледь (она же «мокрое» для отражений), искры"""
    n = N('snowground'); x, y, z = n.xyz()
    big = n.noise(.09, 5); mid = n.noise(.8, 8); fine = n.noise(38, 4)
    cx = n.math('ADD', n.math('ADD', n.math('MULTIPLY', y, -.012), -.15), n.math('MULTIPLY', n.math('SINE', n.math('MULTIPLY', y, .11)), .55))
    w = n.math('ADD', .55, n.math('MULTIPLY', n.noise(.6, 4), .45))
    r = n.math('DIVIDE', n.math('ABSOLUTE', n.math('SUBTRACT', x, cx)), w)
    path = n.math('MULTIPLY', n.math('SUBTRACT', 1, n.ramp(r, .7, 1.15)), n.ramp(n.math('SUBTRACT', 37, y), 0, 1.5))
    ice = n.math('MULTIPLY', path, n.ramp(n.noise(.55, 6), .54, .6))
    vo = n.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 170; n.link(n.pos, vo.inputs['Vector'])
    glint = n.math('MULTIPLY', n.math('LESS_THAN', vo.outputs['Distance'], .09), n.math('SUBTRACT', 1, path))
    fresh = n.mix(n.ramp(n.math('ADD', n.math('MULTIPLY', big, .6), n.math('MULTIPLY', mid, .4)), .3, .75), hexc('b2b4ae'), hexc('d2d4cf'))
    trod = n.mix(n.ramp(mid, .35, .7), hexc('6d6a62'), hexc('9a978e'))
    c = n.mix(path, fresh, trod); c = n.mix(ice, c, hexc('3a3b39'))
    n.set('Base Color', c)
    rr = n.new('ShaderNodeMapRange'); n.link(n.math('MAXIMUM', n.math('MULTIPLY', path, .45), n.math('MAXIMUM', ice, glint)), rr.inputs[0]); rr.inputs[3].default_value = .75; rr.inputs[4].default_value = .04; n.set('Roughness', rr.outputs[0])
    v2 = n.new('ShaderNodeTexVoronoi'); v2.inputs['Scale'].default_value = 3.4; n.link(n.pos, v2.inputs['Vector'])
    pits = n.math('MULTIPLY', n.ramp(v2.outputs['Distance'], .05, .3), path)
    n.bump(n.math('ADD', n.math('ADD', n.math('MULTIPLY', mid, .5), n.math('MULTIPLY', fine, .25)), n.math('MULTIPLY', pits, .4)), .45, .03)
    n.aov(n.math('ADD', n.math('MULTIPLY', ice, .85), n.math('MULTIPLY', path, .1))); return n.m

M.update(panel=panel_mat('panel'), plinth=panel_mat('plinth', '5e5a51', '3d3a34'), far=far_mat('far'), winglass=winglass(), snow=snow_mat(), ground=snow_ground(),
         sill=coat('sill', 'a29d92', '6e6a61', 4, .8), wframe=coat('wframe', 'a39c8a', '6a6356', 5, .7, rust=.12),
         bal1=coat('bal1', '5c6a58', '3a4438', 3, .7, .3, .45), bal2=coat('bal2', '7a6a4e', '4d4231', 3, .7, .3, .4), bal3=coat('bal3', '8b8679', '5a564c', 3, .7, .3, .35),
         garwall=coat('garwall', '5f5247', '3b332b', 2, .9, rust=.1), g1=coat('g1', '4a5844', '2e382b', 3, .6, .4, .7), g2=coat('g2', '62452f', '3c2a1c', 3, .6, .4, .7),
         g3=coat('g3', '6a6a64', '44443f', 3, .6, .4, .75), g4=coat('g4', '6e2f1f', '421b12', 3, .6, .4, .65),
         car1=coat('car1', '6a2a1e', '40180f', 2, .35, .5, .35), car2=coat('car2', 'a3977a', '6e654f', 2, .35, .5, .3), swing=coat('swing', '7a3a22', '4a2414', 3, .6, .3, .6),
         bark=coat('bark', '2e2a25', '1a1714', 6, .9, k=.85), conc=coat('conc', '6c695f', '45423b', 3, .9), clear=glass_mat('clear', .45, '6b5a3c', .3),
         room=coat('room', '7d6446', '563f2b', 5, .9, k=0), cloth=plain('cloth', '4a2416', .95), coat_=plain('coat_', '0c0b0a', .9))

# ---------- панельный дом ----------
def block(x0, y0, rot, nb, floors=9, depth=12., doors=(), lit=None, detail=4, upto=None, balc=.3, seed=1):
    """Фасад в плоскости y = 0 смотрит на -Y и тянется по +X на nb пролётов; дом ставится в (x0, y0) с поворотом rot.
    Окна, балконы и подъезды строятся только у первых upto пролётов на нижних detail этажах, выше и дальше фасад одной картинкой."""
    rnd = random.Random(seed); before = set(bpy.data.objects); L = nb * BAY; H = PL + floors * FL; T = .3; P = M['panel']
    upto = nb if upto is None else upto; xd = upto * BAY; zd = PL + detail * FL
    box((0, 3.5, 0), (L, depth, H), M['black'], 0)                                   # нутро дома (живая комната стоит перед ним)
    for xe in (0, L - .3): box((xe, 0, 0), (xe + .3, depth, H), P, 0)                  # глухие торцы
    box((0, 0, H - .1), (L, depth, H), P, 0)
    box((0, 0, zd), (xd, T, H), M['far'], 0); box((xd, 0, 0), (L, T, H), M['far'], 0)
    box((-.2, -.1, H), (L + .2, T + .1, H + .7), P, 0)                                # парапет
    for i in range(upto):
        a0, a1 = i * BAY, (i + 1) * BAY; cx = a0 + BAY / 2
        if i in doors:                                                                # подъезд: дверь, козырёк, ступени, окна лестницы между этажами
            box((a0, 0, 0), (cx - .65, T + .05, 2.3), M['plinth'], 0); box((cx + .65, 0, 0), (a1, T + .05, 2.3), M['plinth'], 0)
            box((cx - .6, .22, 0), (cx + .6, .26, 2.25), M['g1'], .01)
            box((cx - 1.25, -1.6, 2.62), (cx + 1.25, .05, 2.8), P, .02); box((cx - 1.22, -1.57, 2.8), (cx + 1.22, 0, 2.98), M['snow'], .09)
            box((cx - .9, -1.1, 0), (cx + .9, 0, .16), P, .01); cyl((cx, -.25, 2.6), (cx, -.25, 2.5), .09, M['dark'])
            lo = 2.3
            for k in range(detail - 1):
                a = PL + (k + .5) * FL + .8; b = a + 1.1
                box((a0, 0, lo), (a1, T, a), P, 0); box((a0, 0, a), (cx - .45, T, b), P, 0); box((cx + .45, 0, a), (a1, T, b), P, 0)
                window(cx, a, b, .9, 'broken' if rnd.random() < .15 else 'glass', rnd); lo = b
            box((a0, 0, lo), (a1, T, zd), P, 0); continue
        box((a0, 0, 0), (a1, T + .05, PL), M['plinth'], 0)
        if rnd.random() < .5: box((cx - .3, -.01, .35), (cx + .3, .02, .6), M['black'], 0)         # продух в подвал
        for f in range(detail):
            z = PL + f * FL; a, b = z + SILL, z + SILL + WH
            box((a0, 0, z), (a1, T, a), P, 0); box((a0, 0, b), (a1, T, z + FL), P, 0)
            box((a0, 0, a), (cx - WW / 2, T, b), P, 0); box((cx + WW / 2, 0, a), (a1, T, b), P, 0)
            kind = 'lit' if lit == (i, f) else ('broken' if rnd.random() < .06 else 'glass')
            window(cx, a, b, WW, kind, rnd)
            if f >= 1 and kind != 'lit' and rnd.random() < balc: balcony(cx, z, rnd)
    e = bpy.data.objects.new('e', None); cols['out'].objects.link(e)
    for o in set(bpy.data.objects) - before - {e}:
        if o.parent is None: o.parent = e
    e.location = (x0, y0, 0); e.rotation_euler = (0, 0, rot); return e

def window(cx, a, b, w, kind, rnd):
    box((cx - w / 2 - .07, -.12, a - .05), (cx + w / 2 + .07, .14, a), M['sill'], .01)          # отлив, на нём снег
    if kind == 'broken':
        box((cx - w / 2, .45, a), (cx + w / 2, .5, b), M['black'], 0)
        for k in range(3): box((cx - w / 2 + k * .3, .14, a), (cx - w / 2 + k * .3 + rnd.uniform(.08, .25), .16, a + rnd.uniform(.15, .5)), M['winglass'], 0)
    else: box((cx - w / 2, .14, a), (cx + w / 2, .16, b), M['clear' if kind == 'lit' else 'winglass'], 0)
    box((cx - w * .18 - .03, .1, a), (cx - w * .18 + .03, .14, b), M['wframe'], 0); box((cx - w / 2, .1, a + (b - a) * .7), (cx + w / 2, .14, a + (b - a) * .7 + .05), M['wframe'], 0)
    box((cx - w / 2, .1, a), (cx + w / 2, .14, a + .05), M['wframe'], 0)

def balcony(cx, z, rnd):
    m = M[rnd.choice(('bal1', 'bal2', 'bal3'))]
    box((cx - 1.35, -1.1, z - .04), (cx + 1.35, 0, z + .1), M['panel'], .01)
    box((cx - 1.35, -1.12, z + .1), (cx + 1.35, -1.05, z + 1.08), m, .01)
    for s in (-1, 1): box((cx + s * 1.35 - .03, -1.12, z + .1), (cx + s * 1.35 + .03, 0, z + 1.08), m, .01)
    if rnd.random() < .55:                                                              # застеклённый балкон
        box((cx - 1.33, -1.08, z + 1.08), (cx + 1.33, -1.06, z + 2.5), M['winglass'], 0)
        for k in range(5): box((cx - 1.35 + k * .675 - .025, -1.11, z + 1.08), (cx - 1.35 + k * .675 + .025, -1.03, z + 2.5), M['wframe'], 0)
        box((cx - 1.4, -1.16, z + 2.5), (cx + 1.4, 0, z + 2.6), M['bal3'], .01)
    elif rnd.random() < .5:                                                             # хлам
        box((cx - 1.1, -.9, z + .1), (cx - .4, -.3, z + .7), M['wood'], .01, (0, 0, rnd.uniform(-.3, .3)))

# ---------- двор ----------
def car(x, y, rot, m):
    before = set(bpy.data.objects); m = M[m]
    box((-1.95, -.8, .3), (1.95, .8, .9), m, .1); box((-.95, -.72, .9), (.75, .72, 1.4), m, .12)
    for s in (-1, 1): box((-.88, s * .73 - .01, .95), (.68, s * .73 + .01, 1.34), M['winglass'], 0)
    box((.74, -.64, .94), (.79, .64, 1.34), M['winglass'], 0, (0, -.5, 0)); box((-1.0, -.64, .94), (-.95, .64, 1.34), M['winglass'], 0, (0, .4, 0))
    for sx in (-1.25, 1.25):
        for sy in (-.8, .62): cyl((sx, sy, .3), (sx, sy + .18, .3), .3, M['rubber'])
    box((-.92, -.7, 1.4), (.72, .7, 1.62), M['snow'], .11); box((.8, -.78, .9), (1.94, .78, 1.08), M['snow'], .1); box((-1.94, -.78, .9), (-1.0, .78, 1.06), M['snow'], .1)
    ball((0, 0, 0), 1, M['snow'], (2.3, 1.15, .32))
    e = bpy.data.objects.new('e', None); cols['out'].objects.link(e)
    for o in set(bpy.data.objects) - before - {e}: o.parent = e
    e.location = (x, y, 0); e.rotation_euler = (0, 0, rot)

def garages(x0, y0, n):
    for i in range(n):
        a = x0 + i * 3.3; m = M['g%d' % (1 + (i * 3) % 4)]
        box((a, y0, 0), (a + 3.3, y0 + 6, 2.35), M['garwall'], .01)
        box((a + .35, y0 - .04, .05), (a + 1.63, y0, 2.05), m, .005); box((a + 1.67, y0 - .04, .05), (a + 2.95, y0, 2.05), m, .005)
        box((a + 1.55, y0 - .09, 1.0), (a + 1.75, y0 - .04, 1.2), M['steel'], .005)
        box((a - .05, y0 - .3, 2.35), (a + 3.35, y0 + 6.1, 2.43), M['steel'], .005)
        box((a + .02, y0 - .26, 2.43), (a + 3.28, y0 + 6, 2.66), M['snow'], .1)
        ball((a + 1.65, y0 - .3, 0), 1, M['snow'], (1.5, .55, .28 + .1 * (i % 2)))

def tree(x, y, h, seed):
    rnd = random.Random(seed)
    def br(p, d, L, r, depth):
        q = p + d * L; cyl(p, q, r, M['bark'], r * .72, 6)
        if depth == 0 or r < .014: return
        for k in range(2 if depth > 3 else rnd.randint(2, 3)):
            nd = (d * 1.4 + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-.2, .7)))).normalized()
            br(p.lerp(q, rnd.uniform(.45, 1.)), nd, L * rnd.uniform(.5, .72), r * .66, depth - 1)
    br(Vector((x, y, -.1)), Vector((rnd.uniform(-.05, .05), rnd.uniform(-.05, .05), 1)).normalized(), h * .42, .17 * h / 13, 6)

cur[0] = 'out'
# земля: сетка с сугробами рядом, плоский снег дальше
box((-400, WALL + .16, -.4), (400, 900, -.06), M['ground'], 0)
def drift(x, y, segs):
    h = 0.
    for ax, ay, bx_, by_, r, hh in segs:
        dx, dy = bx_ - ax, by_ - ay; t = max(0., min(1., ((x - ax) * dx + (y - ay) * dy) / max(dx * dx + dy * dy, 1e-6)))
        d2 = (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2; h += hh * math.exp(-d2 / (r * r))
    return h
DRIFTS = [(-5, 37.4, 45, 37.4, 1.2, .5), (-13.6, 14, -13.6, 34, 1.0, .45), (3.8, 11.5, 24, 11.5, .7, .25), (3.7, 12, 3.7, 18, .8, .4),
          (-4.2, 3.6, -1.15, 3.6, .55, .28), (.85, 3.6, 4.6, 3.6, .55, .3), (-1.4, 14.5, -1.4, 14.5, .6, .25), (-7.5, 11.5, -5, 11.5, .9, .35)]
def ground_h(x, y):
    h = .08 + .05 * mnoise.noise(Vector((x * .16, y * .16, .5))) + .02 * mnoise.noise(Vector((x * .8, y * .8, 2.5))) + drift(x, y, DRIFTS)
    cx = -.012 * y - .15 + .55 * math.sin(y * .11); d = abs(x - cx)
    if y < 37: h *= min(1., max(0., (d - .45) / .7)) ** 1.5 * .9 + .1
    return h - .03
GX, GY, ST = (-40, 40), (WALL + .16, 60), .25
nx, ny = int((GX[1] - GX[0]) / ST) + 1, int((GY[1] - GY[0]) / ST) + 1
vs = [(GX[0] + i * ST, GY[0] + j * ST, ground_h(GX[0] + i * ST, GY[0] + j * ST)) for j in range(ny) for i in range(nx)]
fs = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)]
me = bpy.data.meshes.new('snow'); me.from_pydata(vs, [], fs); me.materials.append(M['ground'])
for p in me.polygons: p.use_smooth = True
cols['out'].objects.link(bpy.data.objects.new('snow', me))

# дома: A напротив, B слева, дальние за просветом
block(-5, LIT_Y, 0, 28, doors=(1, 9), lit=(int((LIT_X + 5) // BAY), LIT_F), upto=15, seed=3)
block(-14, 14, math.pi / 2, 7, doors=(3,), detail=3, seed=5)                           # фасад смотрит на +X, тянется от y = 14 до y = 35
box((-140, 200, 0), (-10, 212, PL + 9 * FL), M['far'], 0); box((-140.2, 199.9, PL + 9 * FL), (-9.8, 212, PL + 9 * FL + .7), M['panel'], 0)
box((-155, 150, 0), (-60, 162, PL + 9 * FL), M['far'], 0); box((-30, 260, 0), (20, 272, PL + 16 * FL), M['far'], 0)

# живое окно: комната с тёплым светом и человек с винтовкой
lx0, lz = LIT_X, PL + LIT_F * FL
box((lx0 - 1.6, LIT_Y + .3, lz - .05), (lx0 + 1.6, LIT_Y + 3.4, lz), M['room'], 0); box((lx0 - 1.6, LIT_Y + 3.3, lz), (lx0 + 1.6, LIT_Y + 3.4, lz + FL), M['room'], 0)
box((lx0 - 1.6, LIT_Y + .3, lz + FL - .1), (lx0 + 1.6, LIT_Y + 3.4, lz + FL), M['room'], 0)
for s in (-1, 1): box((lx0 + s * 1.6 - .05, LIT_Y + .3, lz), (lx0 + s * 1.6 + .05, LIT_Y + 3.4, lz + FL), M['room'], 0)
box((lx0 + .25, LIT_Y + .4, lz + .5), (lx0 + .8, LIT_Y + .46, lz + FL - .15), M['cloth'], .01)            # штора
px, py = lx0 - .22, LIT_Y + 1.0
cyl((px, py, lz + .9), (px, py, lz + 1.45), .19, M['coat_'], .22); ball((px, py, lz + 1.4), .25, M['coat_'], (1, .75, .45))
cyl((px, py, lz + 1.45), (px, py, lz + 1.55), .07, M['coat_']); ball((px, py, lz + 1.66), .115, M['coat_'], (1, 1, 1.1))
ball((px, py + .01, lz + 1.75), .15, M['coat_'], (1.05, 1.05, .62)); ball((px - .14, py, lz + 1.64), .06, M['coat_'], (.6, 1, 1.4)); ball((px + .14, py, lz + 1.64), .06, M['coat_'], (.6, 1, 1.4))
rf = (Vector((px + .28, py - .12, lz + .95)), Vector((px - .42, py - .16, lz + 2.02)))                   # винтовка наискось, ствол вверх
cyl(rf[0], rf[0].lerp(rf[1], .38), .045, M['wood']); cyl(rf[0].lerp(rf[1], .38), rf[1], .016, M['black']); cyl(rf[0].lerp(rf[1], .3) + Vector((0, 0, .07)), rf[0].lerp(rf[1], .5) + Vector((0, 0, .07)), .022, M['black'])
for s in (-1, 1): cyl((px + s * .2, py, lz + 1.42), (px + s * .05 + .05, py - .2, lz + 1.15 + s * .15), .06, M['coat_'])

# двор: подъезд B, фонарь, качели, грибок с песочницей, лавка, машины, баки, гаражи, деревья
cyl((-1.4, 14.5, 0), (-1.4, 14.5, 7.4), .14, M['conc'], .085, 10); cyl((-1.4, 14.5, 7.2), (-.3, 14.5, 7.55), .045, M['steel'], v=8)
box((-.55, 14.38, 7.45), (-.05, 14.62, 7.62), M['dark'], .02)
sx_, sy_ = -3.4, 21.0
for xe in (sx_ - 1.1, sx_ + 1.1):
    for s in (-1, 1): cyl((xe, sy_ + s * .75, -.1), (xe, sy_, 2.3), .045, M['swing'], v=10)
cyl((sx_ - 1.15, sy_, 2.3), (sx_ + 1.15, sy_, 2.3), .05, M['swing'], v=10)
for s in (-1, 1): cyl((sx_ + s * .3, sy_, 2.28), (sx_ + s * .3 + .05, sy_ + .1, .55), .012, M['steel'], v=6)
box((sx_ - .38, sy_ - .05, .5), (sx_ + .38, sy_ + .25, .56), M['wood'], .01, (.18, 0, 0)); box((sx_ - .36, sy_ - .03, .56), (sx_ + .36, sy_ + .22, .6), M['snow'], .02, (.18, 0, 0))
gx, gy = 2.3, 19.5
cyl((gx, gy, -.1), (gx, gy, 2.05), .07, M['swing'], v=10)
bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=1.35, radius2=.08, depth=.55, location=(gx, gy, 2.25)); link(bpy.context.object, M['g4'])
bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=1.25, radius2=.05, depth=.4, location=(gx, gy, 2.5)); link(bpy.context.object, M['snow'])
box((gx - 1.2, gy - 1.2, -.05), (gx + 1.2, gy - 1.08, .3), M['wood'], .01); box((gx - 1.2, gy + 1.08, -.05), (gx + 1.2, gy + 1.2, .3), M['wood'], .01)
box((gx - 1.2, gy - 1.2, -.05), (gx - 1.08, gy + 1.2, .3), M['wood'], .01); box((gx + 1.08, gy - 1.2, -.05), (gx + 1.2, gy + 1.2, .3), M['wood'], .01)
ball((gx, gy, .1), 1, M['snow'], (1.15, 1.15, .32))
bx_, by_ = -3.3, 36.3                                                                      # лавка у подъезда A
for s in (-1, 1): box((bx_ + s * .75 - .04, by_ - .2, 0), (bx_ + s * .75 + .04, by_ + .2, .45), M['conc'], .01)
box((bx_ - .95, by_ - .22, .45), (bx_ + .95, by_ + .22, .5), M['wood'], .01); box((bx_ - .95, by_ + .18, .5), (bx_ + .95, by_ + .23, .9), M['wood'], .01)
box((bx_ - .93, by_ - .2, .5), (bx_ + .93, by_ + .17, .64), M['snow'], .05)
car(5.4, 33.6, .04, 'car1'); car(-10.6, 29.0, math.pi / 2 + .06, 'car2')
for i in range(3): box((-8.3 + i * 1.15, 11.0, 0), (-7.3 + i * 1.15, 11.9, 1.1), M[('g1', 'g3', 'g4')[i]], .02); box((-8.32 + i * 1.15, 10.98, 1.1), (-7.28 + i * 1.15, 11.92, 1.28), M['snow'], .06)
garages(4.0, 12.0, 6)
tree(1.2, 27.5, 13, 11); tree(-8.6, 18.6, 15, 12); tree(11.5, 24.5, 12, 13); tree(-11.2, 34.5, 14, 14); tree(16, 30, 13, 15)

# в киоск через открытую дверь надуло снега
cur[0] = 'in'
for x, y, sx, sy, sz in ((-.35, 3.12, .55, .13, .045), (.25, 3.1, .3, .1, .03), (-.8, 3.14, .18, .08, .035)): ball((x, y, -.015), 1, M['snow'], (sx, sy, sz))
cur[0] = 'out'

# ================= СВЕТ (блоки) =================
lamp('POINT', 'lampL', (LIT_X + 1.25, LIT_Y + .7, PL + LIT_F * FL + 1.25), 55, 'ffa04a', shadow_soft_size=.05)
cur[0] = 'lampL'; ball((LIT_X + 1.25, LIT_Y + .7, PL + LIT_F * FL + 1.25), .03, plain('bulb', '402010', .5, emit=40, ec='ffb060')); cur[0] = 'out'
lamp('SUN', 'restL', (0, 0, 50), .09, 'd2d6d6', angle=math.radians(1.5)).rotation_euler = Vector((.55, -1, -.5)).to_track_quat('-Z', 'Y').to_euler()   # луна за облаками, сзади слева
wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True; nt = wd.node_tree; bg = nt.nodes['Background']
g = nt.nodes.new('ShaderNodeTexCoord'); sp = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(g.outputs['Generated'], sp.inputs[0])
rp = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(sp.outputs[2], rp.inputs[0]); e = rp.color_ramp.elements
e[0].position = 0; e[0].color = (.034, .034, .031, 1); e[1].position = .4; e[1].color = (.0075, .0078, .0078, 1); m = e.new(.08); m.color = (.02, .0205, .019, 1)
cl = nt.nodes.new('ShaderNodeTexNoise'); cl.inputs['Scale'].default_value = 3; cl.inputs['Detail'].default_value = 8; mp = nt.nodes.new('ShaderNodeVectorMath'); mp.operation = 'MULTIPLY'; mp.inputs[1].default_value = (1, 1, 5)
nt.links.new(g.outputs['Generated'], mp.inputs[0]); nt.links.new(mp.outputs[0], cl.inputs['Vector'])
mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = .55; nt.links.new(rp.outputs[0], mx.inputs[6]); nt.links.new(cl.outputs['Fac'], mx.inputs[7]); nt.links.new(mx.outputs[2], bg.inputs[0])
