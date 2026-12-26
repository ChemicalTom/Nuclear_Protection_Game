"""Pupitres principaux : RadarConsole (veille radar, écran rond) et FireConsole (pupitre de tir, écran rectangulaire)."""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Matrix, Vector
import np_lib as N
from np_lib import begin, box, cyl, extrude, lathe, sphere, tube, decal, screen, cut, taper, finish

# Cotes communes (m)
XE = .765                       # face extérieure des joues
Y0, Z0 = -.07, .845             # pied de la façade
YD, ZD = -.385, .752            # bord avant du pupitre
SEG = 12


# ---------- Repère local posé sur une face ----------

class Plan:
    """Repère collé à une face : u = droite, v = haut, d = distance devant la face. o = origine, n = normale sortante."""

    def __init__(self, o, n):
        self.o = Vector(o); n = Vector(n).normalized(); z = Vector((0, 1, 0)) if abs(n.z) > .999 else Vector((0, 0, 1)); up = (z - n * n.dot(z)).normalized(); r = up.cross(n)
        self.m = Matrix((r, -n, up)).transposed()

    def p(self, u, v, d=0.): return self.o + self.m @ Vector((u, -d, v))

    def local(self, w):
        q = self.m.transposed() @ (Vector(w) - self.o); return q.x, q.z, -q.y

    def e(self, roll=0, pitch=0):
        """Angles d'Euler : roll = rotation dans la face, pitch = bascule vers le haut ou le bas."""
        m = self.m @ Matrix.Rotation(math.radians(roll), 3, "Y") @ Matrix.Rotation(math.radians(pitch), 3, "X")
        return [math.degrees(a) for a in m.to_euler()]

    def box(self, w, h, ep, u, v, d, mat, bevel=.002, roll=0, segs=1):
        """Plaque de base d (enfoncée de 1 mm) et d'épaisseur ep."""
        return box((w, ep + .001, h), self.p(u, v, d + ep / 2 - .0005), mat, bevel=bevel, rot=self.e(roll), segs=segs)

    def cyl(self, r, h, u, v, d, mat, seg=SEG, bevel=0, r2=None, roll=0, segs=1):
        if not bevel: return self.lathe([(r, -.001), (r if r2 is None else r2, h), (0, h)], u, v, d, mat, seg)      # sans fond caché
        return cyl(r, h + .001, self.p(u, v, d + h / 2 - .0005), mat, axis="Y", seg=seg, bevel=bevel, r2=r2, rot=self.e(roll), segs=segs)

    def lathe(self, prof, u, v, d, mat, seg=SEG): return lathe(prof, self.p(u, v, d), mat, axis="Y", seg=seg, rot=self.e())

    def decal(self, name, u, v, d, width): return decal(name, self.p(u, v, d), width=width, rot=self.e())

    def tube(self, pts, r, mat, seg=8, res=3): return tube([self.p(*q) for q in pts], r, mat, seg=seg, res=res)

    def profil(self, prof_dv, w, u, v, mat, d=0, bevel=0):
        """Profil (d, v) extrudé sur la largeur w."""
        return extrude([(-a, b) for a, b in prof_dv], w, mat, bevel=bevel, segs=1, loc=self.p(u, v, d), rot=self.e())


# ---------- Petites pièces ----------

def vis(P, u, v, d=0, r=.005, mat="BrushedMetal"): P.cyl(r, r * .6, u, v, d, mat, seg=6 if r < .0055 else 8, r2=r * .65)


def vis4(P, u, v, w, h, d=0, r=.005, mat="BrushedMetal"):
    for a in (-1, 1):
        for b in (-1, 1): vis(P, u + a * w / 2, v + b * h / 2, d, r, mat)


def boulon(P, u, v, d=0, r=.009, mat="BrushedMetal"):
    P.cyl(r * 1.35, .002, u, v, d, mat, seg=10); P.cyl(r, r * .8, u, v, d + .002, mat, seg=6, r2=r * .88)


def platine(P, u, v, w, h, ep=.006, mat="DarkMetal", r=.005, marge=.012, bevel=.003):
    """Tôle rapportée, vissée aux quatre coins."""
    P.box(w, h, ep, u, v, 0, mat, bevel=bevel); vis4(P, u, v, w - 2 * marge, h - 2 * marge, ep, r); return ep


def voyant(P, u, v, d, coul, r=.009):
    P.lathe([(r * 1.65, -.001), (r * 1.55, .004), (r * 1.0, .006)], u, v, d, "BrushedMetal", 10)
    P.lathe([(r * 1.05, .003), (r * .80, .003 + r * .80), (0, .003 + r * 1.25)], u, v, d, coul, 10)


def rangee_voyants(P, u, v, d, couls, pas=.045, r=.009):
    for i, c in enumerate(couls): voyant(P, u + (i - (len(couls) - 1) / 2) * pas, v, d, c, r)


