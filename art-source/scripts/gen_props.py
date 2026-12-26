"""Habillage mural : horloge, panneau, grille, boîte de jonction, extincteur, hublot, haut-parleur, affiche.
Origine sur le plan du mur (y=0), au centre de l'objet ; tout dépasse vers -Y."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import math, bmesh, bpy
from mathutils import Matrix, Vector
import np_lib as L
from np_lib import *


# ---------- Aides ----------

def rrect(w, h, r, n=3, cz=0.0):
    """Contour (x,z) d'un rectangle à coins ronds."""
    r = max(min(r, w / 2 - 1e-4, h / 2 - 1e-4), .001); pts = []
    for cx, cy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(n + 1):
            t = math.radians(a0 + 90 * i / n)
            pts.append((cx * (w / 2 - r) + r * math.cos(t), cz + cy * (h / 2 - r) + r * math.sin(t)))
    return pts


def loft(rings, material, loc=(0, 0, 0), n=3, ring=False, bevel=.002, segs=2, group="Main", rot=(0, 0, 0)):
    """Tôle emboutie : anneaux (largeur, hauteur, rayon, y[, cz]) reliés. ring=True : cadre percé (boucle fermée)."""
    bm = bmesh.new()
    vs = [[bm.verts.new((x, k[3], z)) for x, z in rrect(k[0], k[1], k[2], n, k[4] if len(k) > 4 else 0)] for k in rings]
    m = len(vs[0])
    for a, b in list(zip(vs, vs[1:])) + ([(vs[-1], vs[0])] if ring else []):
        for i in range(m): bm.faces.new((a[i], a[(i + 1) % m], b[(i + 1) % m], b[i]))
    if not ring: bm.faces.new(vs[0]); bm.faces.new(vs[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return L._add(bm, material, loc, rot, group, bevel, segs)


def sheet(w, h, nx, ny, fn, uv, material="Decal", group="Main"):
    """Feuille imprimée souple : fn(x, z) -> position, uv = (u0, v0, u1, v1) dans l'atlas, face vers -Y."""
    bm = bmesh.new(); ly = bm.loops.layers.uv.new("UV0")
    g = [[bm.verts.new(fn((i / nx - .5) * w, (j / ny - .5) * h)) for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx):
            ix = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            for l, (a, b) in zip(bm.faces.new([g[b][a] for a, b in ix]).loops, ix):
                l[ly].uv = (uv[0] + (uv[2] - uv[0]) * a / nx, uv[1] + (uv[3] - uv[1]) * b / ny)
    o = L._add(bm, material, (0, 0, 0), (0, 0, 0), group, 0, 1); o["fitted"] = True; return o


def slab(w, h, nx, ny, fn, t, material="Paper"):
    """Feuille épaisse fermée (support de sheet) : devant selon fn, dos décalé de t vers le mur."""
    bm = bmesh.new()
    def grid(d): return [[bm.verts.new(Vector(fn((i / nx - .5) * w, (j / ny - .5) * h)) + Vector((0, d, 0))) for i in range(nx + 1)] for j in range(ny + 1)]
    f, b = grid(0), grid(t)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((f[j][i], f[j][i + 1], f[j + 1][i + 1], f[j + 1][i])); bm.faces.new((b[j][i], b[j + 1][i], b[j + 1][i + 1], b[j][i + 1]))
    rim = lambda g: g[0] + [r[-1] for r in g[1:]] + g[-1][-2::-1] + [r[0] for r in g[-2:0:-1]]
    F, B = rim(f), rim(b)
    for i in range(len(F)): bm.faces.new((F[i], B[i], B[(i + 1) % len(F)], F[(i + 1) % len(F)]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return L._add(bm, material, (0, 0, 0), (0, 0, 0), "Main", 0, 1)


def disc(name, r, loc, zoom=.42, seg=20):
    """Cadran rond découpé dans une décal carrée."""
    u0, v0, u1, v1 = L._decals[name]["uv"]; bm = bmesh.new(); ly = bm.loops.layers.uv.new("UV0")
    a = [(math.cos(2 * math.pi * i / seg), math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    f = bm.faces.new([bm.verts.new((c * r, 0, s * r)) for c, s in a])
    for l, (c, s) in zip(f.loops, a): l[ly].uv = (u0 + (u1 - u0) * (.5 + c * zoom), v0 + (v1 - v0) * (.5 + s * zoom))
    o = L._add(bm, "Decal", loc, (0, 0, 0), "Main", 0, 1); o["fitted"] = True; return o


def crop(name, a, b, c, d):
    """Sous-zone (0..1) d'une décal."""
    u0, v0, u1, v1 = L._decals[name]["uv"]
    return (u0 + (u1 - u0) * a, v0 + (v1 - v0) * b, u0 + (u1 - u0) * c, v0 + (v1 - v0) * d)


def bolt(x, y, z, r=.008, material="BrushedMetal", bevel=True):
    """Boulon six pans et sa rondelle, posé sur une face regardant -Y. bevel=False : version légère."""
    cyl(r * 1.45, .003, (x, y - .001, z), "BrushedMetal", axis="Y", seg=10, bevel=0)
    cyl(r, r * .8, (x, y - .002 - r * .4, z), material, axis="Y", seg=6, bevel=r * .15 if bevel else 0, segs=1, rot=(0, (x * 971 + z * 577) % 60, 0))


def tete(x, y, z, r, h=None, material="BrushedMetal", seg=8):
    """Petite tête bombée légère, posée en y et saillante vers -Y."""
    h = h or r * .6
    return lathe([(r, -.001), (r, h * .55), (r * .68, h), (0, h)], (x, y, z), material, axis="Y", seg=seg)


def slot(x, y, z, r=.007, a=30, material="BrushedMetal"):
    """Vis à fente : tête bombée et trait sombre."""
    k = r / .007
    lathe([(r, -.001), (r, .0012 * k), (r * .72, .0028 * k), (0, .0035 * k)], (x, y, z), material, axis="Y", seg=10)
    box((r * 1.75, .0024 * k, r * .3), (x, y - .0026 * k, z), "DarkMetal", bevel=0, rot=(0, a, 0))


def gland(x, y, z, r, up=1):
    """Presse-étoupe vertical : contre-écrou, corps, chapeau."""
    cyl(r * 1.75, .008, (x, y, z + up * .003), "BrushedMetal", seg=6, bevel=.001, segs=1)
    cyl(r * 1.45, .02, (x, y, z + up * .014), "BrushedMetal", seg=12, bevel=0)
    cyl(r * 1.65, .012, (x, y, z + up * .026), "BrushedMetal", seg=6, bevel=.0015, segs=1, rot=(0, 0, 17))


def clamp_(x, y, z, r):
    """Collier : patte au mur, entretoise, bague."""
    box((r * 2 + .046, .004, .018), (x, -.002, z), "BrushedMetal", bevel=0)
    box((r * 1.3, -y, .014), (x, y / 2, z), "BrushedMetal", bevel=0)
    cyl(r + .0028, .016, (x, y, z), "BrushedMetal", seg=14, bevel=0)
    for s in (-1, 1): cyl(.005, .004, (x + s * (r + .013), -.005, z), "DarkMetal", axis="Y", seg=6, bevel=0)


def conduit(x, y, z0, z1, r, clamps, joint=None):
    cyl(r, z1 - z0, (x, y, (z0 + z1) / 2), "Pipe", seg=14, bevel=0)
    for z in clamps: clamp_(x, y, z, r)
    if joint: cyl(r + .003, .045, (x, y, joint), "Pipe", seg=14, bevel=.0015, segs=1)


def move(objs, M):
    """Déplace un sous-ensemble déjà construit."""
    for o in objs: o.matrix_world = M @ o.matrix_world


def ringwire(r, a, y, material, seg=36, k=1.0, n=6):
    """Fil rond fermé en anneau (ovale si k<1), dans un plan parallèle au mur."""
    P = [(r + a * math.cos(t), y + a * math.sin(t)) for t in (2 * math.pi * i / n for i in range(n))]
    bm = bmesh.new(); g = [[bm.verts.new((q * math.cos(u), -h, q * math.sin(u) - r * (1 - k) * math.sin(u))) for q, h in P] for u in (2 * math.pi * j / seg for j in range(seg))]
    for j in range(seg):
        for i in range(n): bm.faces.new((g[j][i], g[j][(i + 1) % n], g[(j + 1) % seg][(i + 1) % n], g[(j + 1) % seg][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return L._add(bm, material, (0, 0, 0), (0, 0, 0), "Main", 0, 1)


# ---------- Modèles ----------

def ClockHousing():
    begin()
    # Caisse : semelle, flanc, face arrondie, puis tableau en pente jusqu'au fond.
    loft([(1.455, .47, .02, 0), (1.455, .47, .02, -.022), (1.484, .50, .035, -.024), (1.484, .50, .035, -.062), (1.470, .486, .03, -.074), (1.446, .462, .022, -.080),
          (1.372, .392, .014, -.080), (1.352, .372, .008, -.074), (1.342, .362, .004, -.026), (1.342, .362, .004, -.006)], "PaintedMetal", ring=True, bevel=.0015, segs=1)
    box((1.37, .026, .39), (0, -.017, 0), "DarkMetal", bevel=0)                      # fond d'affichage, plan y=-0.03, laissé vide
    loft([(1.352, .372, .008, -.071), (1.352, .372, .008, -.077), (1.336, .356, .006, -.077), (1.336, .356, .006, -.071)], "Rubber", ring=True, bevel=0)  # joint
    # Casquette pare-reflets et ses joues.
    extrude([(-.076, .205), (-.076, .211), (-.0985, .2045), (-.0995, .194), (-.097, .194), (-.0955, .202)], 1.40, "PaintedMetal", bevel=.0008, segs=1)
    for s in (-1, 1): extrude([(-.076, .211), (-.0985, .2045), (-.0995, .194), (-.076, .15)], .004, "PaintedMetal", x=s * .699, bevel=0)
    for x in (-.6, -.3, 0, .3, .6): screw((x, -.0815, .2185), r=.0055)
    for x in (-.708, .708):
        for z in (-.2145, 0, .2145): slot(x, -.080, z, .0075, 25 + z * 200 + x * 40)
    for x in (-.36, .36): slot(x, -.080, -.2145, .0075, 70 + x * 90)
    # Charnières du cadre (il bascule vers le bas) et fentes d'aération.
    for x in (-.5, .5):
        cyl(.006, .11, (x, -.066, -.2505), "BrushedMetal", axis="X", seg=10, bevel=.001, segs=1)
        for d in (-.018, .018): cyl(.0066, .002, (x + d, -.066, -.2505), "DarkMetal", axis="X", seg=10, bevel=0)
    for i in range(9): box((.004, .003, .02), (-.17 + i * .011, -.0798, -.2145), "Rubber", bevel=0, rot=(0, 18, 0))
    decal("PlaqueSerie", (0, -.0825, -.2145), height=.031); box((.088, .003, .034), (0, -.0802, -.2145), "BrushedMetal", bevel=.001, segs=1)
    for s in (-1, 1):                                                               # grenouillères latérales
        box((.008, .03, .05), (s * .743, -.045, .1), "BrushedMetal", bevel=.002, segs=1); box((.005, .012, .034), (s * .7475, -.05, .092), "BrushedMetal", bevel=.002, segs=1)
    gland(.52, -.043, .25, .013); conduit(.52, -.043, .27, .60, .013, (.36, .56), .46)
    finish("ClockHousing", budget=3000)


def WallSign():
    begin()
    W, H = 1.20, .46
    loft([(W - .01, H - .01, .02, 0), (W, H, .025, -.003), (W, H, .025, -.010), (W - .006, H - .006, .022, -.014), (W - .014, H - .014, .018, -.014), (W - .022, H - .022, .014, -.009)],
         "PaintedMetal", n=4, bevel=0)                                               # tôle à bord roulé
    loft([(W - .026, H - .026, .014, -.006), (W - .026, H - .026, .014, -.0102), (1.092, .352, .008, -.0102), (1.092, .352, .008, -.006)], "Hazard", ring=True, bevel=0)
    loft([(1.10, .36, .012, -.006), (1.10, .36, .012, -.0115), (1.094, .354, .010, -.0135), (1.086, .346, .008, -.0135), (1.078, .338, .006, -.011)], "DarkMetal", bevel=0)
    # Émail très légèrement bombé.
    b = lambda x, z: (x, -.0125 - .004 * (1 - (x / .54) ** 2) * (1 - (z / .18) ** 2), z)
    slab(1.066, .3553 * 1.066 / 1.08 - .012, 6, 3, lambda x, z: Vector(b(x, z)) + Vector((0, .0012, 0)), .003)
    sheet(1.068, .356 - .018, 6, 3, b, crop("PanneauAcces", .004, .02, .996, .98))
    for x in (-.5725, .5725):
        for z in (-.2025, .2025): bolt(x, -.0095, z, .0095)
    for x in (-.4586, .4586): slot(x, -.0137, -.0005, .0185, 60 + x * 80)                # vis réelles sur les trous imprimés
    for x in (-.4, .4): box((.05, .008, .40), (x, -.002, 0), "DarkMetal", bevel=0)      # rails de fixation au dos
    finish("WallSign", budget=1500)


def VentGrille():
    begin()
    W, H, o, cz = .70, .45, .60, .035; oh = .30
    # Cadre profond : bride murale, caisson, retour intérieur.
    loft([(W, H, .012, 0), (W, H, .012, -.004), (W - .036, H - .036, .012, -.006), (W - .040, H - .040, .014, -.062), (W - .052, H - .052, .010, -.068),
          (o + .008, oh + .008, .006, -.068, cz), (o, oh, .005, -.064, cz), (o, oh, .005, -.004, cz)], "PaintedMetal", ring=True, bevel=.0015, segs=2)
    box((o + .02, .003, oh + .02), (0, -.006, cz), "Rubber", bevel=0)                 # conduit noir
    n = 8; p = oh / n
    for i in range(n):                                                               # lames pare-pluie à bord tombé
        z = cz - oh / 2 + p * (i + .5)
        extrude([(-.014, .021), (-.052, -.006), (-.0535, -.0155), (-.0560, -.0155), (-.0550, -.0045), (-.014, .024)], o + .006, "PaintedMetal", bevel=.0006, segs=1, loc=(0, 0, z))
    for x in (-.15, .15): box((.012, .026, oh + .008), (x, -.047, cz), "PaintedMetal", bevel=.001, segs=1)      # raidisseurs
    for i in range(5): cyl(.0018, oh + .01, (-.24 + i * .12, -.012, cz), "BrushedMetal", seg=5, bevel=0)          # barreaux anti-intrusion
    for x in (-.325, 0, .325):
        for z in (-.215, .215):
            if x or z: slot(x * 1.05, -.003, z * 1.004, .0055, 35 + x * 130)
    for z in (-.075, .075):
        for s in (-1, 1): slot(s * .341, -.003, z, .0055, 80)
    for s in (-1, 1): bolt(s * .3075, -.068, .192, .0055); bolt(s * .3075, -.068, -.122, .0055)
    decal("PochoirVentilation", (-.05, -.0692, -.158), height=.062)
    # Commande de registre : secteur, axe, levier.
    box((.13, .003, .034), (.215, -.0690, -.158), "DarkMetal", bevel=.0012, segs=1)
    box((.09, .001, .007), (.215, -.0707, -.158), "Rubber", bevel=0)
    box((.007, .024, .011), (.190, -.080, -.158), "BrushedMetal", bevel=.001, segs=1); sphere(.0095, (.190, -.096, -.158), "Bakelite", seg=12, rings=8)
    for s in (-1, 1): screw((.215 + s * .056, -.0715, -.158), r=.0045)
    finish("VentGrille", budget=4000)


def JunctionBox():
    begin()
    loft([(.29, .39, .016, 0), (.29, .39, .016, -.088), (.272, .372, .012, -.092)], "PaintedMetal", n=3, bevel=.002, segs=1)
    loft([(.282, .382, .012, -.086), (.282, .382, .012, -.098)], "Rubber", n=3, bevel=0)  # joint
    loft([(.30, .40, .018, -.095), (.30, .40, .018, -.108), (.290, .390, .016, -.114), (.236, .336, .014, -.114), (.226, .326, .012, -.121)], "PaintedMetal", n=3, bevel=.0015, segs=1)
    for x in (-.132, .132):
        for z in (-.182, 0, .182): bolt(x, -.1138, z, .0075)
    for x in (-.115, .115):                                                          # pattes murales
        for s in (-1, 1): box((.036, .005, .05), (x, -.0025, s * .205), "PaintedMetal", bevel=.0015, segs=1)
        bolt(x, -.005, -.217, .006)
    decal("TriangleElectrique", (0, -.1222, .045), width=.15)
    box((.112, .003, .030), (0, -.1215, -.075), "Bakelite", bevel=.001, segs=1); decal("EtiqTension", (0, -.1238, -.075), width=.100)
    for s in (-1, 1): tete(s * .0525, -.1228, -.075, .0028)
    box((.084, .0025, .033), (0, -.1212, -.125), "BrushedMetal", bevel=.001, segs=1); decal("PlaqueSerie", (0, -.1235, -.125), width=.078)
    # Charnière à piano côté gauche, borne de terre côté droit.
    for i in range(5): cyl(.0058, .058, (-.1525, -.100, -.12 + i * .06), "BrushedMetal", seg=8, bevel=0)
    cyl(.007, .014, (.149, -.045, -.14), "BrushedMetal", axis="X", seg=6, bevel=.001, segs=1)
    tube([(.156, -.045, -.14), (.170, -.045, -.150), (.168, -.030, -.185), (.160, -.012, -.215), (.158, .002, -.222)], .0032, "Rubber", seg=6, res=3)
    # Trois tubes montants, un départ souple en bas, un bouchon.
    for x, r in ((-.088, .0125), (0, .0165), (.088, .0125)):
        gland(x, -.048, .195, r); conduit(x, -.048, .215, 1.10, r, (), .72 if x else .60)
        for z in (.42, .98):                                                         # colliers sur rail
            cyl(r + .0028, .018, (x, -.048, z), "BrushedMetal", seg=14, bevel=0); box((r * 1.1, .014, .012), (x, -.048 - r - .004, z), "BrushedMetal", bevel=.001, segs=1)
            tete(x, -.048 - r - .0105, z, .0042, material="DarkMetal")
    for z in (.42, .98):
        extrude([(0, -.014), (-.036, -.014), (-.036, -.004), (-.033, -.004), (-.033, .004), (-.036, .004), (-.036, .014), (0, .014)], .25, "DarkMetal", bevel=0, loc=(0, 0, z))
        for s in (-1, 1): box((.036, .004, .028), (s * .142, -.002, z), "DarkMetal", bevel=0); bolt(s * .1445, -.0035, z, .0055, bevel=False)
    gland(-.07, -.05, -.195, .0095, -1); gland(.045, -.05, -.195, .0085, -1); sphere(.0125, (.045, -.05, -.226), "Bakelite", scale=(1, 1, .6), seg=10, rings=5)
    tube([(-.07, -.05, -.215), (-.070, -.049, -.240), (-.058, -.037, -.264), (-.047, -.014, -.274), (-.045, .001, -.275)], .0085, "Rubber", seg=10, res=3)
    cyl(.017, .008, (-.045, -.004, -.275), "BrushedMetal", axis="Y", seg=12, bevel=.002, segs=1)
    finish("JunctionBox", budget=5000)


def Extinguisher():
    begin()
    R, Y = .072, -.098
    # Corps : jupe, virole, ogive, col.
    lathe([(0, -.258), (.050, -.260), (.062, -.262), (.066, -.274), (.070, -.274), (R, -.268), (R, -.235), (R + .0015, -.233), (R + .0015, -.227), (R, -.225), (R, .092), (R + .0012, .094), (R + .0012, .099), (.0705, .101),
           (.066, .121), (.056, .139), (.041, .152), (.026, .159), (.022, .163), (.022, .170), (0, .170)], (0, Y, 0), "RedPaint", seg=44)
    lathe([(.0665, -.2752), (.0735, -.2752), (.0750, -.268), (.0750, -.250), (R - .001, -.247)], (0, Y, 0), "Rubber", seg=44)
    # Robinet : bague moletée, corps, chape.
    cyl(.026, .012, (0, Y, .174), "BrushedMetal", seg=12, bevel=.0015, segs=1)
    cyl(.0175, .034, (0, Y, .192), "BrushedMetal", seg=16, bevel=.002, segs=1)
    box((.052, .030, .022), (0, Y, .207), "BrushedMetal", bevel=.003)
    # Poignée fixe et levier (profils selon X : rot z=90, y négatif -> +X).
    extrude([(.018, .214), (-.030, .214), (-.060, .206), (-.105, .199), (-.112, .190), (-.115, .192), (-.109, .204), (-.060, .2115), (-.030, .2195), (.018, .2195)], .024, "DarkMetal", bevel=.0012, segs=1, rot=(0, 0, 90), loc=(0, Y, 0))
    extrude([(.024, .216), (.020, .238), (-.004, .240), (-.055, .256), (-.108, .275), (-.111, .271), (-.056, .248), (-.012, .233), (-.006, .216)], .020, "RedPaint", bevel=.0014, segs=1, rot=(0, 0, 90), loc=(0, Y, 0))
    for s in (-1, 1): box((.032, .003, .026), (-.008, Y + s * .0125, .224), "BrushedMetal", bevel=.001, segs=1)
    cyl(.0035, .034, (-.012, Y, .230), "BrushedMetal", axis="Y", seg=8, bevel=.0008, segs=1)
    # Goupille, anneau, plomb.
    cyl(.0022, .046, (.022, Y - .004, .2245), "BrushedMetal", axis="Y", seg=6, bevel=0)
    tube([(.022 + .0135 * math.sin(t), Y - .027, .2135 + .0135 * math.cos(t)) for t in (2 * math.pi * i / 8 for i in range(8))], .0017, "BrushedMetal", seg=6, res=3, cyclic=True)
    # Manomètre.
    cyl(.006, .016, (0, Y - .021, .192), "BrushedMetal", axis="Y", seg=8, bevel=0)
    lathe([(0, 0), (.019, 0), (.0215, .003), (.0215, .012), (.0185, .0135), (.0180, .0105), (0, .0105)], (0, Y - .028, .189), "BrushedMetal", axis="Y", seg=24)
    disc("CadranPression", .0178, (0, Y - .0395, .189))
    # Flexible, raccord, tromblon et sa pince.
    cyl(.0095, .020, (-.033, Y, .205), "BrushedMetal", axis="X", seg=6, bevel=.0012, segs=1)
    tube([(-.034, Y, .205), (-.066, Y - .002, .203), (-.096, Y - .008, .165), (-.103, Y - .014, .09), (-.100, Y - .018, -.02), (-.098, Y - .018, -.085)], .0078, "Rubber", seg=16, res=6)
    lathe([(0, .0), (.010, .0), (.0115, -.004), (.0115, -.022), (.0095, -.026), (.0125, -.060), (.0205, -.120), (.0225, -.123), (.0195, -.123), (.0110, -.062), (0, -.060)], (-.098, Y - .018, -.072), "Bakelite", seg=18)
    lathe([(R - .001, -.007), (R + .0022, -.006), (R + .0022, .006), (R - .001, .007)], (0, Y, -.105), "DarkMetal", seg=44)
    cyl(.0135, .012, (-.098, Y - .018, -.105), "DarkMetal", seg=12, bevel=.001, segs=1); box((.026, .010, .010), (-.082, Y - .014, -.105), "DarkMetal", bevel=.001, segs=1)
    # Support mural : platine, berceau, sangle à boucle.
    box((.075, .005, .45), (0, -.0025, -.02), "DarkMetal", bevel=.0015, segs=1)
    for z in (.055, -.195): box((.045, .030, .026), (0, -.017, z), "DarkMetal", bevel=.002, segs=1)
    lathe([(R - .001, -.012), (R + .0024, -.011), (R + .0024, .011), (R - .001, .012)], (0, Y, .055), "BrushedMetal", seg=44)
    lathe([(R - .001, -.012), (R + .0024, -.011), (R + .0024, .011), (R - .001, .012)], (0, Y, -.195), "DarkMetal", seg=44)
    box((.034, .010, .030), (.0, Y - R - .004, .055), "BrushedMetal", bevel=.002, segs=1); box((.030, .005, .014), (.006, Y - R - .011, .055), "BrushedMetal", bevel=.0015, segs=1, rot=(0, 0, -8))
    for z in (.182, -.228): slot(0, -.005, z, .007, 50)
    # Étiquettes cintrées sur la virole : notice (lignes) et plaque constructeur.
    wrap = lambda cz, d: (lambda x, z: ((R + d) * math.sin(x / R), Y - (R + d) * math.cos(x / R), cz + z))
    slab(.114, .118, 10, 1, wrap(-.030, .0010), .001)
    sheet(.108, .066, 10, 1, wrap(-.0515, .0018), crop("PageGauche", .09, .20, .91, .57))
    sheet(.108, .0396, 10, 1, wrap(.0045, .0018), L._decals["PlaqueSerie"]["uv"])
    # Fiche de contrôle pendue au col.
    tube([(.018, Y - .016, .172), (.040, Y - .034, .160), (.055, Y - .044, .140)], .0010, "Leather", seg=4, res=3)
    M = Matrix.Translation((.056, Y - .0525, .116)) @ Matrix.Rotation(math.radians(24), 4, "Z") @ Matrix.Rotation(math.radians(-16), 4, "X") @ Matrix.Rotation(math.radians(-7), 4, "Y")
    move([box((.036, .0008, .050), (0, 0, 0), "Paper", bevel=0), decal("PageDroite", (0, -.0012, -.001), width=.034)], M)
    finish("Extinguisher", budget=7000)


def EmergencyLight():
    begin()
    k = .68; ov = lambda o: taper(o, lambda v: Vector((v.x, v.y, v.z * k)))              # cercle -> ovale « tortue »
    ov(lathe([(0, 0), (.121, 0), (.123, .003), (.123, .012), (.117, .016), (.111, .046), (.116, .050), (.117, .062), (.113, .066), (.100, .066), (.097, .060), (0, .060)], (0, 0, 0), "RedPaint", axis="Y", seg=36))
    ov(lathe([(.112, .046), (.1185, .050), (.1185, .054), (.112, .058)], (0, 0, 0), "Rubber", axis="Y", seg=36))
    ov(lathe([(.097, .052), (.097, .070), (.092, .084), (.080, .097), (.060, .107), (.035, .113), (0, .115)], (0, 0, 0), "Indicator", axis="Y", seg=32, group="Indicator"))
    # Pattes, boulons.
    for s in (-1, 1):
        loft([(.046, .046, .018, -.001), (.046, .046, .018, -.010), (.040, .040, .016, -.012)], "RedPaint", loc=(s * .117, 0, 0), bevel=0); bolt(s * .1285, -.012, 0, .0065)
    # Cage : couronne, arceaux qui suivent le verre, cerclage médian.
    # (sections planes d'un ellipsoïde un peu plus grand que le verre)
    ringwire(.106, .0042, .069, "BrushedMetal", 36, k)
    def arc(p0, lim, amp, along):
        q = math.sqrt(1 - (p0 / lim[0]) ** 2); pts = []
        for t in (0, 25, 55, 90, 125, 155, 180):
            c, s_ = math.cos(math.radians(t)) * lim[1] * q, -.066 - amp * q * math.sin(math.radians(t)); pts.append((p0, s_, c) if along == "z" else (c, s_, p0))
        tube(pts, .0027, "BrushedMetal", seg=8, res=3)
    for x in (-.056, 0, .056): arc(x, (.106, .106 * k), .057, "z")
    for z in (-.028, .028): arc(z, (.106 * k, .106), .061, "x")
    for a in (35, 145, 215, 325):                                                    # vis de la couronne
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); tete(.108 * c, -.062, .108 * k * s, .0055, .012)
    # Arrivée de câble : bossage, presse-étoupe, câble qui rentre dans le mur.
    cyl(.017, .02, (0, -.028, .079), "RedPaint", seg=14, bevel=.002, segs=1); gland(0, -.028, .087, .0085)
    tube([(0, -.028, .108), (0, -.028, .135), (0, -.018, .152), (0, .002, .156)], .0068, "Rubber", seg=8, res=4)
    cyl(.013, .006, (0, -.003, .156), "BrushedMetal", axis="Y", seg=10, bevel=.001, segs=1)
    finish("EmergencyLight", budget=4000)


def Loudspeaker():
    begin()
    P = []; a = P.append
    # Pavillon replié (axe -Y, pivot à l'origine locale).
    a(lathe([(0, .02), (.044, .02), (.050, .038), (.066, .070), (.092, .100), (.128, .127), (.166, .149), (.192, .163), (.200, .168), (.2035, .176), (.2005, .184), (.194, .184), (.188, .177),
             (.162, .163), (.122, .141), (.086, .113), (.060, .083), (.044, .055), (0, .050)], (0, 0, 0), "PaintedMetal", axis="Y", seg=42))
    a(lathe([(0, .052), (.030, .056), (.052, .088), (.066, .128), (.068, .150), (.064, .157), (.050, .161), (.022, .164), (0, .165)], (0, 0, 0), "DarkMetal", axis="Y", seg=20))
    # Grille de protection : anneaux et rayons soudés sur un moyeu.
    for r, q in ((.070, 24), (.110, 32), (.150, 36)): a(ringwire(r, .0024, .177, "BrushedMetal", q, n=5))
    for i in range(16):
        t = math.radians(22.5 * i); r0 = .012 if i % 4 == 0 else .070 if i % 2 == 0 else .110
        a(box((.1935 - r0, .0038, .0038), ((.1935 + r0) / 2 * math.cos(t), -.177, (.1935 + r0) / 2 * math.sin(t)), "BrushedMetal", bevel=0, rot=(0, -math.degrees(t), 0)))
    a(cyl(.022, .018, (0, -.171, 0), "BrushedMetal", axis="Y", seg=14, bevel=.003, segs=1))
    # Moteur à chambre de compression : fût, bride boulonnée, ailettes, culot.
    a(cyl(.056, .105, (0, .022, 0), "PaintedMetal", axis="Y", seg=20, bevel=.005, segs=1)); a(cyl(.064, .012, (0, -.020, 0), "PaintedMetal", axis="Y", seg=20, bevel=.002, segs=1))
    for y in (.040, .052, .064): a(cyl(.0590, .005, (0, y, 0), "DarkMetal", axis="Y", seg=20, bevel=0))
    for i in range(6):
        t = math.radians(60 * i + 30); a(cyl(.0045, .018, (.057 * math.cos(t), -.022, .057 * math.sin(t)), "BrushedMetal", axis="Y", seg=6, bevel=0))
    # Boîtier transformateur sous le fût.
    a(box((.062, .072, .036), (0, .024, -.066), "PaintedMetal", bevel=.003, segs=1)); a(cyl(.009, .020, (0, .030, -.092), "BrushedMetal", seg=6, bevel=0))
    for s in (-1, 1): a(cyl(.0145, .014, (s * .060, .010, 0), "PaintedMetal", axis="X", seg=14, bevel=.001, segs=1))
    T = Matrix.Translation((0, -.150, 0)) @ Matrix.Rotation(math.radians(14), 4, "X"); move(P, T)
    # Étrier mural, axes et molettes.
    py, pz = (T @ Vector((0, .010, 0))).yz
    loft([(.170, .150, .014, 0), (.170, .150, .014, -.006)], "DarkMetal", bevel=.0015, segs=1)
    for s in (-1, 1):
        extrude([(-.004, -.045), (-.004, .045), (-.030, .040), (py - .014, pz + .018), (py - .020, pz), (py - .014, pz - .018), (-.030, -.040)], .006, "DarkMetal", x=s * .0705, bevel=.0012, segs=1)
        cyl(.0065, .034, (s * .078, py, pz), "BrushedMetal", axis="X", seg=8, bevel=0); cyl(.0165, .014, (s * .0835, py, pz), "Bakelite", axis="X", seg=10, bevel=.003, segs=1)
        for z in (-.056, .056): bolt(s * .0705, -.006, z, .0070, bevel=False)
    # Câble : du boîtier à la sortie murale, avec boucle d'égouttage.
    e = T @ Vector((0, .030, -.098))
    tube([tuple(e), (0, e.y + .004, e.z - .040), (.012, e.y + .040, e.z - .085), (.026, -.030, e.z - .075), (.030, -.012, -.150), (.030, -.004, -.140)], .0060, "Rubber", seg=8, res=3)
    loft([(.050, .050, .010, 0), (.050, .050, .010, -.012), (.042, .042, .008, -.016)], "BrushedMetal", loc=(.030, 0, -.140), bevel=0)
    for s in (-1, 1): tete(.030 + s * .016, -.0155, -.140 + s * .016, .0035, material="DarkMetal")
    finish("Loudspeaker", budget=5000)


def PosterFrame():
    begin()
    W, H = .50, .50 / .7; cx = -.165
    def curl(x, z):
        """Papier gondolé : ventre entre les punaises, coins bas qui rebiquent."""
        u, v = x / (W / 2), z / (H / 2); d = .002
        d += .006 * (1 - u * u) * max(0, abs(v)) ** 3 + .008 * (1 - v * v) * abs(u) ** 3 * (1.0 if u > 0 else .6) + .003 * math.cos(v * 5 + u)** 2 * (1 - abs(u)) * (1 - abs(v))
        d += 1.5 * max(0, (u - v) / 2 - .84) ** 1.5 * .30 + max(0, (-u - v) / 2 - .87) ** 1.5 * .25 + max(0, (u + v) / 2 - .88) ** 1.5 * .2
        return (cx + x, -d - .0016, z)
    slab(W + .004, H + .004, 8, 9, lambda x, z: Vector(curl(x * W / (W + .004), z * H / (H + .004))) + Vector((x * .008, .0009, z * .006)), .0007)
    sheet(W, H, 8, 9, curl, L._decals["Affiche"]["uv"])
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (W / 2 - .020), sz * (H / 2 - .020); y = curl(x, z)[1]
            lathe([(.0085, -.002), (.0095, 0), (.0080, .003), (.0035, .0048), (0, .0052)], (cx + x, y - .0004, z), "BrushedMetal", axis="Y", seg=8)
    # Planchette à pince, pendue à un clou, un peu de travers.
    P = []; a = P.append; h = .24 / .75 * .9; w = h * .75
    a(box((.255, .006, .370), (0, -.004, -.01), "Leather", bevel=.0022, segs=1))
    f = lambda x, z: (x, -.0092 - .010 * max(0, -z / (h / 2) - .45) ** 2 * (1.3 + x / w * 1.4), z - .020)
    a(slab(w + .002, h + .002, 3, 5, lambda x, z: Vector(f(x, z)) + Vector((0, .0009, 0)), .0014)); a(sheet(w, h, 3, 5, f, L._decals["FeuilleOrdre"]["uv"]))
    a(slab(w + .002, h + .002, 1, 1, lambda x, z: (x + .004, -.0074, z - .024), .0008))
    a(extrude([(-.006, .128), (-.006, .168), (-.012, .168), (-.019, .156), (-.0125, .133), (-.0135, .124), (-.0095, .122)], .115, "BrushedMetal", bevel=.0012, segs=1))
    a(cyl(.0042, .122, (0, -.016, .160), "BrushedMetal", axis="X", seg=8, bevel=0))
    for s in (-1, 1): a(screw((s * .040, -.0165, .1455), r=.0045, material="DarkMetal"))
    a(tube([(-.012, -.010, .166), (-.013, -.009, .186), (0, -.008, .198), (.013, -.009, .186), (.012, -.010, .166)], .0016, "BrushedMetal", seg=4, res=3))
    move(P, Matrix.Translation((.262, 0, -.02)) @ Matrix.Rotation(math.radians(2.5), 4, "Y"))
    n = Matrix.Rotation(math.radians(2.5), 4, "Y") @ Vector((0, 0, .1945))
    cyl(.0022, .020, (.262 + n.x, -.010, n.z - .02), "DarkMetal", axis="Y", seg=6, bevel=0); cyl(.0050, .003, (.262 + n.x, -.0205, n.z - .02), "BrushedMetal", axis="Y", seg=10, bevel=.0008, segs=1)
    finish("PosterFrame", budget=1500, mask=512)


for fn in (ClockHousing, WallSign, VentGrille, JunctionBox, Extinguisher, EmergencyLight, Loudspeaker, PosterFrame):
    if ONLY in (None, fn.__name__): fn()
