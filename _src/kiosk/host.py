# Носитель (Drain Hosts) для киоска в коллекторе: суставы -> тело -> кадры в атлас.
#   blender -b --factory-startup -P _src/kiosk/host.py -- ПАПКА [test|full]
# Прямоходящий человек: две ноги, две руки. Из ближнего плеча, из прорванной кожи, лезет пучок червей с загнутыми кончиками.
# Под кожей вдоль хребта валик, по которому бежит волна. Испугавшись, носитель откидывается назад, и черви вылезают во всю длину и извиваются.
# Три силуэта: Подтёк (низкий, сутулый, длинные предплечья), Сводник (длинный, худой, плечи вверх, голова втянута), Сгусток (тяжёлый, горб на один бок).
# В киоске ходит Подтёк с руками обычной длины (WALK). На кадр четыре серых слоя, как у morph.py: свет сверху, спереди (из киоска), сзади (лампа) и маска.
# host_portrait.py берёт отсюда тело (HOST_LIB = True перед exec), ничего не считая.
import bpy, sys, math, os
import numpy as np
from mathutils import Vector as V, Matrix, noise
HERE = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index('-P') + 1]))
_M = {'__name__': 'morph', 'MORPH_LIB': True}; exec(open(os.path.join(HERE, 'morph.py'), encoding='utf-8').read(), _M)
cap, ell, build, mat = _M['cap'], _M['ell'], _M['build'], _M['mat']
S, C, PI = math.sin, math.cos, math.pi
CW, CH, COLS = 256, 384, 10                      # ячейка атласа в пикселях
SPAN = 1.6                                       # ширина ячейки в метрах, высота SPAN * CH / CW = 2.4 м
FOOT = .1                                        # подошва на 0.1 м выше низа ячейки; центр ячейки по x = опорная точка

def materials():
    m = _M['materials'](); m['worm'] = mat('worm', .75, .95, 16, .22, .35); m['boot'] = mat('boot', .02, .06, 5, .45, .2); return m

# ---------- силуэты ----------
SEEP = dict(h=.94, w=1., arm=1.28, shrug=0., neck=1., hump=0., belly=0.)          # Подтёк
VAULT = dict(h=1.17, w=.72, arm=1.18, shrug=.11, neck=.35, hump=0., belly=0.)     # Сводник
CLOT = dict(h=1.06, w=1.45, arm=1.05, shrug=.03, neck=.7, hump=1., belly=1.)      # Сгусток
WALK = dict(SEEP, arm=1.04, neck=1.)                                                # киоск: прямой человек, руки обычной длины

# ---------- поза ----------
# Носитель смотрит по +X, камера сбоку с -Y, вверх +Z. Углы: от вертикали, плюс вперёд.
def U(a): return V((S(a), 0, C(a)))             # вверх с наклоном вперёд
def D(a): return V((S(a), 0, -C(a)))            # вниз с наклоном вперёд
LIMB = ('ua', 'eb', 'th', 'kb', 'ab')
def P_(lean=.55, hunch=.35, neck=.6, hp=-.1, look=0., jaw=.15, bulge=0., worm=0., bob=0., ua=.15, eb=.2, th=0., kb=.1, ab=0.):
    return dict(lean=lean, hunch=hunch, neck=neck, hp=hp, look=look, jaw=jaw, bulge=bulge, worm=worm, bob=bob, ua=ua, eb=eb, th=th, kb=kb, ab=ab)

