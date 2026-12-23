# Упаковывает рендеры scene.py и кадры зомби (zombies.py, morph.py или host.py) в WebP для ZombieNotes/kiosk.js:
#   blender -b --factory-startup -P _src/kiosk/pack.py -- ПАПКА_РЕНДЕРА ZombieNotes/images/kiosk          порт
#   blender -b --factory-startup -P _src/kiosk/pack.py -- ПАПКА_РЕНДЕРА ZombieNotes/images/kiosk/blocks   двор
#   blender -b --factory-startup -P _src/kiosk/pack.py -- ПАПКА_РЕНДЕРА ZombieNotes/images/kiosk/sewer    коллектор
# Кадры берутся из morph.npy, host.npy или zombies.npy в той же папке. Если их там нет, старые zombie-*.webp остаются.
import bpy, sys, os, numpy as np
D, OUT = sys.argv[sys.argv.index('--') + 1:][:2]
MAXV, GAMMA = 8., 2.6                                  # повторены в kiosk.js

def load(n):
    i = bpy.data.images.load(os.path.abspath(f'{D}/{n}0001.exr')); i.colorspace_settings.name = 'Non-Color'
    w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); return a.reshape(h, w, 4)

def save(a, n, q):
    if a.ndim == 2: a = np.repeat(a[..., None], 3, 2)
    h, w = a.shape[:2]; o = np.ones((h, w, 4), np.float32); o[..., :3] = np.clip(a, 0, 1)
    i = bpy.data.images.new(n, w, h, alpha=False); i.colorspace_settings.name = 'Non-Color'; i.pixels.foreach_set(o.ravel())
    p = os.path.abspath(f'{OUT}/{n}.webp'); i.file_format = 'WEBP'; i.save(filepath=p, quality=q); print('FILE', n, w, h, os.path.getsize(p) // 1024, 'KB')

enc = lambda c: (np.clip(c[..., :3], 0, MAXV) / MAXV) ** (1 / GAMMA)
half = lambda a: a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2).mean((1, 3))
for a, b in (('inlamp', 'in-lamp'), ('inrest', 'in-rest'), ('outlamp', 'out-lamp'), ('outrest', 'out-rest')): save(enc(load(a + '_rgb')), b, 95)
save(enc(load('closeall_rgb')), 'board', 93)
save(load('inrest_rgb')[..., 3], 'mask', 92)
zi, zo = load('inrest_z')[..., 0], load('outrest_z')[..., 0]
zi = np.minimum(zi, 4.6)                               # проёмы и створки за стеной считаем самой стеной: края не рвутся при повороте
di, do = np.clip(2.5 / zi, 0, 1), np.clip(4.5 / np.maximum(zo, 4.5), 0, 1)
wet = np.concatenate([half(load('inrest_wet')[..., 0]), half(load('outrest_wet')[..., 0])], 1)
save(np.concatenate([wet, np.concatenate([half(di), half(do)], 1)]), 'geo', 94)      # снизу мокрое, сверху глубина
npy = next((f'{D}/{n}.npy' for n in ('morph', 'host', 'zombies') if os.path.exists(f'{D}/{n}.npy')), None)
if npy:
    z = np.load(npy); print('MAX', [float(np.percentile(s[z[3] > .9], 99.5)) for s in z])
    for k in range(3): save((np.clip(z[k], 0, 2) / 2) ** .5, f'zombie-{k}', 86)
    save(z[3], 'zombie-3', 88)