def interrupteur(P, u, v, d, haut=True, r=.012, L=.026):
    """Interrupteur à bascule : écrou, collerette, levier chromé."""
    P.cyl(r, .003, u, v, d, "BrushedMetal", seg=6); P.cyl(r * .68, .007, u, v, d, "BrushedMetal", seg=10, r2=r * .5)
    e = P.e(0, 24 if haut else -24)
    a = math.radians(24 if haut else -24); ax = Vector((0, -math.cos(a), -math.sin(a)))
    q = P.p(u, v, d + .004) + P.m @ (ax * L / 2)
    cyl(.0028, L, q, "BrushedMetal", axis="Y", seg=8, bevel=0, r2=.0048, rot=e)
    q = P.p(u, v, d + .004) + P.m @ (ax * L)
    lathe([(.0048, -.001), (.0042, .002), (0, .0035)], q, "BrushedMetal", axis="Y", seg=8, rot=e)


def inter_garde(P, u, v, d, w=.030, h=.052):
    """Interrupteur protégé par un cache rouge basculant (deux flancs, un toit, une charnière)."""
    P.box(w + .006, h + .008, .003, u, v, d, "BrushedMetal", bevel=0)
    P.cyl(.004, .022, u, v - .006, d + .003, "BrushedMetal", seg=8, r2=.0055)
    flanc = [(0, h / 2), (.018, h / 2), (.033, h * .12), (.033, -h * .28), (.022, -h / 2), (0, -h / 2)]
    for s in (-1, 1): P.profil(flanc, .0022, u + s * (w / 2 - .0011), v, "RedPaint", d + .002)
    toit = [(.0, h / 2), (.018, h / 2), (.033, h * .12), (.033, -h * .28), (.030, -h * .28), (.030, h * .10), (.0165, h / 2 - .003), (0, h / 2 - .003)]
    P.profil(toit, w - .0042, u, v, "RedPaint", d + .002)
    a, b = P.p(u - w / 2 - .003, v + h / 2, d + .006), P.p(u + w / 2 + .003, v + h / 2, d + .006)
    cyl(.004, (b - a).length, (a + b) / 2, "BrushedMetal", axis="X", seg=8, bevel=0, rot=P.e())


def bouton_rotatif(P, u, v, d, r=.022, roll=30, crans=7):
    """Bouton bakélite à jupe, index blanc et graduations."""
    P.cyl(r * 1.55, .0025, u, v, d, "BrushedMetal", seg=20)
    for i in range(crans):
        a = math.radians(-130 + 260 * i / (crans - 1))
        P.box(.0018, .006, .0006, u + math.sin(a) * r * 1.33, v + math.cos(a) * r * 1.33, d + .0025, "Bakelite", bevel=0, roll=math.degrees(a))
    P.lathe([(r * 1.08, .002), (r * 1.08, .005), (r * .86, .009), (r * .82, .024), (r * .70, .027), (0, .027)], u, v, d, "Bakelite", seg=16)
    a = math.radians(roll); s, c = math.sin(a), math.cos(a)
    P.box(r * .30, r * 1.62, .007, u, v, d + .025, "Bakelite", bevel=.0015, roll=roll)
    P.box(.0022, r * .72, .0008, u + s * r * .42, v + c * r * .42, d + .032, "Paper", bevel=0, roll=roll)


def cadran(P, u, v, d, nom, w=.125):
    """Vumètre : boîtier bakélite, cadran imprimé, lunette et cache-mécanisme."""
    P.box(w, w, .016, u, v, d, "Bakelite", bevel=.004)
    P.decal(nom, u, v + .004, d + .0175, w * .86)
    t = w * .075
    for s in (-1, 1):
        P.box(t, w * .98, .009, u + s * (w / 2 - t / 2 - .001), v, d + .015, "Bakelite", bevel=.002)
    P.box(w * .9, t, .0085, u, v + w / 2 - t / 2 - .001, d + .015, "Bakelite", bevel=.002)
    P.box(w * .9, t * 1.7, .0085, u, v - w / 2 + t * .85 + .001, d + .015, "Bakelite", bevel=.002)
    vis(P, u, v - w / 2 + t * .85, d + .0235, .005)


def etiquette(P, nom, u, v, d, w=.07): P.decal(nom, u, v, d + .0012, w)


def decal_forme(P, nom, contours, u, v, d, w):
    """Décal découpé à la forme (contours normalisés 0..1) : pas de coin transparent qui fausserait l'occlusion bakée."""
    a, b, c, e = N._decals[nom]["uv"]; h = w / N._decals[nom]["aspect"]; bm = bmesh.new(); uv = bm.loops.layers.uv.new("UV0")
    for pts in contours:
        f = bm.faces.new([bm.verts.new(((x - .5) * w, 0, (y - .5) * h)) for x, y in pts])
        for l, (x, y) in zip(f.loops, pts): l[uv].uv = (a + x * (c - a), b + y * (e - b))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    o = N._add(bm, "Decal", P.p(u, v, d), P.e(), "Main", 0, 1); o["fitted"] = True; return o


TRIANGLE = [[(.0, .015), (1., .015), (1., .06), (.535, .965), (.465, .965), (.0, .06)]]