def pose(p, pl, pr, pp=SEEP):
    """p: тело; pl, pr: конечности дальней (+Y) и ближней (-Y) стороны; pp: силуэт. Возвращает суставы."""
    h, w = pp['h'], pp['w']; Y = V((0, 1, 0))
    P = V((0, 0, .92 * h + p['bob'])); J = dict(P=P, p=p, pp=pp)
    t = U(p['lean']); J['L'] = P + t * .2 * h
    tc = U(p['lean'] + p['hunch']); J['C'] = J['L'] + tc * .24 * h; J['t'] = t; J['tc'] = tc
    J['N'] = J['C'] + U(p['lean'] + p['hunch'] * 1.6) * .1 * h * (.6 + .4 * pp['neck']) - V((0, 0, pp['shrug'] * .5))
    J['H'] = J['N'] + U(p['neck']) * .12 * h * (.5 + .5 * pp['neck'])
    hd = V((C(p['hp']), 0, S(p['hp']))); hd = Matrix.Rotation(p['look'], 3, 'Z') @ hd; J['hd'] = hd
    for s, q in ((1, pl), (-1, pr)):
        n = 'L' if s > 0 else 'R'
        sh = J['C'] + Y * s * .18 * w + tc * (.03 + pp['shrug']); el = sh + D(q['ua']) * .29 * h; wr = el + D(q['ua'] + q['eb']) * .29 * h * pp['arm']
        tp = wr + D(q['ua'] + q['eb'] * 1.3 + .1) * .17 * h * (.7 + .3 * pp['arm'])
        hp = P + Y * s * .1 * w; ke = hp + D(q['th']) * .44 * h; an = ke + D(q['th'] - q['kb']) * .42 * h; to = an + V((C(q['ab']), 0, -S(q['ab']))) * .2 * h
        J.update({'sh' + n: sh, 'el' + n: el, 'wr' + n: wr, 'tp' + n: tp, 'hp' + n: hp, 'ke' + n: ke, 'an' + n: an, 'to' + n: to})
    return J

def lerp_pose(keys, u, cyc):
    if cyc: keys = keys + [(1., keys[0][1])]
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t0 <= u <= t1:
            k = (u - t0) / max(t1 - t0, 1e-6); k = k * k * (3 - 2 * k); return {n: a[n] + (b[n] - a[n]) * k for n in a}
    return dict(keys[-1][1])

def wade(u):
    """бредёт по воде прямо, как человек: колени поднимает, руки висят и качаются, черви на плече покачиваются"""
    p = P_(lean=.08, hunch=.06, neck=.12, hp=-.06, jaw=.18, bulge=u, worm=.35, bob=.02 * C(4 * PI * u)); out = []
    for o in (0., .5):
        a = 2 * PI * (u + o); lift = max(0., S(a + PI / 2))
        out.append(dict(th=.05 + .28 * S(a) + .32 * lift, kb=.1 + .55 * lift, ab=.05 + .25 * lift, ua=.02 - .22 * S(a), eb=.12 + .1 * lift))
    p['look'] = .06 * S(2 * PI * u); return p, out[0], out[1]
def listen(u):
    """замер: стоит прямо, голова дёргается на звук, черви на плече шевелятся"""
    p = P_(lean=.05, hunch=.04, neck=.1, hp=0., jaw=.1, bulge=u * 2 % 1, worm=.35, ua=.03, eb=.08, th=.02, kb=.06, ab=0.)
    step = [0, 0, .55, .55, .55, -.35, -.35, -.35, -.35, .15, .15, .15, .15, .15, 0, 0][int(u * 16) % 16]
    p['look'] = step; p['hp'] = .12 * (int(u * 16) % 5 == 2); p['bob'] = .006 * S(2 * PI * u)
    q = dict((k, p[k]) for k in LIMB); r = dict(q, th=-.06, kb=.08, ua=-.02); return p, q, r
REACT = [(0., P_(lean=.06, hunch=.05, neck=.1, hp=0., worm=.35, ua=.03, eb=.08, th=.02, kb=.06)),
         (.12, P_(lean=-.08, hunch=-.02, neck=-.05, hp=.3, jaw=.55, bulge=.6, worm=.8, ua=.25, eb=.35, th=-.04, kb=.04, bob=.03)),
         (.3, P_(lean=-.1, hunch=-.03, neck=-.08, hp=.35, jaw=.6, bulge=.9, worm=1., look=.35, ua=.3, eb=.45, th=-.04, kb=.05, bob=.03)),
         (.55, P_(lean=-.06, hunch=0., neck=0., hp=.25, jaw=.4, bulge=.3, worm=1., look=-.3, ua=.22, eb=.35, th=-.03, kb=.06, bob=.02)),
         (.8, P_(lean=.03, hunch=.03, neck=.08, hp=.05, jaw=.25, bulge=.1, worm=.5, ua=.08, eb=.12, th=.02, kb=.06))]
