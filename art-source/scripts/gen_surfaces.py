"""Prépare les surfaces répétées à partir des textures CC0 d'ambientCG (voir docs/assets-credits.md).
Usage : python -I gen_surfaces.py <dossier des archives> <dossier de sortie>
- BaseColor : normalisée à 0,5 de luminance linéaire moyenne -> dans le jeu, la couleur choisie dans la config EST la couleur moyenne.
  Alpha = 1 là où la teinte s'applique (peinture), 0 pour le métal nu ou la rouille (gardent leur couleur).
- Normal : OpenGL (Y+). ORM : R occlusion, G rugosité, B métal."""
import glob, io, os, sys, zipfile
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
SRC, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
# nom : (source, saturation gardée, contraste, masque de teinte, plage de rugosité, métal forcé)
S = {
    "Concrete": ("Concrete031", .55, 1.0, None, None, 0), "Ceiling": ("Concrete027", .5, 1.0, None, None, 0), "Floor": ("Tiles140", .5, .9, None, (.35, .85), 0),
    "Wainscot": ("PaintedPlaster017", .3, 1.0, None, (.35, .7), 0), "PaintedMetal": ("PaintedMetal004", 0, .7, "metal", (.38, .7), None), "Pipe": ("PaintedMetal006", 0, .8, "rust", None, None),
    "DarkMetal": ("Metal038", .3, .8, None, (.3, .65), .8), "BrushedMetal": ("Metal009", .3, .8, None, (.28, .5), 1), "Paper": ("Paper006", .4, 1.0, None, None, 0),
    "Leather": ("Leather037", 0, 1.2, None, None, 0), "Fabric": ("Fabric061", .2, 1.0, None, None, 0), "Rubber": ("Rubber004", .2, .8, None, None, 0)}
lin = lambda a: np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
srgb = lambda a: np.where(a <= .0031308, a * 12.92, 1.055 * np.clip(a, 0, 1) ** (1 / 2.4) - .055)
def do(name):
    src, sat, con, tint, rr, met = S[name]; z = zipfile.ZipFile(glob.glob(os.path.join(SRC, src + "_*", "a.zip"))[0]); names = z.namelist()
    def rd(k, gray=False):
        n = [x for x in names if x.endswith(f"_{k}.jpg")]
        return np.asarray(Image.open(io.BytesIO(z.read(n[0]))).convert("L" if gray else "RGB"), np.float32) / 255 if n else None
    c, r, m, ao, nrm = lin(rd("Color")), rd("Roughness", True), rd("Metalness", True), rd("AmbientOcclusion", True), rd("NormalGL")
    h, w = r.shape; a = None
    if tint == "metal": a = 1 - np.clip(m * 1.0, 0, 1)
    if tint == "rust":  # zones vertes = peinture ; brun = rouille
        a = np.clip((c[..., 1] - c[..., 0]) / (c.max(2) + .02) * 4, 0, 1)
    y = c @ np.float32([.2126, .7152, .0722]); sel = np.ones_like(y, bool) if a is None else a > .7
    g = y[..., None] + (c - y[..., None]) * sat; mean = y[sel].mean(); k = np.sign(g / mean - 1) * np.abs(g / mean - 1) * con + 1
    base = np.clip(k * .5, .02, 1)
    if a is not None:
        chip = np.clip(c, 0, 1)
        if tint == "metal": chip = (chip @ np.float32([.2126, .7152, .0722]))[..., None] * np.float32([.62, .54, .46])  # apprêt rouge d'origine -> métal terni
        base = base * a[..., None] + chip * (1 - a[..., None])
    b8 = (np.clip(srgb(base), 0, 1) * 255 + .5).astype(np.uint8)
    if a is None: Image.fromarray(b8).save(os.path.join(OUT, f"T_{name}_BaseColor.jpg"), quality=93, subsampling=0)
    else: Image.fromarray(np.dstack([b8, (a * 255).astype(np.uint8)])).save(os.path.join(OUT, f"T_{name}_BaseColor.png"))
    if rr: lo, hi = np.percentile(r, (2, 98)); r = rr[0] + np.clip((r - lo) / max(hi - lo, .02), 0, 1) * (rr[1] - rr[0])
    metal = m if met is None else np.full((h, w), met, np.float32)
    if metal is None: metal = np.zeros((h, w), np.float32)
    if tint == "rust": metal = metal * 0
    orm = np.dstack([ao if ao is not None else np.ones((h, w), np.float32), r, metal])
    Image.fromarray((orm * 255).astype(np.uint8)).save(os.path.join(OUT, f"T_{name}_ORM.jpg"), quality=92, subsampling=0)
    Image.fromarray((nrm * 255).astype(np.uint8)).save(os.path.join(OUT, f"T_{name}_Normal.jpg"), quality=95, subsampling=0)
    if name == "PaintedMetal":  # bandes de danger : même peinture écaillée, rayures jaunes et noires à 45° (4 par répétition)
        yy, xx = np.mgrid[0:h, 0:w]; t = ((xx + yy) / w * 4) % 1; e = 4 / w * 1.5
        k = np.clip(np.minimum(t, .5 - t) / e + .5, 0, 1)[..., None]
        hz = (np.float32([.80, .48, .015]) * k + np.float32([.018, .018, .018]) * (1 - k)) * np.clip(base / .5, .5, 1.3)
        hz = hz * a[..., None] + base * (1 - a[..., None])
        Image.fromarray((np.clip(srgb(hz), 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_Hazard_BaseColor.jpg"), quality=93, subsampling=0)
    return f"{name:13s} {w}px moyenne {mean:.3f} métal {metal.mean():.2f} rugosité {r.mean():.2f} teinte {1 if a is None else a.mean():.2f}"
if __name__ == "__main__":
    with ThreadPoolExecutor(6) as ex: print("\n".join(ex.map(do, S)))
