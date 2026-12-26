# Logo titre transparent : lettres pochoir usées, trèfle à la place du premier O de PROTECTION.
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
tex, out = sys.argv[1:]; W = 2560
def line(txt, w, gap):
    f = ImageFont.truetype('C:/Windows/Fonts/impact.ttf', 900); xs, x = [], 0
    for c in txt:
        b = f.getbbox(c); xs.append((c, x - b[0], b)); x += b[2] - b[0] + gap
    top, bot = f.getbbox('H')[1], f.getbbox('H')[3]; m = Image.new('L', (x - gap, bot - top + 40)); d = ImageDraw.Draw(m); o = []
    for c, px, b in xs:
        d.text((px, 20 - top), c, 255, font=f); cx = px + (b[0] + b[2]) / 2
        if c in 'ORPC' or c == 'U': d.rectangle((cx - 13, 0, cx + 13, m.height), fill=0) if c in 'OC' else None      # ponts du pochoir
        if c == 'O': o.append((px + b[0], px + b[2]))
    k = w / m.width; return m.resize((w, round(m.height * k)), Image.LANCZOS), [(a * k, b * k) for a, b in o]
a, _ = line('NUCLEAR', W, 34); b, o = line('PROTECTION', W, 30); g = 26; m = Image.new('L', (W, a.height + b.height + g)); m.paste(a, (0, 0)); m.paste(b, (0, a.height + g))
arr = np.asarray(m, np.float32) / 255; H = m.height
t = np.asarray(Image.open(tex).convert('L').resize((W, W), Image.LANCZOS).crop((0, 300, W, 300 + H)), np.float32) / 255
rgb = np.asarray(Image.open(tex).convert('RGB').resize((W, W), Image.LANCZOS).crop((0, 300, W, 300 + H)), np.float32); worn = ((rgb.max(2) - rgb.min(2) < 45) & (rgb.max(2) > 95)).astype(np.uint8) * 255   # éraflures de la vraie texture
worn = np.asarray(Image.fromarray(worn).filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255
y = np.linspace(0, 1, H)[:, None]; col = np.array([240, 234, 214.])[None, None] * (1.02 - .16 * y[..., None]) * np.ones((H, W, 1)); col[a.height + g // 2:] *= np.array([1, .80, .20])
col = col * (1 - .55 * worn[..., None]); al = arr * (1 - .35 * worn)
base = Image.fromarray(np.dstack([np.clip(col, 0, 255), al * 255]).astype(np.uint8), 'RGBA')
pad = 70; C = Image.new('RGBA', (W + 2 * pad, H + 2 * pad)); sh = Image.new('L', C.size); sh.paste(m, (pad, pad + 10)); 
s1 = sh.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(20)); blk = Image.new('RGBA', C.size, (0, 0, 0, 255)); blk.putalpha(s1.point(lambda v: int(v * .85))); C.alpha_composite(blk); C.alpha_composite(base, (pad, pad)); C.save(out); print(C.size)
