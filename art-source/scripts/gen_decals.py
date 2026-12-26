"""Atlas d'imprimés (plaques, cadrans, papiers) + dalles d'écran. Lancement : python gen_decals.py
Sorties : Assets/_Game/Art/Textures/T_Decals.png, T_ScreenRadar.png, T_ScreenFire.png et art-source/textures/decals.json"""
import json, math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TEX = os.path.join(ROOT, "Assets", "_Game", "Art", "Textures"); os.makedirs(TEX, exist_ok=True)
random.seed(7); rng = np.random.default_rng(7)
F = "C:/Windows/Fonts/"
def font(n, s): return ImageFont.truetype(F + {"din": "bahnschrift.ttf", "bold": "arialbd.ttf", "type": "courbd.ttf", "hand": "segoesc.ttf", "impact": "impact.ttf"}[n], s)
CREAM, BLACK, RED, YEL, GRN, PAPER = (226, 216, 184), (18, 18, 18), (150, 22, 16), (214, 150, 20), (38, 62, 46), (206, 194, 158)
items = {}

def new(name, w, h, bg=None):
    im = Image.new("RGBA", (w, h), (*bg, 255) if bg else (0, 0, 0, 0)); items[name] = im; return im, ImageDraw.Draw(im)
def fit(d, text, box, fn, fill, spacing=1.12):
    """Texte (plusieurs lignes possibles) le plus grand possible, centré dans box."""
    x0, y0, x1, y1 = box; lines = text.split("\n"); s = 200
    while s > 6:
        f = font(fn, s); lh = f.getbbox("ÉH")[3] * spacing
        if max(d.textlength(l, font=f) for l in lines) <= x1 - x0 and lh * len(lines) <= y1 - y0: break
        s -= 1
    top = (y0 + y1) / 2 - lh * len(lines) / 2
    for i, l in enumerate(lines): d.text(((x0 + x1) / 2, top + lh * (i + .5)), l, font=f, fill=fill, anchor="mm")