def secteurs(r0, r1, n=40):
    """Couronne découpée en n quadrilatères, rayons normalisés."""
    f = lambda r, i: (.5 + r * math.cos(2 * math.pi * i / n), .5 + r * math.sin(2 * math.pi * i / n))
    return [[f(r0, i), f(r1, i), f(r1, i + 1), f(r0, i + 1)] for i in range(n)]


def poussoir(P, u, v, d, mat="Paper", w=.022):
    P.box(w + .006, w + .006, .003, u, v, d, "Bakelite", bevel=0); P.box(w, w, .009, u, v, d + .003, mat, bevel=.0025)


def poignee(P, u, v, L=.14, vert=True, r=.006, s=.030, d=0):
    """Poignée étrier sur deux embases."""
    q = [(-L / 2, -.002), (-L / 2, s * .65), (-L / 2 + s * .35, s), (0, s), (L / 2 - s * .35, s), (L / 2, s * .65), (L / 2, -.002)]
    P.tube([(u, v + a, d + b) if vert else (u + a, v, d + b) for a, b in q], r, "BrushedMetal")
    for a in (-L / 2, L / 2): P.cyl(r * 1.9, .004, u + (0 if vert else a), v + (a if vert else 0), d, "BrushedMetal", seg=10, r2=r * 1.4)


def ouies(P, u, v, w, n, pas=.024, d=0, fond=True):
    """Persiennes embouties : lames inclinées sur un fond sombre."""
    H = n * pas
    if fond: P.box(w + .02, H + .02, .002, u, v, d, "DarkMetal", bevel=0)
    for i in range(n):
        z = v - H / 2 + (i + .5) * pas
        P.profil([(-.001, pas * .46), (.004, pas * .42), (.012, -pas * .16), (.0105, -pas * .24), (-.001, pas * .10)], w, u, z, "PaintedMetal", d + .002)


def charniere(P, u, v, L, d=0, n=7, r=.005):
    """Charnière piano verticale : nœuds alternés."""
    for i in range(n):
        h = L / n; a = P.p(u, v - L / 2 + (i + .5) * h, d + r * .5)
        cyl(r, h - .0015, a, "BrushedMetal" if i % 2 else "PaintedMetal", axis="Z", seg=6, bevel=0, rot=P.e())


