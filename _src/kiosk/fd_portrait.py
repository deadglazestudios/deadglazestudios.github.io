# Картинки статьи Feeding Dead с утверждённым морфом Охотником (fd_body.py, вариант 1) в зимнем дворе из portrait.py (Blender 4.5, Cycles).
#   blender -b --factory-startup -P _src/kiosk/fd_portrait.py -- ПАПКА [test|full]
# Пишет в ПАПКУ: feeding-dead.webp 900x1200 (карточка и статья), feeding-dead-stage-3.webp 600x800 (стадия «морф»),
#   og-art.png 1200x630 (фон превью для соцсетей, подпись кладёт og.html). Мертвец и ветеран (стадии 1 и 2) по-прежнему из portrait.py.
import bpy, sys, os, math, random
from mathutils import Vector as V
HERE = os.path.dirname(os.path.abspath(sys.argv[sys.argv.index('-P') + 1]))
OUT, MODE = (sys.argv[sys.argv.index('--') + 1:] + ['test'])[:2]; os.makedirs(OUT, exist_ok=True)

# Охотник: fd_body.py до съёмки (он сам сбрасывает сцену); его аргументы подменяем на «вариант 1»
argv = sys.argv; sys.argv = argv[:argv.index('--') + 1] + [OUT, '1', MODE]
src = open(os.path.join(HERE, 'fd_body.py'), encoding='utf-8').read()
FD = {'__name__': 'fd_body'}; exec(src[:src.index('# ---------- съёмка ----------')], FD); sys.argv = argv
HUNTER = [o for o in bpy.data.objects if o.type == 'MESH']
print('POLY Охотник', FD['TOTAL'], flush=True)

# двор, свет и съёмка: из portrait.py (без его тел)
sc = bpy.context.scene; PI = math.pi; random.seed(7)
ps = open(os.path.join(HERE, 'portrait.py'), encoding='utf-8').read()
G = dict(globals()); exec(ps[ps.index('# ---------- двор ----------'):ps.index('hang = dict(')], G)
place, shoot = G['place'], G['shoot']

# Охотник смотрит в -Y, морда повёрнута к камере на азимуте 32°; камеры ставим близко к этому направлению и кадрируем по его росту
lo, hi = FD['lo'], FD['hi']; HT = hi[2]; HEAD = FD['app'](FD['Gm']['Head'], FD['EYE'])
print('РОСТ', round(HT, 2), 'ГОЛОВА', [round(float(x), 2) for x in HEAD], flush=True)
def at_az(az, dist, h, tgt):
    a = math.radians(az); return (tgt[0] + dist * math.sin(a), tgt[1] - dist * math.cos(a), h)
G['area']((-1.6, -2.2, HT + .6), tuple(HEAD), 90, .7, (1., .6, .32), 45)                    # тёплый свет из двери на морду
G['area']((1.4, 1.6, HT + .3), tuple(HEAD), 30, .6, (.7, .78, .9), 80)                       # холодный контровой по горбу и ушам
import numpy as np
def frame(e, yaw, x, az, el, w, h, lens, margin, shift=0.):                                # камера по габаритам Охотника в мире
    e[0].rotation_euler.z = math.radians(yaw); e[0].location.x = x; bpy.context.view_layer.update()
    P = np.concatenate([np.array([o.matrix_world @ v.co for v in o.data.vertices]) for o in HUNTER if len(o.data.vertices)]); lo_, hi_ = P.min(0), P.max(0); c = (lo_ + hi_) / 2
    sw = 36 * min(1, w / h) if w < h else 36; sh = sw * h / w                                    # авто-подгонка сенсора: 36 мм по большей стороне
    vf, hf = 2 * math.atan(sh / 2 / lens), 2 * math.atan(sw / 2 / lens)
    a, el_ = math.radians(az), math.radians(el); dv = np.array((math.sin(a) * math.cos(el_), -math.cos(a) * math.cos(el_), math.sin(el_)))
    ext = hi_ - lo_; wp = abs(ext[0] * math.cos(a)) + abs(ext[1] * math.sin(a))
    dist = max(ext[2] / (2 * math.tan(vf / 2)), wp / (2 * math.tan(hf / 2))) * margin + max(ext[:2]) / 2
    right = np.array((math.cos(a), math.sin(a), 0)); tgt = c - right * shift * wp
    return tuple(tgt), tuple(tgt + dist * dv)
e = place(HUNTER)
t_, f_ = frame(e, -8, 0, 26, 6, 900, 1200, 50, 1.12); shoot('feeding-dead.webp', 900, 1200, t_, f_, 50, 220)
t_, f_ = frame(e, -24, 0, 62, 8, 600, 800, 50, 1.15); shoot('feeding-dead-stage-3.webp', 600, 800, t_, f_, 50, 160)
t_, f_ = frame(e, -20, 0, 14, 4, 1200, 630, 40, 1.02, shift=.5); shoot('og-art.png', 1200, 630, t_, f_, 40, 220)