def plate(name, text, w, h, bg=BLACK, fg=CREAM, screws=True, fn="din"):
    im, d = new(name, w, h); d.rounded_rectangle((0, 0, w - 1, h - 1), h // 10, fill=(*bg, 255)); m = max(3, h // 22)
    d.rounded_rectangle((m, m, w - 1 - m, h - 1 - m), h // 12, outline=(*fg, 255), width=max(2, h // 40)); pad = h // 6 + (h // 7 if screws else 0)
    if screws:
        for x in (h // 5, w - h // 5): d.ellipse((x - h // 16, h // 2 - h // 16, x + h // 16, h // 2 + h // 16), fill=(120, 118, 110, 255))
    fit(d, text, (pad, m * 2, w - pad, h - m * 2), fn, (*fg, 255))
def stencil(name, text, w, h, col=CREAM):
    im, d = new(name, w, h); fit(d, text, (4, 2, w - 4, h - 2), "impact", (*col, 255))
    for x in range(0, w, max(18, h // 3)): d.line((x, 0, x, h), fill=(0, 0, 0, 0), width=max(2, h // 32))

plate("PlaqueRadar", "VEILLE RADAR", 560, 96); plate("PlaqueTir", "PUPITRE DE TIR", 560, 96, RED); plate("PlaqueRegistre", "REGISTRE DES ALERTES", 560, 80)
plate("PlaqueCle", "CLÉ DE TIR", 360, 90, YEL, BLACK); plate("PlaqueNucleaire", "SERRURE NUCLÉAIRE", 420, 90, RED); plate("PlaqueTelephone", "LIGNE DIRECTE", 360, 80)
plate("PlaqueFusibles", "TABLEAU ÉLECTRIQUE", 420, 80); plate("PlaquePorte", "PORTE ÉTANCHE\nNE PAS OUVRIR", 420, 170, RED); plate("PlaqueAbri", "ABRI 07", 420, 150, GRN)
plate("PlaqueSerie", "MIN. DE LA DÉFENSE\nTYPE 62-B  Nº 04417", 300, 110, (150, 146, 134), BLACK); plate("PlaqueSecret", "TRÈS SECRET", 360, 90, PAPER, RED, False, "bold")
plate("PlaqueMarcheArret", "MARCHE     ARRÊT", 320, 50, BLACK, CREAM, False); plate("PanneauAcces", "ACCÈS RESTREINT\nDÉFENSE AÉRIENNE", 900, 300, CREAM, BLACK, True, "bold")
for n, t in (("EtiqPortee", "PORTÉE"), ("EtiqAzimut", "AZIMUT"), ("EtiqGain", "GAIN"), ("EtiqTension", "TENSION"), ("EtiqAlarme", "ALARME"), ("EtiqArme", "ARMEMENT"), ("EtiqTest", "ESSAI"), ("EtiqVerrou", "VERROU")): plate(n, t, 170, 40, BLACK, CREAM, False)
stencil("PochoirAbri", "ABRI 07", 420, 130); stencil("PochoirDanger", "DANGER", 380, 110, YEL); stencil("PochoirVentilation", "VENTILATION", 420, 80); stencil("PochoirFleche", "»»»", 260, 100, YEL)
# Triangle électrique et trèfle nucléaire
im, d = new("TriangleElectrique", 256, 226); d.polygon([(128, 2), (254, 224), (2, 224)], fill=(*BLACK, 255)); d.polygon([(128, 28), (232, 212), (24, 212)], fill=(*YEL, 255))
d.polygon([(142, 70), (100, 146), (126, 146), (112, 200), (160, 124), (132, 124), (156, 70)], fill=(*BLACK, 255))
im, d = new("Trefle", 256, 256); d.ellipse((2, 2, 253, 253), fill=(*BLACK, 255)); d.ellipse((12, 12, 243, 243), fill=(*YEL, 255))
for a in (30, 150, 270): d.pieslice((28, 28, 227, 227), a, a + 60, fill=(*BLACK, 255))
d.ellipse((98, 98, 157, 157), fill=(*YEL, 255)); d.ellipse((108, 108, 147, 147), fill=(*BLACK, 255))
# Cadran de téléphone à trous
im, d = new("CadranTelephone", 256, 256); d.ellipse((1, 1, 254, 254), fill=(*CREAM, 255)); d.ellipse((10, 10, 245, 245), outline=(*BLACK, 255), width=3)
for i in range(10):
    a = math.radians(-60 - i * 30); x, y = 128 + 92 * math.cos(a), 128 + 92 * math.sin(a); d.ellipse((x - 20, y - 20, x + 20, y + 20), fill=(60, 58, 52, 255)); d.text((x, y), str((i + 1) % 10), font=font("din", 26), fill=(*CREAM, 255), anchor="mm")
d.ellipse((74, 74, 182, 182), fill=(238, 232, 210, 255), outline=(*BLACK, 255), width=2); fit(d, "LIGNE\nDIRECTE", (88, 98, 168, 158), "din", (*RED, 255))
# Vumètres
for n, u, red0 in (("CadranVolts", "VOLTS", .8), ("CadranPression", "BARS", .7), ("CadranSignal", "SIGNAL dB", .75)):
    im, d = new(n, 256, 256, (232, 226, 200)); c = (128, 160)
    d.arc((c[0] - 100, c[1] - 100, c[0] + 100, c[1] + 100), 200, 340, fill=(*BLACK, 255), width=4); d.arc((c[0] - 94, c[1] - 94, c[0] + 94, c[1] + 94), 200 + 140 * red0, 340, fill=(*RED, 255), width=12)
    for i in range(11):
        a = math.radians(200 + 14 * i); r = 78 if i % 5 == 0 else 87; d.line([(c[0] + q * math.cos(a), c[1] + q * math.sin(a)) for q in (r, 100)], fill=(*BLACK, 255), width=4)
        if i % 5 == 0: d.text((c[0] + 62 * math.cos(a), c[1] + 62 * math.sin(a)), str(i * 10), font=font("din", 22), fill=(*BLACK, 255), anchor="mm")
    a = math.radians(200 + 140 * .42); d.line([c, (c[0] + 90 * math.cos(a), c[1] + 90 * math.sin(a))], fill=(*RED, 255), width=5); d.ellipse((116, 148, 140, 172), fill=(*BLACK, 255)); d.text((128, 214), u, font=font("din", 28), fill=(*BLACK, 255), anchor="mm")
# Graduation d'azimut autour de l'écran radar (anneau transparent au centre)
im, d = new("CouronneAzimut", 512, 512); d.ellipse((0, 0, 511, 511), fill=(*BLACK, 255)); d.ellipse((58, 58, 453, 453), fill=(0, 0, 0, 0))
for i in range(72):
    a = math.radians(i * 5 - 90); d.line([(256 + q * math.cos(a), 256 + q * math.sin(a)) for q in (200, 218 if i % 6 == 0 else 209)], fill=(*CREAM, 255), width=3 if i % 6 == 0 else 2)
    if i % 6 == 0: d.text((256 + 234 * math.cos(a), 256 + 234 * math.sin(a)), f"{i * 5:03d}", font=font("din", 20), fill=(*CREAM, 255), anchor="mm")
# Papiers : aucun code ni chiffre utile, pour ne pas induire les joueurs en erreur
def page(name, w, h, title, hand=0):
    im, d = new(name, w, h, PAPER); f = font("type", h // 34); d.text((w / 2, h * .06), title, font=font("type", h // 22), fill=(*BLACK, 255), anchor="mm"); d.line((w * .08, h * .1, w * .92, h * .1), fill=(*BLACK, 255), width=2)
    for x in (.3, .55, .78): d.line((w * x, h * .12, w * x, h * .95), fill=(130, 90, 80, 255), width=1)
    for i in range(20):
        y = h * (.15 + i * .04); d.line((w * .08, y + h * .017, w * .92, y + h * .017), fill=(120, 130, 150, 255), width=1)
        if i >= 20 - hand: continue
        for x, ln in ((.1, 5), (.32, 6), (.57, 5), (.8, 3)):  # lignes de texte illisibles
            q = w * x
            for _ in range(random.randint(ln - 1, ln)): ww = random.randint(w // 60, w // 32); d.line((q, y + random.randint(-2, 2), q + ww, y + random.randint(-3, 3)), fill=(40, 44, 80, 255), width=2); q += ww + w // 90
page("PageGauche", 420, 560, "REGISTRE", 3); page("PageDroite", 420, 560, "ALERTES", 9); page("FeuilleOrdre", 300, 400, "ORDRE DU JOUR", 2)
im, d = new("Affiche", 420, 600, (196, 184, 146)); d.rectangle((14, 14, 405, 585), outline=(*RED, 255), width=8); fit(d, "LE SILENCE\nEST UNE ARME", (40, 30, 380, 170), "impact", (*RED, 255))
d.rectangle((40, 190, 379, 495), fill=(*GRN, 255))
for r in (60, 100, 140): d.arc((210 - r, 330 - r, 210 + r, 330 + r), 200, 340, fill=(*CREAM, 255), width=12)
d.arc((165, 285, 255, 385), 180, 360, fill=(*BLACK, 255), width=20); d.rounded_rectangle((140, 335, 280, 460), 14, fill=(*BLACK, 255)); d.ellipse((193, 368, 227, 402), fill=(*YEL, 255)); d.polygon([(204, 392), (216, 392), (222, 435), (198, 435)], fill=(*YEL, 255))  # cadenas sur ondes radio
fit(d, "DÉFENSE AÉRIENNE", (40, 510, 380, 570), "din", (*BLACK, 255))
im, d = new("Clavier", 256, 256, (30, 30, 30))
for i, k in enumerate("123456789C0V"): x, y = 8 + (i % 3) * 82, 6 + (i // 3) * 62; d.rounded_rectangle((x, y, x + 74, y + 54), 8, fill=(*(RED if k == "C" else GRN if k == "V" else CREAM), 255)); d.text((x + 37, y + 28), k, font=font("din", 36), fill=(*(CREAM if k in "CV" else BLACK), 255), anchor="mm")

# Vieillissement : salissures légères et éclats
def noise(h, w, cells):
    a = Image.fromarray((rng.random((cells, cells)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC); return np.asarray(a, np.float32) / 255
for n, im in items.items():
    a = np.asarray(im, np.float32).copy(); h, w = a.shape[:2]; g = .55 * noise(h, w, 7) + .3 * noise(h, w, 23) + .15 * rng.random((h, w)); a[..., :3] *= (.78 + .4 * g)[..., None]
    if n.startswith("Pochoir"): a[..., 3] *= (.6 * noise(h, w, 40) + .4 * noise(h, w, 12)) > .3
    items[n] = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
# Rangement par étagères, marge de 8 px dilatée
S = 2048; P = 8; atlas = Image.new("RGBA", (S, S), (0, 0, 0, 0)); x = y = P; row = 0; meta = {}
for n, im in sorted(items.items(), key=lambda t: -t[1].height):
    w, h = im.size
    if x + w + P > S: x, y, row = P, y + row + 2 * P, 0
    if y + h + P > S: raise SystemExit("Atlas plein")
    for r in range(P, 0, -2): atlas.paste(im.resize((w + 2 * r, h + 2 * r)), (x - r, y - r))
    atlas.paste(im, (x, y)); meta[n] = {"uv": [round(v, 5) for v in ((x + .5) / S, 1 - (y + h - .5) / S, (x + w - .5) / S, 1 - (y + .5) / S)], "aspect": round(w / h, 4)}
    row = max(row, h); x += w + 2 * P
a = np.asarray(atlas).copy(); atlas.save(os.path.join(TEX, "T_Decals.png")); json.dump(meta, open(os.path.join(ROOT, "art-source", "textures", "decals.json"), "w", encoding="utf8"), indent=1, ensure_ascii=False)
print(len(meta), "décals, hauteur utilisée", y + row)

# Dalles d'écran en niveaux de gris : la couleur vient de l'état du poste. Le balayage radar est fait par le shader.
im = Image.new("L", (1024, 1024), 16); d = ImageDraw.Draw(im); c = 512
for r in (120, 240, 360, 470): d.ellipse((c - r, c - r, c + r, c + r), outline=150, width=4)
for i in range(12): a_ = math.radians(i * 30); d.line((c + 30 * math.cos(a_), c + 30 * math.sin(a_), c + 470 * math.cos(a_), c + 470 * math.sin(a_)), fill=90, width=2)
d.line((c - 480, c, c + 480, c), fill=170, width=3); d.line((c, c - 480, c, c + 480), fill=170, width=3)
Image.fromarray(np.maximum(np.asarray(im), np.asarray(im.filter(ImageFilter.GaussianBlur(9))) * 1.0).astype(np.uint8)).save(os.path.join(TEX, "T_ScreenRadar.png"))
im = Image.new("L", (1024, 768), 14); d = ImageDraw.Draw(im); d.rectangle((30, 30, 993, 737), outline=170, width=5); d.rectangle((30, 30, 993, 110), fill=120); d.text((512, 70), "DÉFENSE AÉRIENNE — TIR", font=font("type", 48), fill=10, anchor="mm")
for i, t in enumerate(("CALCULATEUR .... EN LIGNE", "LIAISON FILAIRE  TYPE 62-B", "SECTEUR ........ NORD-EST", "SURVEILLANCE PERMANENTE")): d.text((80, 180 + i * 84), t, font=font("type", 50), fill=215)
d.rectangle((80, 560, 943, 690), outline=150, width=4); [d.rectangle((100 + i * 42, 580, 130 + i * 42, 670), fill=70 if i > 11 else 190) for i in range(20)]
b = np.asarray(im.filter(ImageFilter.GaussianBlur(8)), np.float32); Image.fromarray(np.clip(np.asarray(im, np.float32) + b * .4, 0, 255).astype(np.uint8)).save(os.path.join(TEX, "T_ScreenFire.png"))
