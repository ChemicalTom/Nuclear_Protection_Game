"""Postes « bureau » : classeur au registre, téléphone de ligne directe, table et mallette de courrier."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import np_lib as L
from np_lib import *


# ---------- Aides communes ----------

def mark():
    """Repère : les pièces créées ensuite pourront être déplacées ensemble."""
    return len(L._parts)


def move(n0, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Déplace toutes les pièces créées depuis le repère n0 (construction en repère local)."""
    m = Matrix.LocRotScale(Vector(loc), Euler([math.radians(a) for a in rot]), None)
    bpy.context.view_layer.update()
    for o in L._parts[n0:]: o.matrix_world = m @ o.matrix_world
    bpy.context.view_layer.update()


def raw(bm, material, group="Main", bevel=0, segs=1, fitted=False):
    o = L._add(bm, material, (0, 0, 0), (0, 0, 0), group, bevel, segs); o["fitted"] = fitted; return o


def loft(rings, material, group="Main", closed=False, strip=False):
    """Peau tendue entre des contours de même nombre de points, extrémités bouchées (ou boucle si closed).
    strip : contour en ruban (aller puis retour), bouché en bandes pour éviter les triangles nuls."""
    bm = bmesh.new(); vs = [[bm.verts.new(p) for p in r] for r in rings]; n = len(rings[0])
    pairs = list(zip(vs, vs[1:])) + ([(vs[-1], vs[0])] if closed else [])
    for a, b in pairs:
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    if strip:
        for r in (vs[0], vs[-1]):
            for i in range(n // 2 - 1): bm.faces.new((r[i], r[i + 1], r[n - 2 - i], r[n - 1 - i]))
    elif not closed: bm.faces.new(vs[0][::-1]); bm.faces.new(vs[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return raw(bm, material, group)


def rrect(hw, hd, r, z, yc=0, n=4):
    """Contour rectangulaire arrondi, horizontal, à la hauteur z."""
    out = []
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for i in range(n + 1):
            t = math.pi / 2 * (k + i / n); out.append((sx * (hw - r) + r * math.cos(t), yc + sy * (hd - r) + r * math.sin(t), z))
    return out


def sweep(path, section, material, side=(1, 0, 0), scale=None, group="Main"):
    """Balaie une section [(u,v)] le long d'un chemin ; u suit 'side', v est perpendiculaire."""
    P = [Vector(p) for p in path]; s = Vector(side).normalized(); rings = []
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); n = t.cross(s).normalized(); k = scale(i / (len(P) - 1)) if scale else 1
        rings.append([p + s * u * k + n * v * k for u, v in section])
    return loft(rings, material, group)


def oval(a, b, n=10): return [(a * math.cos(2 * math.pi * i / n), b * math.sin(2 * math.pi * i / n)) for i in range(n)]


def prism(pts, vec, material, bevel=0, group="Main"):
    """Polygone 3D épaissi selon le vecteur vec (goussets, équerres, ailettes)."""
    bm = bmesh.new(); a = [bm.verts.new(p) for p in pts]; b = [bm.verts.new(Vector(p) + Vector(vec)) for p in pts]; n = len(a)
    bm.faces.new(a); bm.faces.new(b[::-1])
    for i in range(n): bm.faces.new((a[i], b[i], b[(i + 1) % n], a[(i + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return raw(bm, material, group, bevel)


def screw(loc, axis="Y", r=.006, material="BrushedMetal", group="Main", back=False):
    """Tête de vis bombée à 24 triangles (celle de np_lib en compte 92 : ses arêtes verticales sont aussi chanfreinées).
    La tête regarde -Y, +Z, ou le côté X où elle se trouve ; back=True : vers +Y."""
    d = -1 if back or (axis == "X" and loc[0] < 0) else 1
    return lathe([(r, -r * .6 * d), (r * .74, r * .32 * d), (0, r * .42 * d)], loc, material, axis=axis, seg=8, group=group)


def rod(p1, p2, r, material, seg=12, bevel=.0, group="Main"):
    """Tube droit entre deux points."""
    a, b = Vector(p1), Vector(p2); e = (b - a).to_track_quat("Z", "Y").to_euler()
    return cyl(r, (b - a).length, (a + b) / 2, material, seg=seg, bevel=bevel, rot=[math.degrees(x) for x in e], group=group, segs=1)


def loop(centre, a, b, r, material, normal="Z", n=10, m=5, yaw=0, flat=1.0):
    """Maillon ou boucle ovale : demi-axes a (selon X) et b, fil de rayon r."""
    rings = []
    for i in range(n):
        t = 2 * math.pi * i / n; d = Vector((math.cos(t), math.sin(t), 0)); c = Vector((a * d.x, b * d.y, 0))
        rings.append([c + d * r * math.cos(u) + Vector((0, 0, r * flat * math.sin(u))) for u in (2 * math.pi * (j + .5) / m for j in range(m))])
    o = loft(rings, material, closed=True)
    rot = {"Z": (0, 0, yaw), "Y": (90, 0, yaw), "X": (90, 0, 90 + yaw)}[normal]
    o.matrix_world = Matrix.LocRotScale(Vector(centre), Euler([math.radians(x) for x in rot]), None); return o


def stitches(items, material="Paper", l=.0062, w=.0015, h=.0009):
    """Points de couture : items = [(position, direction, normale)] ; un seul objet, 10 triangles par point."""
    bm = bmesh.new()
    for p, d, n in items:
        p, d, n = Vector(p), Vector(d).normalized(), Vector(n).normalized(); s = n.cross(d)
        lo = [bm.verts.new(p + d * a * l / 2 + s * b * w / 2 - n * .0004) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        hi = [bm.verts.new(p + d * a * l * .36 + s * b * w * .3 + n * h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        bm.faces.new(hi)
        for i in range(4): bm.faces.new((lo[i], lo[(i + 1) % 4], hi[(i + 1) % 4], hi[i]))
    return raw(bm, material)


def louvre(loc, w, rotz=0, h=.013, d=.008):
    """Ouïe emboutie, bouche vers le bas."""
    return extrude([(.002, 0), (-d, 0), (-d * .75, h * .45), (.002, h)], w, "PaintedMetal", bevel=0, loc=loc, rot=(0, 0, rotz))


def fillet(points, r, n=3, cyclic=False):
    """Ligne brisée aux angles arrondis (à passer à tube avec res=1) : cintrage net, sans ondulation."""
    P = [Vector(p) for p in points]; N = len(P); out = []
    for i, p in enumerate(P):
        if not cyclic and i in (0, N - 1): out.append(p); continue
        a, b = P[i - 1] - p, P[(i + 1) % N] - p; q = min(r, a.length * .49, b.length * .49); a, b = p + a.normalized() * q, p + b.normalized() * q
        out += [a * (1 - t) ** 2 + p * 2 * t * (1 - t) + b * t ** 2 for t in (k / n for k in range(n + 1))]
    return out


def propre():
    """Supprime les facettes nulles laissées par les booléens et les petits chanfreins."""
    for o in L._parts:
        L._apply(o); me = o.data
        if not any(p.area < 2e-10 for p in me.polygons): continue
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=3e-5); bmesh.ops.dissolve_degenerate(bm, dist=6e-5, edges=bm.edges)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1.2e-10], context="FACES_ONLY"); bm.to_mesh(me); bm.free()


def tray(w, d, h, top, material="PaintedMetal", bevel=.008, skin=.006):
    """Plateau en tôle à bords pliés (creux dessous), dessus à z=top."""
    o = box((w, d, h), (0, 0, top - h / 2), material, bevel)
    return cut(o, box((w - .012, d - .012, h), (0, 0, top - skin - h / 2), material, 0))


def pencil(loc, yaw, material="RedPaint", length=.15):
    n0 = mark()
    cyl(.0036, length, (0, 0, 0), material, axis="X", seg=6, bevel=0)
    cyl(.0036, .016, (length / 2 + .008, 0, 0), "Paper", axis="X", seg=6, bevel=0, r2=.0012)
    cyl(.0012, .005, (length / 2 + .0180, 0, 0), "DarkMetal", axis="X", seg=6, bevel=0, r2=.0003)
    cyl(.0039, .012, (-length / 2 - .004, 0, 0), "BrushedMetal", axis="X", seg=8, bevel=0)
    move(n0, loc, (0, 0, yaw))


# ---------- Classeur et registre ----------

def cup_handle(loc, a=.055, d=.030, h=.034, t=.0028):
    """Poignée coquille : quart d'ellipsoïde creux, ouvert vers le bas, sur platine vissée."""
    x, y, z = loc; NU, NV = 12, 5; bm = bmesh.new()
    def grid(k):
        A, D, H = a - k, d - k, h - k
        return [[bm.verts.new((x + A * math.cos(math.pi * i / NU), y - D * math.sin(math.pi * i / NU) * math.cos(math.pi / 2 * j / NV),
                               z + H * math.sin(math.pi * i / NU) * math.sin(math.pi / 2 * j / NV))) for i in range(NU + 1)] for j in range(NV + 1)]
    o, n = grid(0), grid(t)
    for g in (o, n):
        for j in range(NV):
            for i in range(NU): bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
    for j in (0, NV):
        for i in range(NU): bm.faces.new((o[j][i], n[j][i], n[j][i + 1], o[j][i + 1]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); raw(bm, "BrushedMetal")
    box((.134, .004, .012), (x, y - .001, z + .004), "BrushedMetal", .0015, segs=1)
    for s in (-1, 1): screw((x + s * .061, y - .004, z + .004), r=.0038)


def label_holder(loc, w=.10, h=.042):
    """Porte-étiquette embouti avec carton vierge glissé."""
    x, y, z = loc
    box((w - .006, .002, h - .006), (x, y - .0012, z), "Paper", 0)
    for s in (-1, 1): box((.006, .005, h), (x + s * (w / 2 - .003), y - .0015, z), "BrushedMetal", .001, segs=1)
    box((w - .010, .005, .006), (x, y - .0015, z - h / 2 + .003), "BrushedMetal", .001, segs=1)
    for s in (-1, 1): box((.012, .004, h * .5), (x + s * (w / 2 + .004), y - .001, z), "BrushedMetal", .001, segs=1); screw((x + s * (w / 2 + .005), y - .0035, z), r=.003)


PW, PD = .232, .309      # une page (rapport 0.75)


def page_h(s):
    """Hauteur du papier : creux à la reliure, bombé, puis redescend vers la tranche."""
    f = lambda t: (lambda c: c * c * (3 - 2 * c))(max(0, min(1, t)))
    return .010 + .020 * f(s / .30 + .08) - .010 * f((s - .28) / .72)


def ledger():
    """Registre ouvert, repère local : reliure en x=0, posé sur z=0."""
    for s in (-1, 1):
        box((.250, .334, .006), (s * .129, 0, .003), "Leather", .0025)
        for t in (-1, 1): prism([(s * .2555, t * .1685, -.0008), (s * .207, t * .1685, -.0008), (s * .2555, t * .120, -.0008)], (0, 0, .0080), "BrushedMetal", .0008)
    extrude([(-.018, .0), (.018, .0), (.014, .007), (-.014, .007)], .334, "Leather", bevel=.002, rot=(0, 0, 90))
    N = 14
    for s, name in ((-1, "PageGauche"), (1, "PageDroite")):
        # Cahiers empilés légèrement décalés : la tranche montre des feuillets.
        for k, (f0, f1, dx, dy) in enumerate(((0, .36, .004, .003), (.36, .70, .0, .0), (.70, 1, .003, .002))):
            w = PW - .001 + dx * .6; d = PD / 2 + .001 + dy * .6; up, dn = [], []
            for i in range(N + 1):
                q = i / N; z = page_h(q) - .006
                up.append((s * (.002 + q * w), .006 + z * f1)); dn.append((s * (.002 + q * w), .006 + z * f0 - .0002))
            c = up + dn[::-1]; loft([[(x, y, z) for x, z in c] for y in (-d, d)], "Paper", strip=True)
        u0, v0, u1, v1 = L._decals[name]["uv"]; bm = bmesh.new(); uv = bm.loops.layers.uv.new("UV0"); col = []
        for i in range(N + 1):
            q = i / N; X = q if s > 0 else 1 - q
            col.append((bm.verts.new((s * (.002 + q * PW), -PD / 2, page_h(q) + .0012)), bm.verts.new((s * (.002 + q * PW), PD / 2, page_h(q) + .0012)), u0 + (u1 - u0) * X))
        for (a, b, ua), (c, e, uc) in zip(col, col[1:]):
            fv, ts = [a, c, e, b], [(ua, v0), (uc, v0), (uc, v1), (ua, v1)]
            if s < 0: fv, ts = fv[::-1], ts[::-1]
            f = bm.faces.new(fv)
            for l, t in zip(f.loops, ts): l[uv].uv = t
        raw(bm, "Decal", fitted=True)
    z0 = page_h(0) + .0035
    path = [(.001, .166, z0 - .004), (.001, .150, z0), (.002, .05, z0), (.003, -.06, z0), (.004, -.150, z0), (.005, -.162, .0155), (.006, -.1695, .0166), (.007, -.1738, .0135), (.009, -.1746, .003),
            (.011, -.1775, -.0022), (.013, -.1840, -.0040), (.015, -.1880, -.0090), (.0165, -.1890, -.017), (.018, -.1900, -.026)]
    sweep(path, [(-.004, -.0006), (.004, -.0006), (.004, .0006), (-.004, .0006)], "RedPaint")


def desk_lamp(x, y, z):
    """Lampe de bureau à abat-jour tôle vert ; le tube est le témoin d'état."""
    lathe([(0, 0), (.066, 0), (.068, .004), (.066, .012), (.052, .018), (.030, .021), (.018, .030), (.012, .044), (0, .044)], (x, y, z), "DarkMetal", seg=32)
    lathe([(.0525, .0175), (.055, .0195), (.0525, .0205), (.050, .0195), (.0525, .0175)], (x, y, z), "BrushedMetal", seg=32)
    cyl(.006, .010, (x + .036, y - .030, z + .021), "RedPaint", seg=12, segs=1)                       # poussoir
    ya, za = y - .020, z + .345                                                                        # axe de l'abat-jour
    tube([(x, y, z + .035), (x, y + .018, z + .10), (x, y + .048, z + .20), (x, y + .055, z + .30), (x, y + .054, za + .004)], .0080, "BrushedMetal", seg=12, res=4)
    cyl(.012, .034, (x, y + .053, za + .004), "BrushedMetal", axis="X", seg=16)
    for s in (-1, 1): cyl(.009, .009, (x + s * .020, y + .053, za + .004), "Bakelite", axis="X", seg=12, segs=1)
    W, R = .27, .064
    arc = lambda r, a0, a1, n: [(ya - r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), za + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    def shell(ro, ri, w, m, a0=66, a1=222):
        o, i = arc(ro, a0, a1, 16), arc(ri, a0, a1, 16); loft([[(X, p[0], p[1]) for p in o + i[::-1]] for X in (x - w / 2, x + w / 2)], m)
    shell(R, R - .003, W, "Wainscot"); shell(R - .0025, R - .0045, W - .006, "BrushedMetal")
    for s in (-1, 1):
        o = arc(R + .0015, 66, 222, 16) + [(ya + .010, za - .030), (ya - .022, za - .016), (ya - .026, za + .012)]
        prism([(x + s * (W / 2 - .003), *p) for p in o], (s * .003, 0, 0), "Wainscot")
        cyl(.0145, .022, (x + s * (W / 2 - .012), ya, za), "Bakelite", axis="X", seg=16, segs=1)
        cyl(.009, .008, (x + s * (W / 2 + .003), ya, za), "BrushedMetal", axis="X", seg=12, segs=1)
    # Ourlets de la tôle.
    for a in (66, 222):
        q = arc(R - .0015, a, a, 1)[0]; cyl(.0032, W, (x, *q), "BrushedMetal", axis="X", seg=8, bevel=0)
    lathe([(0, -.116), (.010, -.1155), (.0125, -.110), (.018, -.100), (.018, .100), (.0125, .110), (.010, .1155), (0, .116)], (x, ya, za), "Indicator", axis="X", seg=20, group="Indicator")


def RegistryCabinet():
    begin()
    YF = -.212                                                  # face avant du caisson
    body = box((.77, .447, .797), (0, YF + .2235, .4715), "PaintedMetal", .006)
    zs = [.198, .431, .664]; DH = .222
    for z in zs: cut(body, box((.690, .10, DH), (-.012, YF, z), "PaintedMetal", 0))
    for s in (-1, 1): cut(body, box((.012, .36, .60), (s * .385, .015, .44), "PaintedMetal", 0))
    cut(body, box((.66, .012, .66), (0, .235, .47), "PaintedMetal", 0))
    box((.72, .40, .03), (0, .012, .070), "DarkMetal", .003, segs=1)                                  # socle
    for sx in (-1, 1):
        for sy in (-1, 1):
            X, Y = sx * .335, .012 + sy * .175
            lathe([(0, 0), (.024, 0), (.026, .004), (.026, .010), (.014, .018), (.009, .020), (.009, .062), (0, .062)], (X, Y, 0), "Rubber", seg=16)
            cyl(.017, .010, (X, Y, .034), "BrushedMetal", seg=6, bevel=.001, segs=1)
    # Dessus plié et sous-main en linoléum.
    box((.80, .50, .032), (0, 0, .884), "PaintedMetal", .007, segs=3); box((.752, .452, .003), (0, 0, .8995), "Wainscot", .0012, segs=1)
    box((.755, .43, .010), (0, .012, .866), "DarkMetal", .002, segs=1)
    for z in zs:
        f = box((.682, .020, DH - .008), (-.012, YF + .015, z), "PaintedMetal", .004)
        cut(f, box((.626, .012, DH - .062), (-.012, YF + .005, z), "PaintedMetal", 0))
        cup_handle((-.012, YF + .011, z - .040)); label_holder((-.012, YF + .011, z + .042))
        for s in (-1, 1): box((.010, .012, .030), (-.012 + s * .294, YF + .008, z - .03), "Rubber", .003, segs=1)   # butées
        for sx in (-1, 1):
            for sz in (-1, 1): screw((-.012 + sx * .327, YF + .0035, z + sz * .094), r=.0045)
    # Barre de condamnation avec pattes, charnière basse et cadenas.
    xb = .360
    box((.026, .007, .735), (xb, YF - .0025, .452), "DarkMetal", .002, segs=1)
    for z in zs: box((.050, .006, .040), (xb - .030, YF - .0035, z + .03), "DarkMetal", .002, segs=1); screw((xb, YF - .008, z + .03), r=.006)
    cyl(.007, .034, (xb, YF - .007, .082), "BrushedMetal", axis="X", seg=10, segs=1)
    box((.036, .006, .030), (xb, YF - .002, .836), "BrushedMetal", .0015, segs=1)
    for s in (-1, 1): screw((xb + s * .012, YF - .006, .845), r=.003)
    loop((xb, YF - .013, .826), .010, .011, .0028, "BrushedMetal", normal="X", n=10)
    tube([(xb - .011, YF - .017, .795), (xb - .011, YF - .017, .818), (xb, YF - .017, .829), (xb + .011, YF - .017, .818), (xb + .011, YF - .017, .795)], .0032, "BrushedMetal", seg=8, res=3)
    box((.036, .017, .034), (xb, YF - .017, .783), "BrushedMetal", .004); cyl(.0055, .002, (xb, YF - .026, .779), "DarkMetal", axis="Y", seg=12, bevel=0); box((.0018, .002, .008), (xb, YF - .0268, .777), "Bakelite", 0)
    # Bandeau : plaque, serrure à barillet.
    box((.312, .003, .052), (0, YF - .001, .822), "DarkMetal", .0012, segs=1); decal("PlaqueRegistre", (0, YF - .0040, .822), width=.302)
    lathe([(0, .008), (.008, .008), (.0095, .006), (.0095, .004), (.015, .0035), (.016, 0), (0, 0)], (-.330, YF, .822), "BrushedMetal", axis="Y", seg=20)
    box((.0022, .002, .009), (-.330, YF - .0085, .822), "Bakelite", 0)
    # Flancs : ouïes, poignées de manutention, rivets.
    for s in (-1, 1):
        for i in range(6): louvre((s * .379, .015, .20 + i * .026), .20, 90 * s)
        n0 = mark()
        for t in (-1, 1): box((.012, .030, .036), (s * .383, .015 + t * .065, .65), "DarkMetal", .003, segs=1); screw((s * .390, .015 + t * .065, .662), axis="X", r=.004); 
        tube(fillet([(s * .386, -.050, .642), (s * .398, -.050, .632), (s * .398, -.050, .598), (s * .398, .080, .598), (s * .398, .080, .632), (s * .386, .080, .642)], .022), .0055, "BrushedMetal", seg=12, res=1)
        for z in (.11, .80):
            for y in (-.17, -.06, .09, .20): screw((s * .3855, y, z), axis="X", r=.005, material="PaintedMetal")
    # Dos : tôle vissée, plaque constructeur, presse-étoupe du cordon.
    for sx in (-1, 0, 1):
        for z in (.12, .82): screw((sx * .345, .2355, z), r=.005, back=True)
    for i in range(5): louvre((.185, .228, .56 + i * .028), .26, 180)
    decal("PlaqueSerie", (-.2, .2310, .36), width=.11, rot=(0, 0, 180))
    # Registre sur son plan incliné.
    xr = -.075; box((.50, .33, .003), (xr, -.075, .9015), "DarkMetal", .001, segs=1)
    for s in (-1, 1): prism([(xr + s * .235, -.228, .901), (xr + s * .235, .080, .901), (xr + s * .235, .080, .944), (xr + s * .235, -.228, .905)], (s * .005, 0, 0), "PaintedMetal", .001)
    n0 = mark(); box((.53, .335, .005), (0, 0, -.0025), "PaintedMetal", .002, segs=1)
    box((.53, .005, .020), (0, -.1695, .005), "PaintedMetal", .002, segs=1); ledger()
    move(n0, (xr, -.0715, .9290), (8, 0, 0))
    desk_lamp(-.02, .175, .9005)
    tube([(-.02, .236, .908), (-.02, .247, .904), (-.02, .2545, .888), (-.02, .2525, .84), (-.02, .245, .60), (-.02, .240, .50)], .0035, "Rubber", seg=8, res=3)
    cyl(.010, .02, (-.02, .232, .495), "Bakelite", axis="Y", seg=12)
    # Tampon, encreur, crayon.
    n0 = mark(); box((.105, .072, .012), (0, 0, .006), "DarkMetal", .003); box((.090, .058, .003), (0, 0, .0125), "Leather", .001, segs=1)
    n1 = mark(); box((.105, .072, .008), (0, 0, 0), "DarkMetal", .003); move(n1, (0, .0463, .0463), (-105, 0, 0)); cyl(.0032, .092, (0, .036, .0115), "DarkMetal", axis="X", seg=8, bevel=0)
    move(n0, (.292, .055, .901), (0, 0, -8))
    n0 = mark(); box((.052, .030, .006), (0, 0, .003), "Rubber", .001, segs=1); box((.056, .034, .014), (0, 0, .0125), "Bakelite", .004)
    lathe([(0, .018), (.010, .018), (.010, .022), (.0065, .030), (.0065, .044), (.0090, .051), (.0125, .058), (.0145, .066), (.0143, .072), (.0118, .079), (.0070, .0835), (0, .085)], (0, 0, 0), "RedPaint", seg=18)
    lathe([(0, .0185), (.0118, .0185), (.0118, .0235), (0, .0235)], (0, 0, 0), "BrushedMetal", seg=18)
    move(n0, (.262, -.045, .901), (0, 0, 25))
    pencil((.295, -.150, .9047), 74)
    propre(); finish("RegistryCabinet", budget=14000, size=(.82, .53, 1.35))


# ---------- Téléphone ----------

def finger_wheel(R, r_in, z0, z1):
    """Disque du cadran à 10 trous, face vers -Y (local), entre les profondeurs z0 et z1."""
    bm = bmesh.new(); rh, rc = .165 * R / .97, .725 * R / .97; n = 4
    P = lambda r, a: (r * math.cos(a), r * math.sin(a)); st = math.radians(30)
    V = lambda p, z: bm.verts.new((p[0], -z, p[1]))
    for k in range(12):
        c = math.radians(60) + k * st; a0, a1 = c - st / 2, c + st / 2; rr = [r_in, r_in + (rc - r_in) * .55, rc, rc + (R - rc) * .5, R]
        b = [P(R, a0 + (a1 - a0) * i / n) for i in range(n)] + [P(r, a1) for r in rr[::-1][:-1]] + [P(r_in, a1 + (a0 - a1) * i / n) for i in range(n)] + [P(r, a0) for r in rr[:-1]]
        top = [V(p, z1) for p in b]
        if k < 10:
            cx, cy = P(rc, c); h = [(cx + rh * math.cos(t), cy + rh * math.sin(t)) for t in (math.atan2(p[1] - cy, p[0] - cx) for p in b)]
            ht, hb = [V(p, z1) for p in h], [V(p, z0) for p in h]; m = len(b)
            for i in range(m): j = (i + 1) % m; bm.faces.new((top[i], top[j], ht[j], ht[i])); bm.faces.new((ht[i], ht[j], hb[j], hb[i]))
        else: bm.faces.new(top)
        lo = [V(p, z0) for p in b[:n + 1]]
        for i in range(n): bm.faces.new((top[i], lo[i], lo[i + 1], top[i + 1]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Surface ouverte derrière : vérifier que la face visible regarde bien -Y.
    if sum(f.normal.y * f.calc_area() for f in bm.faces if abs(f.normal.y) > .9) > 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return raw(bm, "BrushedMetal")


def helix(path, R, turns, r, material, per=8):
    """Cordon spiralé : hélice enroulée autour d'une courbe lissée."""
    P = [Vector(p) for p in path]; pts = []
    def cr(t):
        i = min(int(t), len(P) - 2); f = t - i; a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        return .5 * ((2 * b) + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)
    dense = [cr(i / 200 * (len(P) - 1)) for i in range(201)]; acc = [0]
    for a, b in zip(dense, dense[1:]): acc.append(acc[-1] + (b - a).length)
    n = turns * per; k = 0; up = None
    for i in range(n + 1):
        s = acc[-1] * i / n
        while k < 199 and acc[k + 1] < s: k += 1
        f = (s - acc[k]) / max(1e-9, acc[k + 1] - acc[k]); c = dense[k].lerp(dense[k + 1], f); t = (dense[k + 1] - dense[k]).normalized()
        up = (up - t * up.dot(t)).normalized() if up else t.orthogonal().normalized()
        w = 2 * math.pi * i / per; e = min(1, i / per, (n - i) / per); pts.append(c + (up * math.cos(w) + t.cross(up) * math.sin(w)) * R * e)
    return tube(pts, r, material, seg=8, res=1)


def phone():
    """Poste mural de table en bakélite, repère local : centre du socle, z=0 sur la table."""
    B = "Bakelite"
    for sx in (-1, 1):
        for sy in (-1, 1): cyl(.010, .006, (sx * .085, sy * .070, .003), "Rubber", seg=10, bevel=.001, segs=1)
    # (demi-largeur, demi-profondeur, rayon, z, centre y) : jupe évasée, pente du cadran, col, plateau.
    prof = [(.112, .097, .022, .005, 0), (.116, .101, .024, .007, 0), (.116, .101, .024, .014, 0), (.113, .098, .024, .0175, 0), (.110, .095, .026, .020, .001), (.104, .0885, .028, .030, .005),
            (.090, .0775, .028, .048, .012), (.074, .0665, .026, .066, .019), (.0635, .0575, .024, .080, .026), (.0590, .0520, .022, .090, .030), (.0590, .0510, .020, .097, .031), (.0560, .0480, .018, .1005, .031), (.0500, .042, .016, .1015, .031)]
    loft([rrect(a, b, r, z, y, 5) for a, b, r, z, y in prof], B)
    # Cadran incliné : repère local face -Y, basculé vers le haut.
    n0 = mark(); R = .0455
    lathe([(0, -.030), (.052, -.030), (.052, .0005), (.0505, .0035), (.0475, .0045), (.0465, .0035), (.0465, .0012), (0, .0012)], (0, 0, 0), B, axis="Y", seg=36)
    decal("CadranTelephone", (0, -.0022, 0), width=R * 2)
    finger_wheel(R * .955, R * .455, .0042, .0060)
    lathe([(R * .465, .0015), (R * .465, .0066), (R * .435, .0072), (R * .415, .0060), (R * .415, .0015)], (0, 0, 0), "BrushedMetal", axis="Y", seg=28)
    a = math.radians(4); sweep([(.0505 * math.cos(a), -.004, -.002), (.047, -.0085, -.002), (.040, -.0088, -.0035), (.033, -.0088, -.006)], [(-.0022, -.0007), (.0022, -.0007), (.0022, .0007), (-.0022, .0007)], "BrushedMetal", side=(.1, 0, 1))
    move(n0, (0, -.0585, .0600), (-46, 0, 0))
    # Fourche : deux berceaux en U et contact.
    y0 = .031
    for s in (-1, 1):
        U = [(-.027, .098), (.027, .098), (.029, .122), (.027, .141), (.021, .142), (.0185, .130), (.012, .122), (-.012, .122), (-.0185, .130), (-.021, .142), (-.027, .141), (-.029, .122)]
        extrude([(y0 + y, z) for y, z in U], .013, B, x=s * .040, bevel=.0022, segs=1)
        cyl(.0075, .006, (s * .040, y0, .1015), "BrushedMetal", seg=12, bevel=.001, segs=1)
    # Combiné : poignée cintrée, têtes tournées vers le bas.
    n0 = mark(); N = 18; Z = lambda x: .1430 - .020 * (abs(x) / .092) ** 2.2
    path = [(-.092 + .184 * i / N, 0, Z(-.092 + .184 * i / N)) for i in range(N + 1)]
    sweep(path, oval(.0125, .0098, 14), B, side=(0, 1, 0), scale=lambda q: 1 + .30 * abs(2 * q - 1) ** 3)
    for s in (-1, 1):
        n1 = mark()
        lathe([(0, .021), (.010, .020), (.018, .015), (.0225, .006), (.0245, -.002), (.0250, -.004), (.0290, -.0055), (.0305, -.009), (.0305, -.0150), (.0290, -.019), (.0255, -.0205), (.022, -.0190), (0, -.0165)], (0, 0, 0), B, seg=28)
        lathe([(.0250, -.0035), (.0262, -.0045), (.0250, -.0055)], (0, 0, 0), "BrushedMetal", seg=28)
        move(n1, (s * .0915, 0, .1175), (0, s * 13, 0))
    move(n0, (0, y0, 0))
    # Cordon spiralé : du socle (arrière gauche) à la tête gauche.
    cyl(.0060, .016, (-.118, .045, .018), "Rubber", axis="X", seg=10, segs=1)
    cyl(.0045, .016, (-.123, y0, .1165), "Rubber", axis="X", seg=10, segs=1, rot=(0, 10, 0))
    helix([(-.122, .045, .018), (-.140, .040, .014), (-.156, .010, .010), (-.160, -.040, .0095), (-.170, -.072, .0095), (-.186, -.060, .0095), (-.188, -.015, .011), (-.178, .018, .040), (-.158, .030, .085), (-.142, y0, .112), (-.129, y0, .1155)], .0065, 34, .0019, "Rubber", per=7)


def PhoneStand():
    begin(); P = "PaintedMetal"
    # Pied : embase boulonnée, fût plié, goussets.
    box((.46, .42, .022), (0, .01, .021), P, .007, segs=3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            X, Y = sx * .195, .01 + sy * .175; cyl(.022, .012, (X, Y, .006), "Rubber", seg=14, segs=1)
            cyl(.015, .003, (X, Y, .033), "BrushedMetal", seg=14, bevel=.001, segs=1); cyl(.009, .009, (X, Y, .038), "BrushedMetal", seg=6, bevel=.0015, segs=1)
    col = box((.170, .140, .925), (0, .03, .4825), P, .012, segs=3); yf = -.040
    cut(col, box((.126, .012, .185), (0, yf, .545), P, 0))
    box((.120, .004, .178), (0, yf + .0045, .545), P, .0015, segs=1)
    for i in range(4): louvre((0, yf + .003, .500 + i * .027), .078)
    for sx in (-1, 1):
        for sz in (-1, 1): screw((sx * .052, yf + .001, .545 + sz * .080), r=.004)
        prism([(sx * .084, .025, .032), (sx * .185, .025, .032), (sx * .185, .025, .042), (sx * .098, .025, .200), (sx * .084, .025, .200)], (0, .006, 0), P, .0012)
        prism([(sx * .084, .025, .935), (sx * .240, .025, .935), (sx * .240, .025, .910), (sx * .098, .025, .775), (sx * .084, .025, .775)], (0, .006, 0), P, .0012)
        cyl(.012, .0085, (sx * .135, .0275, .905), P, axis="Y", seg=14, segs=1)
    box((.190, .160, .010), (0, .03, .036), P, .003, segs=1)                                           # cordon de soudure / bride
    # Plateau plié, sous-main, galerie.
    tray(.58, .50, .056, .95, bevel=.010); box((.50, .40, .002), (0, -.015, .9508), "Wainscot", .0008, segs=1)
    box((.200, .003, .046), (0, -.2510, .922), "DarkMetal", .0012, segs=1); decal("PlaqueTelephone", (0, -.2540, .922), width=.192)
    zr, xr, yr = .985, .275, .235
    tube(fillet([(-xr, -.02, .950), (-xr, -.02, zr), (-xr, yr, zr), (xr, yr, zr), (xr, -.02, zr), (xr, -.02, .950)], .024, 4), .0050, "BrushedMetal", seg=12, res=1)
    for X, Y in ((-xr, .17), (xr, .17), (-.16, yr), (.16, yr)): cyl(.0042, .038, (X, Y, .967), "BrushedMetal", seg=8, bevel=0); cyl(.009, .004, (X, Y, .9515), "BrushedMetal", seg=10, bevel=.001, segs=1)
    for s in (-1, 1): cyl(.009, .004, (s * xr, -.02, .9515), "BrushedMetal", seg=10, bevel=.001, segs=1)
    # Tablette basse avec annuaire.
    sh = box((.44, .36, .035), (0, -.040, .7075), P, .006); cut(sh, box((.428, .348, .035), (0, -.040, .7135), P, 0))
    n0 = mark(); box((.145, .225, .004), (0, 0, .002), "Leather", .0015, segs=1); box((.137, .216, .032), (.001, 0, .019), "Paper", .002, segs=1); box((.145, .225, .004), (0, 0, .036), "Leather", .0015, segs=1)
    cyl(.019, .2245, (-.067, 0, .019), "Leather", axis="Y", seg=14, bevel=.002, segs=1); move(n0, (.060, -.121, .6955), (0, 0, 91.5))
    n0 = mark(); phone(); move(n0, (-.055, -.040, .9518), (0, 0, -7))
    # Platine d'appel : sonnerie à deux timbres et lampe témoin.
    yb = .205; box((.150, .008, .185), (0, yb, 1.035), P, .003); box((.150, .050, .006), (0, yb - .02, .954), P, .002, segs=1)
    for s in (-1, 1):
        lathe([(0, .023), (.010, .022), (.021, .017), (.029, .008), (.031, 0), (.029, 0), (.026, .005), (0, .005)], (s * .037, yb - .012, 1.085), "BrushedMetal", axis="Y", seg=24)
        cyl(.005, .034, (s * .037, yb - .018, 1.085), "DarkMetal", axis="Y", seg=10, segs=1); screw((s * .065, yb - .005, .985), r=.004); screw((s * .060, yb - .024, .9585), axis="Z", r=.004)
    box((.026, .018, .045), (0, yb - .010, 1.030), B_, .003); rod((0, yb - .018, 1.045), (0, yb - .018, 1.078), .0015, "BrushedMetal", 6); sphere(.0055, (0, yb - .018, 1.080), "BrushedMetal", seg=10, rings=6)
    box((.040, .007, .095), (0, yb + .004, 1.165), P, .002, segs=1)
    n0 = mark()
    lathe([(0, -.040), (.018, -.038), (.030, -.026), (.034, -.012), (.034, .000), (.0385, .001), (.0395, .005), (.0375, .010), (.030, .011), (0, .009)], (0, 0, 0), "DarkMetal", axis="Y", seg=28)
    lathe([(0, .030), (.010, .0287), (.0195, .0240), (.0265, .0165), (.0290, .008), (.0290, .004), (0, .004)], (0, 0, 0), "Indicator", axis="Y", seg=28, group="Indicator")
    for i in range(3): t = math.radians(90 + 120 * i); screw((.0345 * math.cos(t), -.0105, .0345 * math.sin(t)), r=.0026)
    move(n0, (0, yb - .032, 1.222), (-14, 0, 0))
    # Câblage : poste -> presse-étoupe du plateau ; plateau -> boîte de jonction -> embase.
    tube([(-.010, .058, .968), (.010, .095, .962), (.050, .130, .957), (.095, .150, .957), (.120, .165, .962), (.124, .180, .955), (.124, .182, .940)], .0036, "Rubber", seg=8, res=4)
    lathe([(0, 0), (.013, 0), (.013, .005), (.009, .007), (.008, .016), (0, .016)], (.124, .182, .950), B_, seg=14)
    tube([(0, yb - .020, 1.010), (.012, yb - .020, .985), (.055, yb - .025, .968), (.100, yb - .022, .966), (.124, .182, .960)], .0028, "Rubber", seg=8, res=3)
    zj = .330; xc = .100
    tube([(.124, .182, .925), (.122, .160, .905), (.112, .080, .885), (xc, .010, .860), (xc - .004, -.010, .800), (xc - .004, -.012, .60), (xc - .004, -.016, .47), (.085, -.040, .440), (.060, -.056, .420), (.035, -.058, .395), (.033, -.058, .365)], .0048, "Rubber", seg=8, res=4)
    for z in (.785, .655, .515): box((.016, .024, .012), (xc - .008, -.012, z), "BrushedMetal", .003, segs=1)
    box((.110, .036, .080), (0, yf - .012, zj), B_, .008); box((.112, .003, .082), (0, yf - .015, zj), "DarkMetal", .001, segs=1)
    for s in (-1, 1): screw((s * .043, yf - .0315, zj), r=.0045)
    box((.030, .002, .030), (0, yf - .0305, zj), B_, .0008, segs=1)
    for X in (.033, -.033): lathe([(0, 0), (.010, 0), (.010, .008), (.008, .010), (.007, .018), (0, .018)], (X, yf - .018, zj + .038), B_, seg=12) if X > 0 else lathe([(0, 0), (.010, 0), (.010, -.008), (.008, -.010), (.007, -.018), (0, -.018)], (X, yf - .018, zj - .038), B_, seg=12)
    tube([(-.033, -.058, .285), (-.033, -.058, .240), (-.036, -.064, .140), (-.040, -.080, .070), (-.046, -.100, .042), (-.050, -.106, .028)], .0048, "Rubber", seg=8, res=4)
    cyl(.012, .010, (-.050, -.106, .036), B_, seg=12, segs=1)
    # Bloc-notes et crayon.
    n0 = mark(); box((.122, .168, .004), (0, 0, .002), "Leather", .0012, segs=1); box((.112, .149, .007), (0, -.004, .0072), "Paper", .0008, segs=1)
    decal("FeuilleOrdre", (0, -.004, .0121), width=.1105, rot=(-90, 0, 0)); box((.060, .020, .004), (0, .077, .0125), "BrushedMetal", .0015, segs=1); cyl(.0045, .050, (0, .083, .0135), "BrushedMetal", axis="X", seg=10, segs=1)
    move(n0, (.180, -.075, .9517), (0, 0, -9))
    pencil((.1050, -.090, .9555), 76, "RedPaint", .12)
    propre(); finish("PhoneStand", budget=16000, size=(.6, .55, 1.3))


B_ = "Bakelite"


# ---------- Table de campagne et mallette ----------

def courier_case():
    """Mallette de courrier fermée, repère local : centre du dessous, face -Y."""
    hx, hy, H, zs = .278, .163, .140, .083; Lt = "Leather"; M = "BrushedMetal"
    box((hx * 2, hy * 2, zs - .004), (0, 0, .004 + (zs - .004) / 2), Lt, .008, segs=2); box((hx * 2, hy * 2, H - zs), (0, 0, (H + zs) / 2), Lt, .008, segs=3)
    box((hx * 2 + .005, hy * 2 + .005, .013), (0, 0, zs), M, .003, segs=1); box((hx * 2 + .0065, hy * 2 + .0065, .0016), (0, 0, zs), "DarkMetal", 0)
    # Coins embouti : trois quarts de disque et une bille.
    R, e, n = .046, .0022, 6; quart = [(0, 0)] + [(R * math.cos(math.pi / 2 * i / n), R * math.sin(math.pi / 2 * i / n)) for i in range(n + 1)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            for top in (0, 1):
                z0, sz = (H, -1) if top else (.004, 1); X, Y = sx * hx, sy * hy; i4 = .004
                prism([(X - sx * (i4 + a), Y - sy * (i4 + b), z0) for a, b in quart], (0, 0, -sz * e), M)
                prism([(X - sx * (i4 + a), Y, z0 + sz * (i4 + b * .82)) for a, b in quart], (0, sy * e, 0), M)
                prism([(X, Y - sy * (i4 + a), z0 + sz * (i4 + b * .82)) for a, b in quart], (sx * e, 0, 0), M)
                box((.017, .017, .017), (X - sx * .0062, Y - sy * .0062, z0 + sz * .0062), M, .0068, segs=1 + top)
                if top:
                    for a, b in ((.029, .009), (.009, .029)): screw((X - sx * a, Y - sy * b, H + e), axis="Z", r=.0032)
                screw((X - sx * .026, Y + sy * (e + .0005), z0 + sz * .012), r=.003, back=sy > 0)
    # Sangles cousues avec boucles.
    t, r, y1, z1 = .004, .011, hy + .0025, H
    def path(o):
        c = [(-(y1 + o), .002)] + [(-(y1 - r) - (r + o) * math.cos(a), z1 - r + (r + o) * math.sin(a)) for a in (math.pi / 2 * i / 5 for i in range(6))]
        return c + [(-y, z) for y, z in c[::-1]]
    st = []
    for s in (-1, 1):
        x = s * .205; loft([[(X, y, z) for y, z in path(t) + path(-.0006)[::-1]] for X in (x - .016, x + .016)], Lt)
        for d in (-1, 1):
            X = x + d * .0122
            for i in range(21):
                y = -.150 + i * .0148
                if -.098 < y < -.018: continue
                st.append(((X, y, H + t), (0, 1, 0), (0, 0, 1)))
            for i in range(8): st.append(((X, -(y1 + t), .010 + i * .0152), (0, 0, 1), (0, -1, 0)))
        yb, zt = -.080, H + t                                                                         # boucle sur le dessus
        box((.030, .110, .0036), (x, yb + .048, zt + .0014), Lt, .0014, segs=1)
        prism([(x - .015, yb + .102, zt + .0032), (x + .015, yb + .102, zt + .0032), (x + .013, yb + .113, zt + .0032), (x, yb + .122, zt + .0032), (x - .013, yb + .113, zt + .0032)], (0, 0, -.0036), Lt)
        tube(fillet([(x + a * .021, yb + b * .018, zt + .004) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], .007, 2, True), .0027, M, seg=8, res=1, cyclic=True)
        rod((x, yb - .018, zt + .006), (x, yb + .019, zt + .0075), .0017, M, 6)
        box((.038, .009, .0090), (x, yb + .040, zt + .0022), Lt, .002, segs=1)
        for i in range(3): cyl(.002, .0012, (x, yb + .060 + i * .013, zt + .0033), "DarkMetal", seg=8, bevel=0)
    # Couture du couvercle, entre les sangles.
    for i in range(27):
        for sy in (-1, 1):
            X = -.172 + i * .01323
            if sy < 0 and abs(X) < .055: continue
            st.append(((X, sy * .1475, H), (1, 0, 0), (0, 0, 1)))
    stitches(st)
    # Fermeture centrale : boîtier incliné portant le témoin, moraillon.
    yf = -hy - .0025
    extrude([(-.158, .088), (-.171, .088), (-.1775, .100), (-.1775, .115), (-.138, .1545), (-.124, .1545), (-.104, .1385), (-.120, .1300)], .078, M, bevel=.0030)
    n0 = mark()
    lathe([(0, -.004), (.0275, -.004), (.0275, .002), (.0262, .0042), (.0238, .0042), (.0230, .002), (0, .002)], (0, 0, 0), "DarkMetal", axis="Y", seg=24)
    lathe([(0, .0125), (.010, .0115), (.0175, .0085), (.0222, .0045), (.0228, .001), (0, .001)], (0, 0, 0), "Indicator", axis="Y", seg=28, group="Indicator")
    for sx in (-1, 1):
        for sz in (-1, 1): screw((sx * .032, -.001, sz * .020), r=.0032)
    move(n0, (0, -.15775, .13475), (-45, 0, 0))
    box((.056, .006, .052), (0, yf, .066), M, .002, segs=1); lathe([(0, .004), (.0075, .004), (.009, .0025), (.009, 0), (0, 0)], (0, yf - .003, .062), "DarkMetal", axis="Y", seg=16)
    box((.0022, .002, .008), (0, yf - .0073, .061), B_, 0)
    for s in (-1, 1): screw((s * .022, yf - .004, .046), r=.0028); screw((s * .022, yf - .004, .080), r=.0028)
    # Serrures à combinaison (molettes sans chiffres).
    for s in (-1, 1):
        x = s * .124; box((.074, .006, .040), (x, yf, .056), M, .002, segs=1); box((.050, .008, .017), (x, yf - .003, .052), "DarkMetal", .002, segs=1)
        for i in (-1, 0, 1): cyl(.0085, .0095, (x + i * .0135, yf - .0035, .052), M, axis="X", seg=10, bevel=.0012, segs=1); cyl(.0060, .003, (x + (i + .5) * .0135, yf - .0035, .052), "DarkMetal", axis="X", seg=6, bevel=0) if i < 1 else None
        box((.040, .004, .030), (x, yf - .0000, .108), M, .0015, segs=1); box((.030, .007, .044), (x, yf - .0040, .092), M, .0025, segs=1); cyl(.0048, .030, (x, yf - .005, .1145), M, axis="X", seg=10, segs=1)
        for d in (-1, 1): screw((x + d * .031, yf - .004, .056), r=.0028)
    # Poignée de cuir gansée.
    for s in (-1, 1):
        x = s * .058; box((.024, .006, .032), (x, yf, .024), M, .002, segs=1); cyl(.0052, .022, (x, yf - .0065, .030), M, axis="X", seg=10, segs=1); loop((x, yf - .015, .031), .0085, .0115, .0024, M, normal="X", n=10)
    hp = [(-.058, -.190, .031), (-.054, -.197, .031), (-.042, -.206, .032), (-.025, -.211, .033), (0, -.213, .033), (.025, -.211, .033), (.042, -.206, .032), (.054, -.197, .031), (.058, -.190, .031)]
    sweep(hp, oval(.0062, .0080, 12), Lt, side=(0, 0, 1), scale=lambda q: .72 + .5 * math.sin(math.pi * q) ** .7)
    # Plaque et trèfle sur le couvercle.
    box((.214, .057, .003), (0, -.045, H + .0008), M, .001, segs=1); decal("PlaqueSecret", (0, -.045, H + .0036), width=.206, rot=(-90, 0, 0))
    for sx in (-1, 1):
        for sy in (-1, 1): screw((sx * .102, -.045 + sy * .0235, H + .0025), axis="Z", r=.0024)
    decal("Trefle", (0, .060, H + .0014), width=.112, rot=(-90, 0, 0))


def cuff(n0_loc, rot, open_=False):
    """Bracelet de menotte : mâchoire double, boîtier de serrure, anneau."""
    n0 = mark(); M = "BrushedMetal"; r = .029
    a0, a1 = (25, 300) if open_ else (0, 352)
    pts = [Vector((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), 0)) for a in (a0 + (a1 - a0) * i / 18 for i in range(19))]
    rings = [[p + p.normalized() * u + Vector((0, 0, v)) for u, v in ((-.0022, -.0045), (.0022, -.0045), (.0022, .0045), (-.0022, .0045))] for p in pts]
    loft(rings, M)
    box((.020, .034, .0125), (r + .003, 0, 0), M, .004); cyl(.0032, .014, (r + .006, .006, 0), "DarkMetal", seg=8, bevel=0); cyl(.0045, .010, (r + .017, 0, 0), M, axis="X", seg=10, segs=1)
    loop((r + .026, 0, 0), .0075, .0062, .0020, M, n=10)
    move(n0, n0_loc, rot)


def chain(path, pitch, material="BrushedMetal"):
    """Chaîne posée : maillons alternés à plat et sur chant le long du chemin."""
    P = [Vector(p) for p in path]; d = [0]
    for a, b in zip(P, P[1:]): d.append(d[-1] + (b - a).length)
    n = round(d[-1] / pitch)
    for i in range(n):
        s = d[-1] * (i + .5) / n; k = next(j for j in range(1, len(d)) if d[j] >= s); f = (s - d[k - 1]) / (d[k] - d[k - 1]); p = P[k - 1].lerp(P[k], f); v = P[k] - P[k - 1]
        o = loop((0, 0, 0), .0110, .0062, .0021, material, n=8, m=4)
        o.matrix_world = Matrix.Translation(p) @ v.to_track_quat("X", "Z").to_matrix().to_4x4() @ Matrix.Rotation(math.radians(24 if i % 2 else -62), 4, "X")


def BriefcaseTable():
    begin(); P = "PaintedMetal"; T = .68
    tray(1.0, .70, .046, T, bevel=.009)
    # Encadrement riveté et renforts d'angle.
    for sx in (-1, 1):
        for sy in (-1, 1):
            X, Y = sx * .5, sy * .35
            prism([(X - sx * .010, Y - sy * .010, T - .001), (X - sx * .085, Y - sy * .010, T - .001), (X - sx * .010, Y - sy * .085, T - .001)], (0, 0, .0032), "DarkMetal", .0008)
            for a, b in ((.022, .022), (.058, .020), (.020, .058)): screw((X - sx * a, Y - sy * b, T + .003), axis="Z", r=.005)
            # Pied : tube évasé, douille, collier, embout caoutchouc.
            a, b = Vector((sx * .435, sy * .285, T - .012)), Vector((sx * .470, sy * .320, .012)); u = lambda z: a.lerp(b, (a.z - z) / (a.z - b.z))
            rod(u(T - .0060), u(.030), .0145, P, 14); rod(u(T - .055), u(T - .0045), .0195, "DarkMetal", 14, .002); rod(u(.340), u(.365), .0175, "BrushedMetal", 14)
            lathe([(0, 0), (.021, 0), (.0225, .004), (.0215, .018), (.018, .046), (.0140, .048)], (b.x, b.y, 0), "Rubber", seg=14)
            q = u(.352); cyl(.006, .022, (q.x, q.y - .017, q.z), "BrushedMetal", axis="Y", seg=10, bevel=0); box((.022, .005, .008), (q.x, q.y - .028, q.z), "BrushedMetal", .002, segs=1)
            # Jambes de force vers le cadre.
            h = u(.455); k = Vector((sx * .285, sy * .318, T - .024)); rod((h.x, h.y, h.z), k, .0062, "BrushedMetal", 8); cyl(.011, .034, (h.x, h.y, h.z), "DarkMetal", axis="Y", seg=12, bevel=0); box((.034, .012, .040), k, "DarkMetal", .003, segs=1)
    def leg(sx, sy, z): return Vector((sx * .435, sy * .285, T - .012)).lerp(Vector((sx * .470, sy * .320, .012)), (T - .012 - z) / (T - .024))
    for sx in (-1, 1):
        rod(leg(sx, -1, .150), leg(sx, 1, .150), .0105, P, 12)
        for sy in (-1, 1): rod(leg(sx, sy, .134), leg(sx, sy, .166), .0185, "DarkMetal", 14)
        for sy in (-1, 1): p = leg(sx, sy, .60); box((.020, .020, .012), (p.x, p.y, .615), "DarkMetal", .002, segs=1)
    a, b = leg(-1, 1, .150), leg(1, 1, .150); rod((a.x, 0, .150), (b.x, 0, .150), .0105, P, 12)
    for s in (-1, 1): cyl(.0165, .034, (s * abs(a.x), 0, .150), "DarkMetal", axis="Y", seg=14, segs=1)
    # Croix de Saint-André arrière.
    p, q, r, s = leg(-1, 1, .56), leg(1, 1, .205), leg(1, 1, .56), leg(-1, 1, .205); o = Vector((0, .008, 0))
    rod(p + o, q + o, .0068, "BrushedMetal", 8); rod(r - o, s - o, .0068, "BrushedMetal", 8)
    for v in (p, q, r, s): cyl(.012, .040, v, "DarkMetal", axis="Y", seg=12, bevel=0)
    m = (p + q) / 2; cyl(.013, .034, m, "DarkMetal", axis="Y", seg=12, bevel=0)
    # Longeron avant sous le plateau, poignées de transport, plaque.
    for y in (-.2, .2): box((.96, .030, .022), (0, y, T - .016), P, 0)
    for s in (-1, 1):
        for y in (-.055, .055): box((.010, .024, .024), (s * .502, y, T - .023), "DarkMetal", .003, segs=1)
        tube(fillet([(s * .505, -.055, T - .024), (s * .5095, -.055, T - .030), (s * .5095, -.055, T - .054), (s * .5095, .055, T - .054), (s * .5095, .055, T - .030), (s * .505, .055, T - .024)], .014, 2), .0045, "BrushedMetal", seg=8, res=1)
    box((.112, .003, .040), (-.36, -.3510, T - .023), "DarkMetal", .001, segs=1); decal("PlaqueSerie", (-.36, -.3540, T - .023), width=.098)
    for i in range(9):
        X = -.40 + i * .1
        if i > 1: screw((X, -.3515, T - .036), r=.004, material=P)
    # Tapis caoutchouc, mallette, menottes.
    box((.66, .43, .006), (0, .055, T + .0025), "Rubber", .0015, segs=1); 
    n0 = mark(); courier_case(); 
    cuff((.004, -.2265, .0345), (90, 25, -75))
    move(n0, (-.02, .060, T + .0035), (0, 0, 3))
    zc = T + .0075
    chain([(.012, -.216, zc + .0075), (.024, -.231, zc + .002), (.045, -.247, zc - .001), (.085, -.262, zc - .001), (.130, -.271, zc - .001), (.170, -.270, zc - .001), (.210, -.258, zc - .001), (.250, -.249, zc - .001), (.285, -.253, zc - .001), (.3145, -.261, zc - .001)], .0172)
    cuff((.372, -.250, T + .0064), (0, 0, 190), open_=True)
    propre(); finish("BriefcaseTable", budget=14000, size=(1.03, .72, .9))


for f in (RegistryCabinet, PhoneStand, BriefcaseTable):
    if ONLY in (None, f.__name__): f()