def anneau(P, u, v, w, h, r, prof, mat, coin=5):
    """Cadre à coins arrondis : prof = [(débord, d), ...] balayé sur un rectangle w x h de rayon r."""
    bm = bmesh.new(); boucles = []
    for off, d in prof:
        b = []
        for k, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for i in range(coin):
                a = math.pi / 2 * (k + i / (coin - 1)); rr = max(.001, r + off)
                b.append(bm.verts.new((sx * (w / 2 - r) + rr * math.cos(a), -d, sz * (h / 2 - r) + rr * math.sin(a))))
        boucles.append(b)
    m = len(boucles[0])
    for p, q in zip(boucles, boucles[1:]):
        for i in range(m): bm.faces.new((p[i], p[(i + 1) % m], q[(i + 1) % m], q[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Orientation : la première bande (flanc extérieur) doit regarder dehors.
    bm.faces.ensure_lookup_table(); bm.normal_update(); f = bm.faces[0]; c = f.calc_center_median()
    if f.normal.x * c.x + f.normal.z * c.z < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return N._add(bm, mat, P.p(u, v, 0), P.e(), "Main", 0, 1)


def connecteur(P, u, v, z_sol, r=.011, dev=0., coul="Rubber"):
    """Prise militaire à l'arrière, câble qui descend dans la goulotte."""
    P.box(.052, .052, .004, u, v, 0, "BrushedMetal", bevel=.0015); vis4(P, u, v, .040, .040, .004, .0032)
    P.lathe([(.021, .003), (.021, .010), (.018, .012), (.018, .016), (.022, .018), (.022, .034), (.017, .038), (r * 1.25, .050), (0, .050)], u, v, .0, "DarkMetal", seg=10)
    P.tube([(u, v, .044), (u + dev * .1, v - .030, .082), (u + dev * .45, v - .13, .080), (u + dev * .85, (v + z_sol) / 2, .070), (u + dev, z_sol + .10, .062), (u + dev, z_sol - .01, .062)], r, coul, seg=8, res=4)
    P2 = Plan(P.p(u + dev, z_sol, .062), (0, 0, 1)); P2.cyl(r * 1.9, .022, 0, 0, -.002, "BrushedMetal", seg=6, bevel=.002); P2.cyl(r * 1.45, .016, 0, 0, .019, "DarkMetal", seg=10, r2=r * 1.1)


# ---------- Châssis commun ----------

def chassis(joue, ferme):
    """Socle, caissons, pupitre incliné, joues, arrière. ferme : tablier plein (tir) ou place pour les genoux (radar).
    Renvoie les repères (pupitre, avant des caissons, dos)."""
    box((1.50, .50, .085), (0, .005, .0425), "DarkMetal", bevel=.004)
    # Pupitre plié d'une pièce, bourrelet de bord et jonc métallique.
    extrude([(-.372, .640), (YD, .655), (YD, .738), (YD + .012, ZD), (Y0, Z0), (.280, Z0), (.280, .640)], 1.488, "PaintedMetal", bevel=.005)
    box((1.486, .030, .034), (0, -.386, .728), "Rubber", bevel=.012, segs=3)
    for x in (-.55, 0, .55): box((.35, .004, .012), (x, YD - .001, .676), "DarkMetal", bevel=0)      # rainures du bandeau
    for s in (-1, 1):
        box((.372, .555, .565), (s * .558, -.0015, .3625), "PaintedMetal", bevel=.006)                 # caissons
        j = extrude(joue, .022, "PaintedMetal", x=s * (XE - .011), bevel=.005, segs=1)
        F = Plan((s * .558, -.279, 0), (0, -1, 0))
        # Porte de caisson : tôle en saillie, charnière piano, serrure quart de tour.
        F.box(.318, .500, .010, 0, .365, 0, "PaintedMetal", bevel=.004)
        F.box(.270, .452, .002, 0, .365, .010, "PaintedMetal", bevel=.001)
        charniere(F, s * .163, .365, .47, .006, 9)
        ouies(F, 0, .235, .20, 6, .024, .0115)
        F.box(.032, .085, .004, -s * .118, .420, .011, "BrushedMetal", bevel=.001); vis4(F, -s * .118, .420, .020, .070, .015, .003)
        F.cyl(.011, .010, -s * .118, .436, .015, "BrushedMetal", seg=12); F.box(.010, .046, .008, -s * .118, .420, .024, "BrushedMetal", bevel=.002)
        for z in (.150, .580): vis(F, -s * .145, z, .010, .005)
        # Flancs : ouïes, poignée de manutention, vis de carrosserie.
        S = Plan((s * XE, 0, 0), (s, 0, 0))
        ouies(S, s * .02, .30, .26, 8, .026)
        poignee(S, s * .09, .99, .16, s=.025)
        for y, z in ((-.27, .06), (-.27, .55), (.24, .06), (.24, .62), (.24, 1.30), (-.34, .70), (.02, .62), (-.13, .06)): vis(S, s * y, z, 0, .006)
    if ferme:
        box((.752, .515, .565), (0, .0145, .3625), "PaintedMetal", bevel=.004); C = Plan((0, -.243, 0), (0, -1, 0))
    else:
        box((.752, .150, .565), (0, .197, .3625), "PaintedMetal", bevel=.004); C = Plan((0, .122, 0), (0, -1, 0))
    # Dos : trappes vissées, ouïes, prises et câbles.
    B = Plan((0, .284, 0), (0, 1, 0))
    for s in (-1, 1):
        B.box(.42, .46, .012, s * .50, .37, -.008, "PaintedMetal", bevel=.003)
        for a in (-.19, 0, .19):
            for z in (.16, .58): vis(B, s * .50 + a, z, .004, .006)
        ouies(B, s * .50, .37, .30, 9, .028, .004)
    B.box(.50, .13, .011, 0, .735, -.005, "DarkMetal", bevel=.002); vis4(B, 0, .735, .476, .106, .006, .005)
    BP = Plan((0, .290, 0), (0, 1, 0))
    for u, r, dv in ((-.18, .012, .035), (-.06, .009, .01), (.06, .012, -.01), (.18, .009, -.035)): connecteur(BP, u, .735, .115, r, dv)
    box((.42, .110, .115), (0, .335, .0575), "DarkMetal", bevel=.004)
    J = Plan((0, .39, 0), (0, 1, 0)); vis4(J, 0, .058, .37, .07, 0, .006)
    B.decal("PlaqueSerie", -.50, .735, -.0025, .15); decal_forme(B, "TriangleElectrique", TRIANGLE, .50, .735, -.0025, .085)
    a = math.atan2(Z0 - ZD, Y0 - YD - .012)
    D = Plan((0, YD + .012, ZD), (0, -math.sin(a), math.cos(a)))
    return D, C, B


# ---------- Modèle 1 : veille radar ----------

def radar():
    begin(); K = .25; T = math.tan(math.radians(10))
    joue = [(-.310, .0), (-.310, .585), (-.398, .645), (-.398, .748), (-.385, .764), (-.183, .828), (-.082, 1.375), (-.055, 1.402), (.225, 1.402), (.290, 1.335), (.290, .0)]
    D, C, B = chassis(joue, False)
    # Tour centrale, coins supérieurs abattus.
    tour = extrude([(Y0 - .045 * T, .80), (Y0 + (1.49 - Z0) * T, 1.49), (.06, 1.50), (.200, 1.50), (.284, 1.41), (.284, .80)], .744, "PaintedMetal", bevel=0)
    for s in (-1, 1): cut(tour, box((.30, .8, .30), (s * .372, .1, 1.50), "PaintedMetal", bevel=0, rot=(0, 45, 0)))
    P = Plan((0, Y0, Z0), (0, -1, T)); vc = (1.17 - Z0) / P.m[2][2]
    # Tube cathodique : bride boulonnée, collier, couronne d'azimut, bague, visière.
    P.lathe([(.338, -.03), (.338, .016), (.332, .022), (.296, .022)], 0, vc, 0, "PaintedMetal", seg=48)
    for i in range(16):
        a = 2 * math.pi * (i + .5) / 16; boulon(P, .3195 * math.cos(a), vc + .3195 * math.sin(a), .022, .0075)
    P.cyl(.300, .010, 0, vc, .0, "DarkMetal", seg=48)
    decal_forme(P, "CouronneAzimut", secteurs(.375, .493), 0, vc, .0115, .600)
    P.lathe([(.303, .02), (.303, .046), (.297, .052), (.291, .046), (.291, .008)], 0, vc, 0, "DarkMetal", seg=48)
    P.lathe([(.238, .009), (.238, .020), (.231, .026), (.222, .019), (.222, .008)], 0, vc, 0, "BrushedMetal", seg=48)
    screen(.46, .46, P.p(0, vc, .0125), "ScreenRadar", rot=P.e(), round_=True, group="Indicator", bulge=.014)
    vis_ = P.lathe([(.311, .021), (.311, .061), (.3065, .064), (.3025, .061), (.3025, .021)], 0, vc, 0, "PaintedMetal", seg=48)
    def capot(w):
        u, v, d = P.local(w)
        if d < .05: return w
        k = max(0., (v - vc) / .3 + .15); k = min(1., k / .8); k = k * k * (3 - 2 * k)
        return P.p(u, v, d + .060 * k)
    taper(vis_, capot)
    for s in (-1, 1):                                   # pattes de la visière et vis de coin
        boulon(P, s * .335, .045, 0, .008); boulon(P, s * .345, .435, 0, .007)
        voyant(P, s * .345, .100, 0, "LampAmber" if s < 0 else "LampGreen", .009)
    # Dessus : grille d'aération et anneaux de levage.
    H = Plan((0, .125, 1.50), (0, 0, 1)); H.box(.30, .11, .006, 0, 0, 0, "PaintedMetal", bevel=.002)
    for i in range(7): H.box(.26, .006, .004, 0, -.042 + i * .014, .006, "DarkMetal", bevel=0)
    # Baies latérales tournées vers l'opérateur.
    for s in (-1, 1):
        b = extrude([(Y0 - .085 * T, .76), (Y0 + (1.365 - Z0) * T, 1.365), (.045, 1.392), (.220, 1.392), (.277, 1.33), (.277, .76)], .371, "PaintedMetal", x=s * .558, bevel=.004, segs=2)
        taper(b, lambda w: Vector((w.x, w.y - (abs(w.x) - .37) * K, w.z)) if w.y < .12 else w)
        W = Plan((s * .558, Y0 - .188 * K, Z0), (-K * s, -1, T))
        ep = platine(W, 0, .272, .350, .455, .005, "DarkMetal")
        if s < 0:
            W.decal("PlaqueRadar", 0, .452, ep + .0012, .315)
            cadran(W, -.083, .345, ep, "CadranSignal", .130); cadran(W, .083, .345, ep, "CadranVolts", .130)
            rangee_voyants(W, 0, .247, ep, ["LampGreen", "LampGreen", "LampAmber", "LampAmber", "LampAmber", "LampRed"], .050)
            for u, n, r in ((-.108, "EtiqPortee", -40), (0, "EtiqAzimut", 15), (.108, "EtiqGain", 60)):
                bouton_rotatif(W, u, .158, ep, .023, r); etiquette(W, n, u, .098, ep, .078)
        else:
            W.decal("PlaqueSerie", -.095, .452, ep + .0012, .125)
            ouies(W, .080, .452, .13, 3, .017, ep - .002, False)
            cadran(W, -.083, .345, ep, "CadranVolts", .130); cadran(W, .083, .345, ep, "CadranSignal", .130)
            for j, v in enumerate((.247, .212)): rangee_voyants(W, 0, v, ep, [["LampAmber", "LampAmber", "LampGreen", "LampGreen", "LampGreen", "LampAmber"], ["LampGreen", "LampAmber", "LampAmber", "LampAmber", "LampRed", "LampRed"]][j], .050, .008)
            for i in range(6): interrupteur(W, -.125 + i * .050, .155, ep, i not in (1, 4))
            etiquette(W, "EtiqTension", -.075, .108, ep, .078); etiquette(W, "EtiqGain", .075, .108, ep, .078)
        G = Plan((s * .558, .13, 1.392), (0, 0, 1)); poignee(G, 0, 0, .16, False, .006, .032)
    # Pupitre : platine centrale (boule roulante, touches, sélecteurs).
    ep = platine(D, 0, .155, .56, .215, .005, "DarkMetal")
    D.lathe([(.062, .0), (.062, .008), (.056, .013), (.046, .013), (.040, .006), (.040, 0)], .195, .160, ep, "BrushedMetal", seg=28)
    sphere(.039, D.p(.195, .160, ep + .006), "Bakelite", seg=20, rings=12)
    for i in range(5):
        for j in range(3): poussoir(D, -.065 + i * .036, .105 + j * .038, ep, "RedPaint" if (i, j) == (4, 0) else "Paper" if j else "Bakelite", .023)
    etiquette(D, "EtiqTest", .007, .232, ep, .078)
    for v, n, r in ((.195, "EtiqPortee", 35), (.095, "EtiqAzimut", -50)):
        bouton_rotatif(D, -.225, v, ep, .021, r); etiquette(D, n, -.148, v, ep, .062)
    # Volant de recherche en azimut.
    ep = platine(D, -.445, .130, .225, .190, .005, "PaintedMetal")
    V = Plan(D.p(-.445, .130, ep), D.m @ Vector((0, -1, 0)))
    V.lathe([(.040, 0), (.040, .008), (.022, .014), (.022, .034), (.030, .038), (.030, .046), (.018, .050), (0, .050)], 0, 0, 0, "DarkMetal", seg=20)
    V.lathe([(.080 + .0085 * math.cos(a), .044 + .0085 * math.sin(a)) for a in (2 * math.pi * i / 6 for i in range(7))], 0, 0, 0, "Bakelite", seg=32)
    for i in range(3):
        a = 90 + 120 * i; c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        V.box(.012, .062, .006, c * .050, s * .050, .040, "BrushedMetal", bevel=.0015, roll=90 - a)
    V.cyl(.006, .018, .056, .057, .046, "BrushedMetal", seg=8); V.lathe([(.008, .060), (.013, .066), (.014, .078), (.010, .088), (0, .090)], .056, .057, 0, "Bakelite", seg=12)
    # Micro à col de cygne.
    D.lathe([(.040, 0), (.040, .010), (.032, .018), (.014, .022), (.011, .038), (0, .038)], -.655, .085, 0, "DarkMetal", seg=20)
    q = [D.p(-.655, .085, .03), Vector((-.665, -.290, .89)), Vector((-.655, -.302, .945)), Vector((-.615, -.322, .980)), Vector((-.575, -.340, .962))]
    tube(q, .0055, "BrushedMetal", seg=8, res=6)
    M = Plan(q[-1], (.62, -.46, -.35)); M.lathe([(0, -.020), (.010, -.018), (.015, -.004), (.0165, .012), (.0165, .030), (.018, .031), (.018, .036), (.0165, .037), (.017, .046), (.012, .056), (0, .060)], 0, 0, 0, "DarkMetal", seg=16)
    M.lathe([(.0185, .0305), (.0185, .0365)], 0, 0, 0, "BrushedMetal", seg=16)
    # Droite : interrupteurs et feuille de quart sous réglette.
    ep = platine(D, .375, .130, .125, .190, .005, "DarkMetal")
    for j in range(3):
        for i in range(2): interrupteur(D, .350 + i * .050, .080 + j * .048, ep, (i + j) % 2 == 0)
    D.box(.215, .195, .005, .585, .110, 0, "DarkMetal", bevel=.002); D.decal("FeuilleOrdre", .585, .100, .0065, .130)
    D.box(.150, .018, .007, .585, .195, .005, "BrushedMetal", bevel=.002); D.box(.050, .014, .012, .585, .199, .010, "BrushedMetal", bevel=.003)
    cyl(.0042, .135, D.p(.680, .100, .0088), "RedPaint", axis="Z", seg=6, bevel=0, rot=D.e(12))
    # Place pour les genoux : tôle de fond ventilée, repose-pieds.
    ouies(C, 0, .42, .27, 9, .026); vis4(C, 0, .36, .32, .46, 0, .006)
    cyl(.016, .76, (0, -.12, .175), "BrushedMetal", axis="X", seg=14, bevel=0)
    for s in (-1, 1): box((.010, .06, .06), (s * .369, -.12, .175), "DarkMetal", bevel=.002)
    for s in (-1, 1):
        B.box(.30, .30, .006, s * .20, 1.10, -.001, "PaintedMetal", bevel=.002); vis4(B, s * .20, 1.10, .27, .27, .005, .006)
        B.box(.22, .30, .012, s * .54, 1.10, -.010, "PaintedMetal", bevel=.002); ouies(B, s * .54, 1.10, .17, 8, .030, .002)
    finish("RadarConsole", budget=22000, size=(1.6, .8, 1.55))


# ---------- Modèle 2 : pupitre de tir ----------

CLES_U, CLES_V = (.058, .358, .661), (.054, .280, .510, .735)      # coin haut-gauche des touches dans le décal Clavier


def clavier(P, u, v, d, w=.165):
    """Touches réelles en relief : chaque dessus reprend sa portion du décal Clavier."""
    u0, v0, u1, v1 = N._decals["Clavier"]["uv"]
    anneau(P, u, v, w, w, .010, [(.016, d - .001), (.016, d + .010), (.013, d + .014), (.003, d + .014), (0, d + .010), (0, d - .001)], "BrushedMetal", 4)
    P.box(w, w, .003, u, v, d, "Bakelite", bevel=0)
    for a in CLES_U:
        for b in CLES_V:
            kw, kh = .276, .205; cu, cv = u + (a + kw / 2 - .5) * w, v + (.5 - b - kh / 2) * w
            P.box(kw * w, kh * w, .013, cu, cv, d + .003, "Bakelite", bevel=.0025)
            m = .012; r = (u0 + (a + m) * (u1 - u0), v1 - (b + kh - m) * (v1 - v0), u0 + (a + kw - m) * (u1 - u0), v1 - (b + m) * (v1 - v0))
            N._quad((kw - 2 * m) * w, (kh - 2 * m) * w, r, P.p(cu, cv, d + .0172), P.e(), "Main", "Decal")


def bouton_tir(P, u, v):
    """Coup-de-poing rouge, cadre zébré, cage de protection articulée."""
    P.box(.280, .250, .006, u, v, 0, "Hazard", bevel=.002); P.box(.200, .180, .010, u, v, 0, "DarkMetal", bevel=.003, segs=2)
    vis4(P, u, v, .258, .228, .006, .006)
    P.lathe([(.062, .008), (.062, .016), (.056, .021), (.036, .021), (.036, .040), (0, .040)], u, v, 0, "BrushedMetal", seg=28)
    P.lathe([(.034, .034), (.050, .038), (.054, .044), (.053, .051), (.044, .059), (.026, .064), (0, .066)], u, v, 0, "RedPaint", seg=32)
    w, h, z0, z1, r = .160, .150, .016, .086, .0032
    def barre(a, b, r=r): P.tube([(u + a[0], v + a[1], a[2]), (u + b[0], v + b[1], b[2])], r, "BrushedMetal", seg=8, res=1)
    X, Y = w / 2, h / 2
    for d in (z0, z1):
        for a, b in (((-X, -Y), (X, -Y)), ((X, -Y), (X, Y)), ((X, Y), (-X, Y)), ((-X, Y), (-X, -Y))): barre((*a, d), (*b, d))
    for a in (-X, X):
        for b in (-Y, Y):
            barre((a, b, z0), (a, b, z1)); sphere(.0042, P.p(u + a, v + b, z1), "BrushedMetal", seg=8, rings=5)
        barre((a, 0, z0), (a, 0, z1), .0024)
    for a in (-X / 3, X / 3): barre((a, -Y, z1), (a, Y, z1), .0024); barre((a, -Y, z0), (a, -Y, z1), .0024)
    barre((-X, 0, z1), (X, 0, z1), .0024)
    for a in (-.050, .050):                               # charnières arrière
        P.box(.034, .016, .012, u + a, v + Y + .001, .008, "DarkMetal", bevel=.002)
        cyl(.0062, .038, P.p(u + a, v + Y, z0 + .001), "BrushedMetal", axis="X", seg=10, bevel=0, rot=P.e())
    P.box(.030, .008, .028, u, v - Y - .002, .009, "BrushedMetal", bevel=.002); P.cyl(.006, .006, u, v - Y - .003, .036, "BrushedMetal", seg=8)


def tir():
    begin(); T = math.tan(math.radians(8))
    joue = [(-.310, .0), (-.310, .585), (-.398, .645), (-.398, .748), (-.385, .764), (-.120, .842), (-.082, .905), (-.030, 1.300), (-.138, 1.455), (-.138, 1.530), (-.123, 1.545), (.225, 1.545), (.290, 1.480), (.290, .0)]
    D, C, B = chassis(joue, True)
    yf = lambda z: Y0 + (z - Z0) * T
    extrude([(yf(.80), .80), (yf(1.475), 1.475), (.045, 1.528), (.215, 1.528), (.284, 1.460), (.284, .80)], 1.487, "PaintedMetal", bevel=.004)
    # Casquette : porte l'enseigne et les rampes de voyants.
    extrude([(.050, 1.440), (-.110, 1.452), (-.130, 1.464), (-.130, 1.525), (-.118, 1.537), (.190, 1.537), (.190, 1.440)], 1.487, "DarkMetal", bevel=.004)
    Q = Plan((0, -.130, 1.4945), (0, -1, 0))
    Q.box(.400, .066, .006, 0, 0, 0, "BrushedMetal", bevel=.002); Q.decal("PlaqueTir", 0, 0, .0075, .360)
    for s in (-1, 1):
        Q.box(.430, .044, .004, s * .470, 0, 0, "PaintedMetal", bevel=.0015)
        rangee_voyants(Q, s * .470, 0, .004, ["LampRed", "LampAmber", "LampAmber", "LampAmber", "LampRed"], .080, .011)
    # Écran rectangulaire dans son cadre à joint caoutchouc.
    P = Plan((0, Y0, Z0), (0, -1, T)); vc = (1.17 - Z0) / P.m[2][2]
    P.box(.756, .600, .005, 0, .322, 0, "DarkMetal", bevel=.002)
    anneau(P, 0, vc, .600, .450, .045, [(.062, .002), (.062, .022), (.056, .030), (.030, .034), (.018, .034), (.014, .028), (.014, .010)], "DarkMetal", 7)
    anneau(P, 0, vc, .600, .450, .045, [(.016, .012), (.016, .034), (.011, .039), (.003, .037), (-.006, .026), (-.012, .012), (-.012, .006)], "Rubber", 7)
    P.box(.63, .48, .006, 0, vc, .004, "DarkMetal", bevel=0)
    screen(.60, .45, P.p(0, vc, .0125), "ScreenFire", rot=P.e(), group="Indicator", bulge=.020)
    for a in (-1, 1):
        for b in (-1, 0, 1): boulon(P, a * .346, vc + b * .19, .028, .007)
        for c in (-1, 0, 1): boulon(P, c * .22, vc + a * .271, .028, .007)
    # Colonnes latérales.
    for s in (-1, 1):
        u = s * .555; ep = platine(P, u, .312, .335, .545, .005, "DarkMetal")
        if s < 0:
            cadran(P, u - .080, .505, ep, "CadranVolts", .128); cadran(P, u + .080, .505, ep, "CadranSignal", .128)
            etiquette(P, "EtiqAlarme", u, .410, ep, .100)
            P.box(.285, .150, .004, u, .315, ep, "PaintedMetal", bevel=.0015)
            for j, l in enumerate((["LampRed"] * 5, ["LampAmber"] * 5, ["LampGreen"] * 5)): rangee_voyants(P, u, .360 - j * .045, ep + .004, l, .048, .010)
            for i, (n, r) in enumerate((("EtiqTension", -30), ("EtiqGain", 45))):
                bouton_rotatif(P, u - .072 + i * .144, .165, ep, .027, r); etiquette(P, n, u - .072 + i * .144, .102, ep, .088)
        else:
            P.decal("PlaqueSerie", u, .545, ep + .0012, .140)
            # Sélecteur principal à manette et rampes d'interrupteurs.
            P.box(.285, .165, .004, u, .415, ep, "PaintedMetal", bevel=.0015); vis4(P, u, .415, .268, .148, ep + .004, .003)
            bouton_rotatif(P, u - .068, .420, ep + .004, .040, -45, 5); bouton_rotatif(P, u + .082, .440, ep + .004, .022, 20); etiquette(P, "EtiqGain", u + .082, .372, ep + .004, .080)
            etiquette(P, "EtiqTest", u, .305, ep, .095)
            for j in range(2):
                for i in range(6): interrupteur(P, u - .120 + i * .048, .250 - j * .060, ep, (i * 3 + j) % 4 != 1)
            rangee_voyants(P, u, .120, ep, ["LampGreen", "LampGreen", "LampAmber", "LampAmber", "LampRed", "LampRed"], .048)
    # Pupitre : clavier, coup-de-poing sous cage, interrupteurs protégés.
    ep = platine(D, -.470, .150, .420, .255, .005, "DarkMetal")
    clavier(D, -.565, .150, ep)
    etiquette(D, "EtiqVerrou", -.355, .238, ep, .095)
    for j in range(3): voyant(D, -.390, .185 - j * .045, ep, ("LampGreen", "LampAmber", "LampRed")[j], .011); poussoir(D, -.325, .185 - j * .045, ep, "Paper", .026)
    bouton_tir(D, 0, .150)
    ep = platine(D, .470, .150, .420, .255, .005, "DarkMetal")
    for j, n in enumerate(("EtiqArme", "EtiqTest")):
        etiquette(D, n, .470, .166 - j * .108, ep, .085)
        for i in range(6): inter_garde(D, .470 - .1575 + i * .063, .217 - j * .108, ep)
    # Tablier plein : trappe centrale et barre d'appui.
    C.box(.330, .500, .010, 0, .365, 0, "PaintedMetal", bevel=.004, segs=2); vis4(C, 0, .365, .295, .465, .010, .006)
    ouies(C, 0, .235, .22, 6, .024, .010); decal_forme(C, "TriangleElectrique", TRIANGLE, 0, .47, .0115, .13)
    # Main courante sous le bord du pupitre.
    for s in (-1, 1): box((.014, .050, .030), (s * .345, -.285, .628), "DarkMetal", bevel=.003)
    cyl(.012, .72, (0, -.292, .620), "BrushedMetal", axis="X", seg=12, bevel=0)
    # Dos : deux grandes trappes et une cheminée d'aération.
    for s in (-1, 1):
        B.box(.64, .52, .006, s * .355, 1.13, -.001, "PaintedMetal", bevel=.002)
        for a in (-.29, 0, .29):
            for z in (.90, 1.36): vis(B, s * .355 + a, z, .005, .006)
        ouies(B, s * .355, 1.20, .48, 8, .028, .005); poignee(B, s * .355, 1.00, .14, False, .006, .03, .005)
    finish("FireConsole", budget=22000, size=(1.6, .8, 1.55))


radar()
tir()
