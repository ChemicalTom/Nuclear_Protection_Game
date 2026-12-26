"""Serrures et tableau électrique : KeyPost, NuclearLock, FuseBox."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
import bmesh, math
from contextlib import contextmanager
from mathutils import Matrix, Vector
import np_lib as n
from np_lib import begin, box, cyl, sphere, extrude, lathe, tube, decal, cut, finish

IND = dict(group="Indicator")


# ---------- Aides communes ----------

@contextmanager
def repere(M):
    """Les pièces créées dans le bloc sont exprimées dans le repère local M (ex. face inclinée)."""
    k = len(n._parts)
    yield
    for o in n._parts[k:]: o.matrix_world = M @ o.matrix_world


def incline(y, z, deg, x=0):
    """Repère d'une face basculée en arrière de deg degrés (local -Y = normale de la face)."""
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(-deg), 4, "X")


def anneau(r1, r2, h, loc, m, axis="Y", seg=32, ch=.0015, group="Main"):
    """Bague chanfreinée, posée sur loc et dressée vers -Y (ou +Z / +X)."""
    return lathe([(r2, 0), (r2, h - ch), (r2 - ch, h), (r1 + ch, h), (r1, h - ch), (r1, 0)], loc, m, axis=axis, seg=seg, group=group)


def secteur(r1, r2, a0, a1, ep, loc, m, seg=16):
    """Portion d'anneau plate face à -Y ; angles en degrés, 0 = midi, sens horaire."""
    bm = bmesh.new(); rows = []
    for i in range(seg + 1):
        t = math.radians(a0 + (a1 - a0) * i / seg); s, c = math.sin(t), math.cos(t)
        rows.append([bm.verts.new((r * s, y, r * c)) for r, y in ((r1, 0), (r1, -ep), (r2, -ep), (r2, 0))])
    for p, q in zip(rows, rows[1:]):
        for i in range(4): bm.faces.new((p[i], p[(i + 1) % 4], q[(i + 1) % 4], q[i]))
    bm.faces.new(rows[0]); bm.faces.new(rows[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return n._add(bm, m, loc, (0, 0, 0), "Main", 0, 1)


def pion(r, h, loc, m, axis="Y", seg=8, ch=None, s=1):
    """Petit cylindre chanfreiné sans face arrière (économe). loc = pied, dressé vers -Y, +X ou +Z ; s=-1 inverse."""
    ch = min(r, h) * .3 if ch is None else ch
    return lathe([(r, 0), (r, s * (h - ch)), (r - ch, s * h), (0, s * h)], loc, m, axis=axis, seg=seg)


def screw(loc, axis="Y", r=.006, material="BrushedMetal", group="Main", s=1):
    """Tête de vis bombée légère (40 triangles), pied enfoncé dans la tôle."""
    return lathe([(r, -s * r * .4), (r, s * r * .2), (r * .62, s * r * .5), (0, s * r * .55)], loc, material, axis=axis, seg=8, group=group)


def boulon(loc, axis="Y", r=.011, m="BrushedMetal", s=1):
    """Rondelle + écrou six pans + bout de tige. s = sens (+1 : vers -Y, +X ou +Z)."""
    d = Vector({"X": (1, 0, 0), "Y": (0, -1, 0), "Z": (0, 0, 1)}[axis]) * s; p = Vector(loc)
    lathe([(r * 1.5, -s * .001), (r * 1.5, s * r * .25), (r * .7, s * r * .25)], p, m, axis=axis, seg=10)
    pion(r, r * .85, p + d * r * .2, m, axis, 6, r * .14, s)
    pion(r * .5, r * .5, p + d * r * .95, m, axis, 6, r * .12, s)


def gaine(points, r, m, pas=.015, seg=8, group="Main"):
    """Gaine armée annelée le long d'une courbe lissée."""
    P = [Vector(p) for p in points]; P = [2 * P[0] - P[1], *P, 2 * P[-1] - P[-2]]; c = []
    for a, b, d, e in zip(P, P[1:], P[2:], P[3:]):
        k = max(2, int((d - b).length / pas * 2))
        for i in range(k):
            t = i / k; c.append(.5 * (2 * b + (d - a) * t + (2 * a - 5 * b + 4 * d - e) * t * t + (3 * b - a - 3 * d + e) * t ** 3))
    c.append(P[-2]); bm = bmesh.new(); rows = []; ref = Vector((0, 1, 0))
    for i, p in enumerate(c):
        d = (c[min(i + 1, len(c) - 1)] - c[max(i - 1, 0)]).normalized(); u = d.cross(ref).normalized(); v = d.cross(u)
        q = r * (1 if i % 2 else .60)
        rows.append([bm.verts.new(p + (u * math.cos(t) + v * math.sin(t)) * q) for t in (2 * math.pi * j / seg for j in range(seg))])
    for p, q in zip(rows, rows[1:]):
        for j in range(seg): bm.faces.new((p[j], p[(j + 1) % seg], q[(j + 1) % seg], q[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return n._add(bm, m, (0, 0, 0), (0, 0, 0), group, 0, 1)


def presse_etoupe(loc, r, m="BrushedMetal", s=1, h=.03):
    """Presse-étoupe vertical : embase six pans, corps, écrou de serrage."""
    x, y, z = loc
    pion(r * 1.6, h * .3, (x, y, z), m, "Z", 6, .0012, s)
    pion(r * 1.3, h * .72, (x, y, z), m, "Z", 10, .001, s)
    lathe([(r * 1.5, s * h * .66), (r * 1.5, s * h * .94), (r * 1.38, s * h), (r * .9, s * h)], (x, y, z), m, seg=6); lathe([(r * 1.2, s * h * .661), (r * 1.5, s * h * .66)], (x, y, z), m, seg=6)


def ouies(x, y, z0, z1, w, nb, fond=True, s=1):
    """Persiennes d'aération sur une face ; s=-1 : face arrière."""
    if fond: box((w + .012, .004, z1 - z0 + .012), (x, y - s * .001, (z0 + z1) / 2), "DarkMetal", .001, segs=1)
    for i in range(nb):
        z = z0 + (i + .5) * (z1 - z0) / nb
        box((w, .003, (z1 - z0) / nb * .95), (x, y - s * .0075, z), "PaintedMetal", 0, rot=(-32 * s, 0, 0))
    for sx in (-1, 1): box((.006, .014, z1 - z0 + .012), (x + sx * (w / 2 + .003), y - s * .006, (z0 + z1) / 2), "PaintedMetal", .0015, segs=1)


def etiquette(nom, x, y, z, w, m="DarkMetal"):
    """Petite plaque gravée : support mince + décal."""
    h = w / n._decals[nom]["aspect"]
    box((w + .004, .003, h + .004), (x, y - .001, z), m, .0008, segs=1); decal(nom, (x, y - .0038, z), width=w)


def porte_cle(p, nom=None, l=.074, w=.024, m="Hazard"):
    """Anneau brisé + jeton pendant à la verticale sous le point p (trou de la clé)."""
    x, y, z = p; c = z - .020
    tube([(x, y, c + .012), (x + .012, y, c), (x, y, c - .012), (x - .012, y, c)], .0014, "BrushedMetal", seg=4, res=4, cyclic=True)
    t = c - .008
    box((w, .003, l), (x, y - .001, t - l / 2), m, .0012, segs=2, rot=(-3, 0, 0))
    cyl(.0045, .005, (x, y - .001, t - .006), "BrushedMetal", axis="Y", seg=10, bevel=.001, segs=1)
    if nom: decal(nom, (x, y - .0042, t - .013 - (l - .018) / 2), width=l - .018, rot=(-3, 90, 0))


def cadre(w, h, e, ep, m, y=0, b=.002):
    """Cadre rectangulaire de largeur hors tout w x h, baguette e, épaisseur ep, dans le repère local."""
    for s in (-1, 1):
        box((w, ep, e), (0, y - ep / 2 + .001, s * (h - e) / 2), m, b, segs=1)
        box((e, ep - .0006, h - 2 * e + .002), (s * (w - e) / 2, y - ep / 2 + .001, 0), m, b, segs=1)


def cabochon(x, y, z, r, h, m="Indicator", seg=24, nb=6):
    """Voyant vertical : embase métal + dôme (group Indicator)."""
    lathe([(r * 1.32, 0), (r * 1.32, .005), (r * 1.18, .009), (r * 1.08, .013), (0, .013)], (x, y, z), "BrushedMetal", seg=seg)
    d = h - r * .9
    lathe([(r, .010), (r, .012 + d)] + [(r * math.cos(t), .012 + d + r * .9 * math.sin(t)) for t in (math.pi / 2 * i / nb for i in range(1, nb))] + [(0, .012 + d + r * .9)], (x, y, z), m, seg=seg, **IND)


# ---------- KeyPost : clé de tir conventionnelle ----------

def key_post():
    begin()
    # Socle ancré au sol
    box((.40, .40, .024), (0, 0, .012), "DarkMetal", .005)
    box((.30, .28, .05), (0, .01, .045), "Hazard", .006)
    box((.25, .23, .03), (0, .01, .08), "PaintedMetal", .008)
    for sx in (-1, 1):
        for sy in (-1, 1): boulon((sx * .172, sy * .172, .024), "Z", .012)
    # Colonne
    box((.17, .15, .66), (0, .01, .41), "PaintedMetal", .012, segs=3)
    for s in (-1, 1):                                  # goussets latéraux
        extrude([(0, 0), (.036, 0), (0, .12)], .008, "PaintedMetal", bevel=.0015, segs=1, loc=(s * .084, .045, .094), rot=(0, 0, -90 * s))
    extrude([(0, 0), (.036, 0), (0, .12)], .008, "PaintedMetal", bevel=.0015, segs=1, loc=(0, .084, .094))
    # Trappe de visite : joint, porte, charnière piano, deux vis quart de tour
    box((.142, .006, .352), (0, -.066, .465), "Rubber", .001, segs=1)
    box((.134, .012, .344), (0, -.071, .465), "PaintedMetal", .004)
    box((.098, .006, .20), (0, -.076, .475), "PaintedMetal", .0028)
    lathe([(0, 0)] + [(q, .0322 * i + e) for i in range(10) for q, e in ((.0055, 0), (.0055, .0300), (.0040, .0300), (.0040, .0322))] + [(0, .3225)], (-.069, -.0755, .304), "BrushedMetal", seg=7)
    for z in (.34, .59):
        cyl(.012, .006, (.052, -.0785, z), "BrushedMetal", axis="Y", seg=16, bevel=.0015, segs=1)
        box((.017, .004, .004), (.052, -.0825, z), "DarkMetal", .0008, segs=1, rot=(0, 25, 0))
    for x in (-.052, .052):
        for z in (.305, .625): screw((x, -.0785, z), r=.0045)
    decal("PlaqueSerie", (0, -.0802, .505), width=.082)
    decal("TriangleElectrique", (0, -.0802, .43), width=.052)
    ouies(0, -.065, .155, .245, .10, 5)
    # Collier Hazard et platine sous la tête
    box((.182, .162, .05), (0, .01, .685), "Hazard", .004)
    extrude([(-.075, .70), (-.135, .748), (.135, .748), (.09, .70)], .27, "DarkMetal", bevel=.004, segs=1)
    # Conduit rigide le long du flanc droit
    x, y = .108, .03
    cyl(.0125, .60, (x, y, .425), "Pipe", seg=12, bevel=0)
    presse_etoupe((x, y, .066), .0135, h=.055); presse_etoupe((x, y, .742), .0135, s=-1, h=.04)
    for z in (.27, .53):
        box((.028, .024, .02), (.095, y, z), "DarkMetal", .002, segs=1); cyl(.0165, .018, (x, y, z), "BrushedMetal", seg=12, bevel=.0015, segs=1)
        for s in (-1, 1): box((.006, .018, .016), (.0875, y + s * .02, z), "BrushedMetal", 0); screw((.0915, y + s * .023, z), "X", .004)
    # Câble souple au dos
    tube([(-.05, .135, .745), (-.05, .150, .66), (-.05, .108, .52), (-.045, .104, .3), (-.05, .115, .14), (-.05, .15, .06)], .0085, "Rubber", seg=8, res=5)
    for z in (.55, .28): box((.034, .012, .014), (-.047, .102, z), "BrushedMetal", .002, segs=1); screw((-.047, .108, z), r=.004, s=-1)

    # Tête : carter à face inclinée à 25°
    y0, z0, L, a = -.158, .782, .29, math.radians(25); y1, z1 = y0 + L * math.sin(a), z0 + L * math.cos(a)
    extrude([(y0, .745), (y0, z0), (y1, z1), (.140, z1), (.180, z1 - .05), (.180, .745)], .36, "PaintedMetal", bevel=.009, segs=3)
    box((.372, .35, .026), (0, .0110, .758), "Hazard", .004)
    for s in (-1, 1):                                  # joues embouties, vis de fermeture
        extrude([(-.112, .815), (.128, .815), (.128, .955), (.108, .978), (-.036, .978)], .008, "PaintedMetal", x=s * .1795, bevel=.0025, segs=1)
        for yy, zz in ((-.116, .80), (.145, .80), (.135, .985), (-.015, 1.0)): screw((s * .181, yy, zz), "X", .006, s=s)
    with repere(incline((y0 + y1) / 2, (z0 + z1) / 2, 25)):
        cadre(.348, .278, .020, .005, "Hazard")
        box((.300, .004, .230), (0, -.001, 0), "DarkMetal", .002)
        for sx in (-1, 1):
            for sz in (-1, 1): screw((sx * .141, -.0045, sz * .106), r=.005)
        etiquette("PlaqueCle", 0, -.003, .088, .172)
        for s in (-1, 1): screw((s * .0795, -.006, .088), r=.0032)
        c = -.030                                      # centre de la serrure
        etiquette("EtiqVerrou", 0, -.003, c + .0875, .044); etiquette("EtiqArme", .117, -.003, c, .044)
        secteur(.071, .080, 0, 82, .0025, (0, -.0025, c), "BrushedMetal")    # arc de rotation gravé
        for t in (0, 27, 54, 82): secteur(.0665, .0835 if t else .0790, t - 1.6, t + 1.6, .0050, (0, -.0025, c), "Hazard" if t in (0, 82) else "BrushedMetal", 1)
        secteur(.064, .087, 76, 90, .0037, (0, -.0025, c), "RedPaint", 4)
        # Bouton d'essai lampes, à gauche
        anneau(.0125, .0175, .006, (-.117, -.002, c + .012), "BrushedMetal", seg=20); cyl(.0115, .012, (-.117, -.007, c + .012), "RedPaint", axis="Y", seg=20, bevel=.003)
        etiquette("EtiqTest", -.117, -.003, c - .020, .044)
        # Serrure
        anneau(.0585, .064, .006, (0, -.002, c), "BrushedMetal", seg=36)
        lathe([(.058, 0), (.058, .007), (.054, .0105), (.046, .0105), (.0425, .007), (.0425, 0)], (0, -.0025, c), "Indicator", axis="Y", seg=36, **IND)
        lathe([(.042, 0), (.042, .009), (.039, .012), (.031, .012), (.029, .022), (.026, .025), (.0195, .025), (.0195, .022), (0, .022)], (0, -.0025, c), "BrushedMetal", axis="Y", seg=36)
        lathe([(.018, .02), (.018, .027), (.0165, .0285), (0, .0285)], (0, -.0025, c), "BrushedMetal", axis="Y", seg=24)
        box((.0055, .003, .026), (0, -.0305, c), "DarkMetal", .0005, segs=1)
        for i in range(4): t = math.radians(45 + 90 * i); screw((.0355 * math.sin(t), -.0155, c + .0355 * math.cos(t)), r=.0032)
        # Clé
        box((.0030, .03, .018), (0, -.042, c), "BrushedMetal", .0006, segs=1)
        box((.0060, .012, .022), (0, -.055, c), "BrushedMetal", .0015, segs=1)
        k = lathe([(.0095, -.003), (.0095, .003), (.0195, .003), (.0205, .002), (.0205, -.002), (.0195, -.003), (.0095, -.003)], (0, -.078, c), "BrushedMetal", axis="X", seg=20)
    trou = incline((y0 + y1) / 2, (z0 + z1) / 2, 25) @ Vector((0, -.078, c))
    porte_cle(trou, "PlaqueCle")
    # Gyrophare / voyant de tête sous arceaux
    ly = .060; cabochon(0, ly, z1 - .001, .035, .062)
    for a_ in (45, 135):
        cs, sn = math.cos(math.radians(a_)), math.sin(math.radians(a_)); R = .0425
        tube([(s * cs * q, ly + s * sn * q, z1 + zz) for s, q, zz in ((-1, R, 0), (-1, R, .045), (-1, R * .62, .072), (1, 0, .0785), (1, R * .62, .072), (1, R, .045), (1, R, 0))], .0018, "BrushedMetal", seg=4, res=3)
    for s in (-1, 1):                                  # pattes de levage du capot
        box((.030, .040, .004), (s * .135, .06, z1 + .001), "DarkMetal", .001, segs=1); anneau(.006, .0095, .006, (s * .135, .057, z1 + .010), "DarkMetal", seg=12)
        for yy in (.046, .074): screw((s * .135, yy, z1 + .003), "Z", .0035)
    # Dos de la tête : ouïes
    ouies(0, .180, .82, .93, .20, 5, s=-1)
    finish("KeyPost", budget=10000, size=(.4, .4, 1.15))


# ---------- NuclearLock : serrure nucléaire blindée ----------

def nuclear_lock():
    begin()
    # Socle massif à pans coupés
    b = bmesh.new(); w, q = .2, .05
    vs = [b.verts.new((x, y, 0)) for x, y in ((-w, -w + q), (-w + q, -w), (w - q, -w), (w, -w + q), (w, w - q), (w - q, w), (-w + q, w), (-w, w - q))]
    f = b.faces.new(vs); e = bmesh.ops.extrude_face_region(b, geom=[f]); bmesh.ops.translate(b, vec=(0, 0, .038), verts=[v for v in e["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(b, faces=b.faces); n._add(b, "DarkMetal", (0, 0, 0), (0, 0, 0), "Main", .006, 2)
    box((.31, .29, .05), (0, .015, .060), "PaintedMetal", .010)
    for sx in (-1, 1):
        for sy in (-1, 1): boulon((sx * .162, sy * .165, .038), "Z", .0145)
    # Colonne blindée, frettes et nervures boulonnées
    box((.23, .20, .63), (0, .015, .385), "PaintedMetal", .014, segs=3)
    for z in (.135, .655): box((.268, .238, .05), (0, .015, z), "DarkMetal", .006)
    for s in (-1, 1):
        for x in (-.118, .118): box((.022, .024, .49), (x * .82, .015 - s * .109, .395), "PaintedMetal", .004, segs=1)
        for yy in (-.05, .015, .08): box((.026, .020, .49), (s * .122, yy, .395), "PaintedMetal", .004, segs=1)
        for x in (-.108, 0, .108): boulon((x, -.104, .135 if s < 0 else .655), "Y", .0095)
        for yy in (-.06, .09): boulon((s * .134, yy, .135), "X", .0095, s=s); boulon((s * .134, yy, .655), "X", .0095, s=s)
        for x in (-.108, .108): pion(.0095, .008, (x, .134, .135 if s < 0 else .655), "BrushedMetal", "Y", 6, .0015, -1)
    # Blindage frontal
    box((.150, .022, .46), (0, -.092, .395), "DarkMetal", .005)
    box((.116, .014, .40), (0, -.103, .395), "PaintedMetal", .005)
    for sx in (-1, 1):
        for z in (.187, .29, .395, .50, .603): screw((sx * .0665, -.1045, z), r=.0075)
    decal("Trefle", (0, -.1115, .50), width=.092)
    decal("PlaqueSecret", (0, -.1115, .415), width=.098)
    decal("PlaqueSerie", (0, -.1115, .245), width=.074)
    pion(.021, .008, (0, -.109, .33), "BrushedMetal", "Y", 20, .0025); box((.005, .003, .018), (0, -.1165, .33), "DarkMetal", .0005, segs=1)

    # Tête rouge blindée, face à 30°
    y0, z0, L, a = -.141, .732, .280, math.radians(30); y1, z1 = y0 + L * math.sin(a), z0 + L * math.cos(a)
    extrude([(y0 + .03, .68), (y0, .705), (y0, z0), (y1, z1), (.168, z1), (.190, z1 - .022), (.190, .70), (.168, .68)], .37, "RedPaint", bevel=.013, segs=3)
    for s in (-1, 1):                                  # joues : contre-plaques + gros boulons
        extrude([(-.112, .705), (-.127, .732), (-.012, .932), (.152, .932), (.168, .915), (.168, .705)], .010, "RedPaint", x=s * .1865, bevel=.003, segs=1)
        for yy, zz in ((-.098, .735), (.143, .73), (.135, .907), (.006, .907)): pion(.0085, .007, (s * .191, yy, zz), "BrushedMetal", "X", 6, .0015, s)
    M = incline((y0 + y1) / 2, (z0 + z1) / 2, 30)
    with repere(M):
        cadre(.334, .254, .018, .012, "RedPaint", b=.003)
        box((.302, .006, .222), (0, -.001, 0), "DarkMetal", .002)
        for sx in (-1, 1):
            for sz in (-1, 1): pion(.0075, .007, (sx * .138, -.0035, sz * .096), "BrushedMetal", "Y", 6, .0014)
        etiquette("PlaqueNucleaire", 0, -.004, .086, .200, "BrushedMetal")
        c = -.034
        etiquette("EtiqVerrou", 0, -.004, c + .0885, .046, "BrushedMetal"); etiquette("EtiqArme", .116, -.004, c, .048, "BrushedMetal")
        secteur(.070, .077, 0, 84, .0030, (0, -.0035, c), "BrushedMetal", 14); secteur(.068, .0795, 60, 90, .0042, (0, -.0035, c), "RedPaint", 6)
        for t in (0, 30, 60, 86): secteur(.0665, .0805, t - 1.8, t + 1.8, .0052, (0, -.0035, c), "Hazard" if t in (0, 86) else "BrushedMetal", 1)
        # Inverseur d'essai sous arceau rouge, à gauche
        anneau(.007, .0115, .005, (-.112, -.004, c + .014), "BrushedMetal", seg=6); cyl(.0036, .024, (-.112, -.018, c + .010), "BrushedMetal", axis="Y", seg=8, r2=.0052, bevel=.001, segs=1, rot=(-22, 0, 0))
        for s in (-1, 1): box((.0035, .028, .034), (-.112 + s * .017, -.017, c + .014), "RedPaint", .001, segs=1)
        etiquette("EtiqTest", -.112, -.004, c - .020, .048, "BrushedMetal")
        # Bague lumineuse, couronne blindée, barillet rond
        anneau(.0585, .0645, .010, (0, -.003, c), "DarkMetal", seg=36)
        lathe([(.058, 0), (.058, .008), (.054, .012), (.046, .012), (.0425, .008), (.0425, 0)], (0, -.0035, c), "Indicator", axis="Y", seg=36, **IND)
        lathe([(.042, 0), (.042, .012), (.038, .017), (.031, .017), (.0305, .034), (.0275, .038), (.021, .038), (.0195, .033), (0, .033)], (0, -.0035, c), "BrushedMetal", axis="Y", seg=30)
        for i in range(6): t = math.radians(60 * i + 30); pion(.0034, .003, (.0345 * math.sin(t), -.0200, c + .0345 * math.cos(t)), "DarkMetal", "Y", 6)
        pion(.0165, .008, (0, -.034, c), "DarkMetal", "Y", 20, .0015)
        # Clé : tige ronde, double panneton à demi sorti, collerette, anneau épais
        cyl(.0055, .052, (0, -.063, c), "BrushedMetal", axis="Y", seg=14, bevel=0)
        for s in (-1, 1):
            for yy, h in ((-.0445, .0125), (-.0490, .009), (-.0535, .0125)): box((.0034, .0046, h), (0, yy, c + s * (.004 + h / 2)), "BrushedMetal", .0005, segs=1)
        lathe([(.0055, 0), (.010, .001), (.010, .005), (.0055, .006)], (0, -.066, c), "BrushedMetal", axis="Y", seg=16)
        lathe([(.0055, 0), (.008, .001), (.008, .004), (.0055, .005)], (0, -.074, c), "BrushedMetal", axis="Y", seg=12)
        r = lathe([(.0115, -.004), (.0115, .004), (.0215, .004), (.0230, .0025), (.0230, -.0025), (.0215, -.004), (.0115, -.004)], (0, -.103, c), "BrushedMetal", axis="X", seg=20)
        n.taper(r, lambda v: Vector((v.x, v.y, c + (v.z - c) * 1.22)))
    porte_cle(M @ Vector((0, -.103, c - .005)), "PlaqueSecret", l=.070, w=.022, m="RedPaint")

    # Capot de protection relevé derrière la serrure
    hy, hz = .134, z1 + .012
    for x in (-.115, 0, .115):
        cyl(.009, .062, (x, hy, hz), "BrushedMetal", axis="X", seg=10, bevel=0)
        box((.05, .034, .008), (x, hy - .012, z1 + .003), "BrushedMetal", .0015, segs=1)
        for s in (-1, 1): screw((x + s * .016, hy - .021, z1 + .007), "Z", .004)
    cyl(.0045, .315, (0, hy, hz), "DarkMetal", axis="X", seg=8, bevel=0)
    W, H, D = .33, .200, .042
    with repere(incline(hy, hz, 9)):
        box((W, .009, H), (0, .012, H / 2 + .001), "RedPaint", .004)
        for s in (-1, 1): box((.010, D, H - .002), (s * (W / 2 - .005), .012 - D / 2, H / 2 + .001), "RedPaint", .003, segs=1)
        box((W - .016, D, .010), (0, .012 - D / 2, H - .005), "RedPaint", .003, segs=1)
        box((W - .02, D * .45, .010), (0, .012 - D * .225, .012), "RedPaint", .003, segs=1)
        box((W - .034, .004, H - .036), (0, .0065, H / 2 + .001), "DarkMetal", .001, segs=1)       # doublure
        cadre_z = H / 2 + .001
        for s in (-1, 1): box((.006, .006, H - .04), (s * (W / 2 - .020), .004, cadre_z), "Rubber", .001, segs=1)
        decal("Trefle", (0, .0030, .118), width=.112)
        for s in (-1, 1): box((.030, .005, H - .050), (s * .108, .0045, cadre_z), "Hazard", .001, segs=1)
        # Moraillon et poignée en haut du capot
        box((.05, .012, .022), (0, .012 - D - .004, H - .012), "BrushedMetal", .002, segs=1); pion(.006, .005, (0, .012 - D - .009, H - .014), "DarkMetal", "Y", 10)
        for s in (-1, 1): box((.012, .010, H * .8), (s * .10, .020, H / 2), "RedPaint", .002, segs=1)    # raidisseurs dos
        decal("PochoirDanger", (0, .0180, .105), width=.16, rot=(0, 0, 180))
    # Dos de la tête : trappe boulonnée
    box((.27, .010, .19), (0, .191, .825), "RedPaint", .003, segs=1)
    for x in (-.118, 0, .118):
        for z in (.745, .905): pion(.007, .005, (x, .1955, z), "BrushedMetal", "Y", 6, s=-1)
    # Compas de retenue
    for s in (-1, 1):
        x = s * .1735; p = Vector((x, .055, z1 + .002)); q_ = incline(hy, hz, 9) @ Vector((x, -.012, .115)); d = q_ - p
        box((.004, .012, d.length + .012), (p + q_) / 2, "BrushedMetal", .001, segs=1, rot=(-math.degrees(math.atan2(d.y, d.z)), 0, 0))
        for t in (p, q_): cyl(.007, .012, t, "DarkMetal", axis="X", seg=8, bevel=0)
    # Rampe de trois voyants
    box((.200, .060, .012), (0, .046, z1 + .003), "DarkMetal", .003)
    for x in (-.064, 0, .064): cabochon(x, .046, z1 + .008, .0225, .034, seg=16, nb=4)
    # Câble armé vers le sol, flanc droit
    x = .166
    presse_etoupe((x, -.02, .690), .0135, s=-1, h=.045); presse_etoupe((x, .02, .030), .0135, h=.055)
    gaine([(x, -.02, .655), (x, -.02, .60), (x + .012, -.012, .47), (x + .014, .0, .33), (x + .004, .014, .19), (x, .02, .07)], .0145, "BrushedMetal", pas=.021, seg=8)
    for z, xx, yy in ((.30, .179, .002), (.53, .176, -.0155)):       # colliers de fixation
        box((.045, .022, .012), (.150, yy, z), "DarkMetal", .002, segs=1); lathe([(.012, -.008), (.0175, -.008), (.0175, .008), (.012, .008)], (xx, yy, z), "DarkMetal", seg=10)
    finish("NuclearLock", budget=12000, size=(.4, .4, 1.2))


# ---------- FuseBox : armoire électrique ----------

def vumetre(x, y, z, c):
    """Voltmètre carré : boîtier bakélite, cadran, lunette, cache du mécanisme, vis."""
    box((c, .020, c), (x, y - .006, z), "Bakelite", .004)
    decal("CadranVolts", (x, y - .0175, z), width=c - .012)
    with repere(Matrix.Translation((x, y - .015, z))): cadre(c, c, .008, .010, "Bakelite", b=.0025)
    box((c - .012, .006, .010), (x, y - .0195, z - c / 2 + .011), "Bakelite", .002, segs=1)
    screw((x, y - .0225, z - c / 2 + .011), r=.0036)


def fusible(x, y, z):
    """Fusible à cartouche céramique entre ses deux pinces."""
    for s in (-1, 1):
        box((.036, .022, .030), (x, y + .012, z + s * .066), "Paper", 0)
        box((.022, .026, .013), (x, y - .004, z + s * .058), "BrushedMetal", .002, segs=1)
        lathe([(.0125, s * .036), (.0125, s * .054), (.0105, s * .056), (0, s * .056)], (x, y - .012, z), "BrushedMetal", seg=10)
        screw((x, y - .001, z + s * .073), r=.0045)
    lathe([(.0110, -.042), (.0148, -.038), (.0148, -.010), (.0135, -.008), (.0135, .008), (.0148, .010), (.0148, .038), (.0110, .042)], (x, y - .012, z), "Paper", seg=12)


def fuse_box():
    begin()
    F = -.102                                           # plan avant de la carcasse
    # Carcasse : logement de porte puis niche à fusibles
    c = box((.576, .248, 1.50), (0, F + .124, .815), "PaintedMetal", .010)
    P0, P1, PW = .135, 1.525, .53; pz = (P0 + P1) / 2
    cut(c, box((PW, .05, P1 - P0), (0, F, pz), "PaintedMetal", 0))
    nz, nh, nw = 1.125, .215, .40
    cut(c, box((nw + .02, .20, nh + .02), (0, F + .04, nz), "PaintedMetal", 0))
    # Plinthe et toiture débordante
    box((.54, .21, .07), (0, .035, .036), "DarkMetal", .004)
    extrude([(-.134, 1.556), (-.134, 1.565), (-.095, 1.580), (.148, 1.580), (.148, 1.556)], .600, "PaintedMetal", bevel=.003)
    for s in (-1, 1): boulon((s * .22, -.069, .036), "Y", .009)
    # Porte légèrement en retrait
    d = box((PW - .008, .018, P1 - P0 - .008), (0, F + .014, pz), "PaintedMetal", .003)
    cut(d, box((nw, .06, nh), (0, F + .01, nz), "PaintedMetal", 0))
    y = F + .005                                        # surface de la porte
    box((.44, .004, .40), (0, y - .0005, .372), "PaintedMetal", .0018, segs=1)                       # embouti bas
    # Charnière piano à gauche
    k = 15; p = (P1 - P0 - .03) / k
    lathe([(0, 0)] + [(q, p * i + e) for i in range(k) for q, e in ((.0075, .0005), (.0075, p - .003), (.0058, p - .003), (.0058, p + .0005))] + [(0, k * p + .001)], (-PW / 2 + .001, F - .001, P0 + .015), "BrushedMetal", seg=7)
    box((.022, .003, P1 - P0 - .03), (-PW / 2 + .015, y - .0005, pz), "BrushedMetal", .0005, segs=1)
    for i in range(6): screw((-PW / 2 + .018, y - .002, P0 + .06 + i * (P1 - P0 - .12) / 5), r=.0042)
    # Crémones à droite
    for z in (.30, 1.255):
        pion(.019, .007, (.240, y, z), "BrushedMetal", "Y", 16, .002); pion(.011, .018, (.240, y, z), "DarkMetal", "Y", 10, .002)
        box((.012, .010, .052), (.240, y - .018, z - .012), "DarkMetal", .003, segs=1)
    # Bandeau haut : plaque, voyant, voltmètres
    etiquette("PlaqueFusibles", 0, y, 1.492, .235); [screw((s * .110, y - .004, 1.492), r=.0032) for s in (-1, 1)]
    lz = 1.385
    lathe([(.052, 0), (.052, .006), (.048, .011), (.041, .013), (.038, .010), (0, .010)], (0, y + .001, lz), "BrushedMetal", axis="Y", seg=36)
    lathe([(.0365, .008), (.0365, .016)] + [(.0365 * math.cos(t), .016 + .021 * math.sin(t)) for t in (math.pi / 2 * i / 7 for i in range(1, 7))] + [(0, .037)], (0, y + .001, lz), "Indicator", axis="Y", seg=32, **IND)
    for i in range(4): t = math.radians(45 + 90 * i); screw((.0452 * math.sin(t), y - .0125, lz + .0452 * math.cos(t)), r=.003)
    for s in (-1, 1):
        vumetre(s * .148, y, lz + .003, .118); etiquette("EtiqTension", s * .148, y, 1.298, .062)
    # Fenêtre à fusibles : fond isolant, barres, câbles
    b = F + .092
    box((nw + .026, .010, nh + .026), (0, b, nz), "Bakelite", .001, segs=1)
    for i in range(6): fusible(-.168 + i * .051, b - .030, nz)
    box((.31, .005, .012), (-.040, b - .008, nz + .096), "BrushedMetal", .001, segs=1)
    with repere(Matrix.Translation((0, y, nz))):
        cadre(nw + .046, nh + .046, .024, .012, "DarkMetal", b=.003)
        cadre(nw + .004, nh + .004, .006, .006, "Rubber", b=.001)
    for x in (-.205, -.0685, .0685, .205):
        for s in (-1, 1): screw((x, y - .0125, nz + s * (nh / 2 + .012)), r=.0042)
    # Vitre coulissante laissée ouverte (matière opaque en jeu : elle ne couvre que le bord droit)
    for s in (-1, 1): box((nw + .002, .016, .006), (0, y + .012, nz + s * (nh / 2 - .003)), "BrushedMetal", .001, segs=1)
    box((.074, .004, nh - .008), (.165, y + .013, nz), "Glass", .001, segs=1)
    box((.007, .008, nh - .010), (.128, y + .013, nz), "BrushedMetal", .0015, segs=1); box((.010, .010, .045), (.128, y + .007, nz), "Bakelite", .002, segs=1)
    # Départs de câbles sous les fusibles
    for i in range(6): x = -.168 + i * .051; tube([(x + .012, b - .012, nz - .070), (x + .015, b - .022, nz - .088), (x + .012, b - .016, nz - .114)], .0032, "RedPaint" if i % 3 == 0 else "Rubber", seg=4, res=3)
    # Interrupteur général rotatif
    sx, sz = .115, .815
    box((.176, .010, .176), (sx, y - .003, sz), "DarkMetal", .004)
    for a in (-1, 1):
        for q in (-1, 1): screw((sx + a * .077, y - .009, sz + q * .077), r=.0055)
    lathe([(.066, 0), (.066, .008), (.060, .013), (.040, .015), (.036, .026), (.031, .030), (0, .030)], (sx, y - .007, sz), "BrushedMetal", axis="Y", seg=36)
    secteur(.0675, .0755, -50, 50, .002, (sx, y - .0075, sz), "Hazard", 14)
    with repere(Matrix.Translation((sx, y - .037, sz)) @ Matrix.Rotation(math.radians(-38), 4, "Y")):
        box((.030, .022, .120), (0, 0, .012), "RedPaint", .007); box((.005, .003, .030), (0, -.0112, .048), "Paper", .0005, segs=1)
        cyl(.008, .006, (0, -.0115, 0), "BrushedMetal", axis="Y", seg=10, bevel=.0015, segs=1)
    etiquette("PlaqueMarcheArret", sx, y, sz + .104, .150)
    # Avertissement
    decal("TriangleElectrique", (-.110, y - .0015, .835), width=.170)
    decal("PochoirDanger", (-.110, y - .0015, .728), width=.150)
    # Ouïes de ventilation et plaque constructeur
    for s in (-1, 1): ouies(s * .098, y - .0025, .255, .545, .165, 11)
    decal("PlaqueSerie", (0, y - .0042, .212), width=.105)
    # Flancs : tôles rapportées vissées, embouties ; dos : traverses murales
    for s in (-1, 1):
        box((.006, .19, 1.20), (s * .2885, .025, .82), "PaintedMetal", .0025, segs=1)
        for zz in (.27, .82, 1.37):
            for yy in (-.055, .105): screw((s * .2915, yy, zz), "X", .005, s=s)
        for zz in (.40, .60, 1.04, 1.24): box((.006, .11, .012), (s * .2915, .025, zz), "PaintedMetal", .0025, segs=1)
    for z in (.30, 1.30): box((.54, .012, .05), (0, .143, z), "DarkMetal", .002, segs=1)
    # Presse-étoupes et conduits jusqu'au plafond (étirés par le jeu)
    G = dict(group="Conduit"); cy = .062
    for x, r in ((-.17, .021), (0, .021), (.16, .030)):
        pion(r * 1.75, .012, (x, cy, 1.578), "BrushedMetal", "Z", 6, .002); pion(r * 1.4, .026, (x, cy, 1.579), "BrushedMetal", "Z", 16, .002)
        cyl(r, 1.40, (x, cy, 2.30), "Pipe", seg=16, bevel=0, **G)
        cyl(r * 1.22, .05, (x, cy, 1.632), "BrushedMetal", seg=16, bevel=.003, segs=1, **G); cyl(r * 1.22, .06, (x, cy, 2.36), "Pipe", seg=16, bevel=.003, segs=1, **G)
        for z in (1.98, 2.70):
            cyl(r * 1.12, .026, (x, cy, z), "BrushedMetal", seg=16, bevel=.002, segs=1, **G)
            for s in (-1, 1): box((.022, .012, .026), (x + s * (r * 1.12 + .009), cy + .012, z), "BrushedMetal", 0, **G); screw((x + s * (r * 1.12 + .011), cy + .005, z), r=.005, **G)
    for z in (1.98, 2.70):
        box((.46, .022, .040), (0, cy + .029, z), "DarkMetal", .003, segs=1, **G)
        for s in (-1, 1): box((.036, .055, .036), (s * .205, .1225, z), "DarkMetal", .003, segs=1, **G)
    finish("FuseBox", pivots={"Conduit": (0, 0, 1.6)}, budget=14000)


for nom, f in (("KeyPost", key_post), ("NuclearLock", nuclear_lock), ("FuseBox", fuse_box)):
    if n.ONLY in (None, nom): f()
