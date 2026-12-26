# Retouche finale (lueur, contraste, vignette) et titre, aux tailles demandées par Steam.
import sys, os, numpy as np
from PIL import Image, ImageFilter
src, out, icon = sys.argv[1:]; os.makedirs(out, exist_ok=True); L = Image.LANCZOS
def grade(f, dark=()):
    im = Image.open(f'{src}/{f}_final.png').convert('RGB'); a = np.asarray(im, np.float32) / 255; h, w = a.shape[:2]
    b = np.clip(a - .62, 0, 1) * 2.2; B = lambda s: np.asarray(Image.fromarray((np.clip(b, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(s * h / 600)), np.float32) / 255
    a = 1 - (1 - a) * (1 - .50 * B(9)) * (1 - .55 * B(34)); a = np.clip(a, 0, 1); a = a * .82 + (a * a * (3 - 2 * a)) * .18
    y, x = np.mgrid[0:h, 0:w]; u, v = x / w * 2 - 1, y / h * 2 - 1; a *= (1 - .38 * np.clip((u * u + v * v) / 2, 0, 1) ** 1.1)[..., None]
    for fn in dark: a *= fn(u, v)[..., None]
    a += np.random.default_rng(7).normal(0, .008, (h, w, 1)); return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
s = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
T = Image.open(f'{src}/titre.png')
def title(im, w, cx, y): t = T.resize((w, round(T.height * w / T.width)), L); im = im.convert('RGBA'); im.alpha_composite(t, (round(cx - w / 2), y)); return im.convert('RGB')
if os.path.exists(f'{src}/cover_final.png'):
  c = grade('cover', [lambda u, v: .30 + .70 * s(v, -.95, -.28)]).resize((1200, 1800), L); c = title(c, 1130, 600, 40)
  c.resize((600, 900), L).save(f'{out}/1 - Cover (600x900).png'); c.save(f'{out}/1 - Cover, large (1200x1800).png')
h = grade('header', [lambda u, v: .35 + .65 * s(u, -.75, .05), lambda u, v: 1 - .93 * np.exp(-(((u + .21) / .055) ** 4 + ((v + .80) / .12) ** 4))]).resize((1840, 860), L); h = title(h, 800, 440, 70)
h.resize((920, 430), L).save(f'{out}/2 - Banner (920x430).png'); h.save(f'{out}/2 - Banner, large (1840x860).png')
grade('hero').resize((3840, 1240), L).save(f'{out}/3 - Background (3840x1240).jpg', quality=93)
t = T.resize((1280, round(T.height * 1280 / T.width)), L); t.save(f'{out}/4 - Logo (transparent).png')
Image.open(icon).resize((256, 256), L).save(f'{out}/5 - Icon (256x256).png')