def react(u):
    p = lerp_pose(REACT, u, True); q = dict((k, p[k]) for k in LIMB); r = dict(q, ua=q['ua'] * .8, eb=q['eb'] * 1.1, th=-.07); return p, q, r
# имя, кадров, поза от фазы, поворот к камере (градусы)
ANIM = [('wade', 16, wade, 0), ('listen', 16, listen, -32), ('react', 12, react, -24)]

# ---------- тело ----------
def host(J, M_, vox=.009, fine=False, split=False):
    """тело по суставам: кожа с валиком червя вдоль хребта, рабочая роба, сапоги, черви из плеча.
    split=True: словарь body / head / worm (шея есть и в теле, и в голове) для живых сцен host_lab.py и rad_lab.py.
    p['plain'] = True: просто человек, без червя: ни валика вдоль хребта, ни червей на плече (Radiation Walkers)"""
    p, pp = J['p'], J['pp']; h, w = pp['h'], pp['w']; Y = V((0, 1, 0)); P, L, Cc, t, tc = J['P'], J['L'], J['C'], J['t'], J['tc']
    fw = V((t.z, 0, -t.x)); B = Matrix((fw, Y, t)).transposed(); fc = V((tc.z, 0, -tc.x)); Bc = Matrix((fc, Y, tc)).transposed()
    sk, rg, cv, th, ey, wm, bt = [], [], [], [], [], [], []
    # туловище: таз, живот, грудь, лопатки, горб у Сгустка
    sk += [ell(P, (.13 * w, .16 * w, .12), B), cap(P + t * .04, L, .12 * w, .11 * w), cap(L, Cc - tc * .04, .11 * w, .13 * w), ell(Cc - tc * .02, (.14 * w, .19 * w, .15), Bc)]
    if pp['belly']: sk += [ell(L + fw * .08 * w, (.13 * w, .17 * w, .15), B)]
    for s in (-1, 1): sk += [ell(Cc - fc * .09 * w + tc * .04 + Y * s * .1 * w, (.05, .07 * w, .09), Bc)]
    if pp['hump']: sk += [ell(Cc - fc * .16 * w + tc * .05 + Y * .09 * w, (.16 * w, .15 * w, .2), Bc), ell(L - fw * .12 * w + Y * .1 * w, (.12 * w, .12 * w, .14), B)]
    # валик червя под кожей: от затылка вниз по хребту, по нему бежит волна (bulge = фаза)
    for k in range(0 if p.get('plain') else 9):
        a = J['N'].lerp(Cc, k / 4) if k < 5 else Cc.lerp(L, (k - 4) / 4)
        r = .024 * (1 + .7 * max(0., S(2 * PI * (p['bulge'] - k / 9)))) * (1 - k * .05)
        sk += [ell(a - (fc if k < 5 else fw) * (.1 * w + r * .4), (r, r * 1.1, r * 1.5), Bc)]
    # шея и голова: человеческая, челюсть отвисла, глаза мутные, на затылке бугор
    h0s, h0c = len(sk), len(cv)
    H, hd = J['H'], J['hd']; side = hd.cross(V((0, 0, 1))).normalized(); hu = side.cross(hd); Hm = Matrix((hd, side, hu)).transposed(); g = p['jaw']
    sk += [cap(J['N'] - fc * .02, H - hd * .02 - hu * .03, .055 * (.8 + .2 * w), .05), ell(H + hu * .03, (.1, .085, .1), Hm), ell(H + hd * .05 - hu * .01, (.07, .072, .07), Hm)]
    sk += [cap(H + hd * .088 + hu * .04 - side * .05, H + hd * .088 + hu * .04 + side * .05, .015, .015, 10), cap(H + hd * .105, H + hd * .12 - hu * .03, .012, .016, 10)]
    for s in (-1, 1): sk += [ell(H - hd * .005 + side * s * .088, (.02, .01, .032), Hm), ell(H + hd * .06 - hu * .03 + side * s * .05, (.025, .02, .018), Hm)]
    jd = Matrix.Rotation(-g * .7, 3, side) @ hd; hinge = H - hu * .05
    sk += [ell(hinge + jd * .06 - hu * .015, (.065, .06, .022), Matrix((jd, side, side.cross(jd))).transposed())]
    cv += [ell(H + hd * .05 - hu * .065, (.045, .045, .01 + .03 * g), Hm)]
    for i in range(5):
        a = (i - 2) / 2.4; p0 = H + hd * (.1 - .02 * a * a) - hu * .056 + side * a * .03; th += [cap(p0, p0 - hu * .018, .0065, .005, 6)]
    for s in (-1, 1): cv += [ell(H + hd * .08 + hu * .025 + side * s * .034, (.017, .022, .016), Hm)]; ey += [ell(H + hd * .089 + hu * .023 + side * s * .034, (.01, .013, .01), Hm)]
    h1s, h1c = len(sk), len(cv)
    # руки: длинные предплечья, кисти до колен, пальцы длинные
    for n, s in (('L', 1), ('R', -1)):
        sh, el, wr, tp = J['sh' + n], J['el' + n], J['wr' + n], J['tp' + n]
        sk += [ell(sh, (.075 * w, .07 * w, .08), Bc), cap(J['N'] - fc * .03, sh + tc * .02, .05 * w, .055 * w), cap(sh, el, .052 * w, .04 * w), cap(el, wr, .042 * w, .028 * (.8 + .2 * w))]
        hdir = (tp - wr).normalized(); palm = wr + hdir * .05
        sk += [ell(palm, (.035, .045 * (.8 + .2 * w), .02), Matrix((hdir, Y, hdir.cross(Y))).transposed())]
        for i in range(4):
            q = palm + Y * (i - 1.5) * .017 + hdir * .02; tip = tp + Y * (i - 1.5) * .022 + V((0, 0, .012 * abs(i - 1.5))); kn = q.lerp(tip, .55) + hdir.cross(Y) * .012
            sk += [cap(q, kn, .009, .008, 8), cap(kn, tip, .008, .006, 8)]
        sk += [cap(wr + Y * s * .022, wr + Y * s * .03 + hdir * .07 - V((0, 0, .01)), .01, .008, 8)]
        hp, ke, an, to = J['hp' + n], J['ke' + n], J['an' + n], J['to' + n]
        sk += [cap(hp, ke, .085 * w, .058 * w), cap(ke, an, .058 * w, .04 * w), ell(ke, (.055 * w, .05 * w, .05))]
        bt += [cap(ke.lerp(an, .45), an, .058 * w, .055 * w), cap(an - V((0, 0, .02)), to - V((0, 0, .03)), .06 * w, .045 * w)]                  # резиновые сапоги
    # роба: штаны на лямках, рубаха клочьями
    for n in 'LR': rg += [cap(J['hp' + n] + t * .03, J['hp' + n].lerp(J['ke' + n], .95), .1 * w, .075 * w)]
    rg += [ell(P + t * .02, (.15 * w, .18 * w, .14), B), cap(P + t * .03, L, .135 * w, .125 * w), ell(Cc - tc * .03, (.155 * w, .205 * w, .16), Bc), cap(J['shL'], J['shL'].lerp(J['elL'], .7), .066 * w, .056 * w)]
    for s in (-1, 1): rg += [cap(L + fw * .12 * w + Y * s * .07 * w, J['sh' + ('L' if s > 0 else 'R')] + fc * .03, .022, .022, 8)]
    # черви: пучок из ближнего плеча. Кожа там вздута и прорвана, из дыры лезут 6 червей: вверх, вперёд и назад, кончики загнуты крючком.
    # worm = 0.35 высунулись наполовину и покачиваются, 1 вылезли во всю длину и извиваются; bulge = фаза шевеления
    # fan: пучок разворачивается вбок (для вида спереди), wb: общий наклон пучка (минус назад), twist: черви расходятся из плоскости пучка, thin: толщина,
    # spread: насколько расходятся по наклону, roots: корни разбросаны по плечу, nworm: сколько червей (до 9)
    if p.get('plain'): p = dict(p, nworm=0)
    sh = J['shR']; up = tc; out_ = V((0, -1, 0)); fan = p.get('fan', 0.); fo = (fc * (1 - fan) + out_ * fan).normalized() if fan else fc; ext = .45 + .55 * p['worm']
    tw, thin = p.get('twist', 0.), p.get('thin', 1.); sd = up.cross(fo).normalized()
    root = sh + up * .02 + out_ * .05 - fo * .02
    if not p.get('plain'): sk += [ell(root - up * .01, (.075 * w, .075 * w, .06), Bc)]                                           # вздутие на плече
    if not p.get('plain'): cv += [ell(root + up * .02 + out_ * .012, (.05, .045, .022), Bc)]                                     # дыра
    WORMS = [(-1.25, .38, 1.1, -1), (-.7, .5, 1.35, 1), (-.2, .56, 1.25, 1), (.35, .52, 1.4, 1), (.95, .44, 1.15, 1), (1.4, .3, .95, 1)]   # наклон, длина, толщина, куда загиб
    WORMS += [(-.35, .42, 1.0, -1), (.6, .36, .9, -1), (.1, .48, 1.1, -1)]; spr, rs = p.get('spread', 1.), p.get('roots', 0.)
    for wi, (az, ln, th_, cs) in enumerate(WORMS[:p.get('nworm', 6)]):
        L_ = ln * ext; n_ = 18; seg = L_ / n_; q = root + fo * az * .025 + out_ * (wi % 3 - 1) * .012 + (fo * ((wi * 3 % 5) / 2 - 1) * .045 + sd * ((wi * 2 % 5) / 2 - 1) * .04) * rs; pts = [q]
        for i in range(1, n_ + 1):
            u = i / n_; wig = .32 * p.get('wig', 1.) * S(2 * PI * (p['bulge'] * 2 + wi * .37) + u * 4.) * u * (.5 + p['worm'])
            a = az * spr * (.6 + .4 * u) + p.get('wb', -.55) + cs * (.5 * u + 2.6 * max(0., u - .6) ** 1.5 * 3) + wig
            d = (up * C(a) + fo * S(a) + out_ * (.22 - .18 * u) + sd * tw * ((wi * 5 % 7) / 3 - 1) * (.3 + u)).normalized(); pts.append(pts[-1] + d * seg)
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            r = (.021 * (1 - i / (n_ + 2)) + .004) * th_ * thin; wm += [cap(a, b, r, r * .95, 10)]
            if i % 3 == 0: wm += [ell(a, (r * 1.18, r * 1.18, r * 1.18))]                              # кольца
        wm += [ell(pts[-1], (.007 * th_, .007 * th_, .007 * th_))]
    org = P.copy(); obs = []
    def tear(q): return noise.noise(V((q.x * 6, q.y * 6, q.z * 6))) + .6 * noise.noise(q * 17) > .32 or (q.z > (Cc - P).z - .05 and noise.noise(q * 5) > .05)
    if split:
        return dict(body=[build('skin', sk[:h0s + 1] + sk[h1s:], M_['skin'], vox, 3, .006, 22, org), build('cav', cv[:h0c] + cv[h1c:], M_['cav'], vox * .7, 2, 0, 1, org),
                          build('boot', bt, M_['boot'], vox, 2, .003, 8, org), build('rag', rg, M_['rag'], vox, 3, .01, 9, org, tear)],
                    head=[build('hskin', sk[h0s:h1s], M_['skin'], vox, 3, .006, 22, org), build('hcav', cv[h0c:h1c], M_['cav'], vox * .7, 2, 0, 1, org),
                          build('tooth', th, M_['tooth'], vox * .55, 1, 0, 1, org), build('eye', ey, M_['eye'], vox * .55, 1, 0, 1, org)],
                    worm=[build('worm', wm, M_['worm'], vox * .6, 2, .002, 40, org)] if wm else [])
    obs.append(build('skin', sk, M_['skin'], vox, 3, .006, 22, org)); obs.append(build('cav', cv, M_['cav'], vox * .7, 2, 0, 1, org))
    obs.append(build('tooth', th, M_['tooth'], vox * .55, 1, 0, 1, org)); obs.append(build('eye', ey, M_['eye'], vox * .55, 1, 0, 1, org))
    obs.append(build('worm', wm, M_['worm'], vox * .6, 2, .002, 40, org)); obs.append(build('boot', bt, M_['boot'], vox, 2, .003, 8, org))
    obs.append(build('rag', rg, M_['rag'], vox, 3, .01, 9, org, tear))
    return obs

def frames(mode):
    todo = []
    for name, n, fn, yaw in ANIM:
        us = [i / n for i in range(n)]
        if mode == 'test': us = us[::max(1, n // 4)]
        for u in us:
            J = pose(*fn(u), WALK); low = min(min(J['to' + s].z, J['an' + s].z - .06) for s in 'LR'); todo.append((J, low - .035, yaw))
    return todo

# ---------- съёмка ----------
def main(OUT, MODE):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; M_ = materials()
    pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.get_devices()
    for d in pr.devices: d.use = d.type == 'OPTIX'
    sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'GPU'; cy.samples = 48; cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_use_gpu = True; cy.max_bounces = 3
    sc.render.film_transparent = True; sc.render.resolution_x, sc.render.resolution_y = CW * 2, CH * 2; sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_mode = 'RGBA'
    sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; BG = sc.world.node_tree.nodes['Background']; BG.inputs[0].default_value = (1, 1, 1, 1)
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; cam.data.ortho_scale = SPAN * CH / CW; cam.data.sensor_fit = 'VERTICAL'
    cam.location = (0, -8, SPAN * CH / CW / 2 - FOOT); cam.rotation_euler = (PI / 2, 0, 0)
    def area(loc, e, size):
        d = bpy.data.lights.new('l', 'AREA'); d.energy = e; d.size = size; o = bpy.data.objects.new('l', d); o.location = loc; o.rotation_euler = (V((0, 0, 1.)) - V(loc)).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(o); return o
    LT = [area((0, .5, 6.5), 1100, 5), area((-.6, -5, 1.8), 380, 3), area((.6, 5.5, 2.8), 900, 1.2)]       # сверху, киоск, лампа сзади
    for o in LT: o.visible_camera = False
    todo = frames(MODE); rows = math.ceil(len(todo) / COLS); sheets = [np.zeros((rows * CH, COLS * CW), np.float32) for _ in range(4)]; tmp = os.path.join(OUT, 'h.exr')
    for idx, (J, low, yaw) in enumerate(todo):
        obs = host(J, M_); e = bpy.data.objects.new('e', None); sc.collection.objects.link(e)
        for o in obs: o.parent = e
        e.location = (0, 0, -low); e.rotation_euler = (0, 0, math.radians(yaw))
        r, c_ = divmod(idx, COLS); y0 = (rows - 1 - r) * CH; x0 = c_ * CW
        for li in range(3):
            for j, o in enumerate(LT): o.hide_render = j != li
            BG.inputs[1].default_value = .12 if li == 1 else 0
            sc.render.filepath = tmp; bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(tmp); im.colorspace_settings.name = 'Non-Color'; a = np.empty(CW * CH * 16, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
            a = a.reshape(CH * 2, CW * 2, 4).reshape(CH, 2, CW, 2, 4).mean((1, 3)); sheets[li][y0:y0 + CH, x0:x0 + CW] = a[..., :3].mean(-1)
            if li == 1: sheets[3][y0:y0 + CH, x0:x0 + CW] = a[..., 3]
        for o in obs + [e]:
            me = o.data; bpy.data.objects.remove(o)
            if me: bpy.data.meshes.remove(me)
        print('FRAME', idx, len(todo), flush=True)
    np.save(os.path.join(OUT, 'host.npy'), np.stack(sheets)); print('LAYOUT', [(a[0], a[1]) for a in ANIM], COLS, rows)
    q = np.clip(np.concatenate([sheets[0] * .5 + sheets[1] * .6 + sheets[2] * .5, sheets[3] * .6]), 0, 1) ** .45; hh, ww = q.shape; o = np.ones((hh, ww, 4), np.float32); o[..., :3] = q[..., None]
    i = bpy.data.images.new('p', ww, hh); i.colorspace_settings.name = 'Non-Color'; i.pixels.foreach_set(o.ravel()); i.filepath_raw = os.path.join(OUT, 'host.png'); i.file_format = 'PNG'; i.save()

if not globals().get('HOST_LIB'):
    A = sys.argv[sys.argv.index('--') + 1:]; main(A[0], (A + ['test'])[1])
