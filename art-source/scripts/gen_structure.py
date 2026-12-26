"""Structure du bunker : porte blindée ronde, luminaire fluorescent, nappe de tuyaux, chemin de câbles.
blender -b --factory-startup --python-exit-code 1 --python gen_structure.py -- [--quick] [--only Nom] [--vue]
--vue : ajoute des vues de contrôle rapprochées (par-dessous) Temp/ArtPreviews/_<Nom>_vue.png
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, math
from mathutils import Vector, Matrix
import np_lib as L
from np_lib import begin, box, cyl, sphere, extrude, lathe, tube, screw, decal, finish

VUE = "--vue" in L.ARGS


# ---------- Aides communes ----------

def want(name): return L.ONLY in (None, name)


def pol(r, a, h=0.0):
    """Point polaire dans le plan du mur : rayon, angle (deg, 0 = droite), h = avancée vers le joueur."""
    t = math.radians(a); return (r * math.cos(t), -h, r * math.sin(t))


def rbox(r, a, h, size, material, bevel=.004, off=0.0, group="Main", segs=2, tilt=0.0):
    """Pavé orienté radialement. size=(radial, profondeur, tangentiel), off = décalage tangentiel."""
    x, y, z = pol(r, a, h); t = math.radians(a)
    return box(size, (x - off * math.sin(t), y, z + off * math.cos(t)), material, bevel, rot=(0, -a - tilt, 0), group=group, segs=segs)


def rcyl(r0, r1, a, h, rad, material, seg=16, bevel=.003, group="Main", segs=2, off=0.0):
    """Cylindre d'axe radial, du rayon r0 au rayon r1."""
    x, y, z = pol((r0 + r1) / 2, a, h); t = math.radians(a)
    return cyl(rad, r1 - r0, (x - off * math.sin(t), y, z + off * math.cos(t)), material, axis="X", seg=seg, bevel=bevel, rot=(0, -a, 0), group=group, segs=segs)


def prism(pts, vec, material, bevel=.004, group="Main", segs=2):
    """Contour 3D plan (liste de points) extrudé selon vec : goussets, platines découpées."""
    bm = bmesh.new(); v = Vector(vec)
    a = [bm.verts.new(p) for p in pts]; b = [bm.verts.new(Vector(p) + v) for p in pts]
    bm.faces.new(a); bm.faces.new(b[::-1]); n = len(a)
    for i in range(n): bm.faces.new((a[i], b[i], b[(i + 1) % n], a[(i + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return L._add(bm, material, (0, 0, 0), (0, 0, 0), group, bevel, segs)


def wire(pts, r, material, n=6, closed=False, group="Main"):
    """Fil ou tube balayé le long d'une ligne brisée, coudes en onglet : peu de triangles, forme exacte."""
    P = [Vector(p) for p in pts]; m = len(P); bm = bmesh.new(); rings = []
    seg = [(P[(i + 1) % m] - P[i]).normalized() for i in range(m if closed else m - 1)]
    ref = Vector((0, 0, 1)) if abs(seg[0].z) < .9 else Vector((1, 0, 0)); u = seg[0].cross(ref).normalized()
    for i, p in enumerate(P):
        d0 = seg[i - 1] if (i or closed) else seg[0]; d1 = seg[i] if i < len(seg) else seg[-1]; t = (d0 + d1).normalized()
        u = (u - t * u.dot(t)).normalized(); w = t.cross(u); k = 1 / max(.5, t.dot(d1)); nrm = d1 - d0
        ring = []
        for j in range(n):
            q = 2 * math.pi * j / n; o = (u * math.cos(q) + w * math.sin(q)) * r
            if nrm.length > 1e-4: e = nrm.normalized(); o += e * o.dot(e) * (k - 1)
            ring.append(bm.verts.new(p + o))
        rings.append(ring)
    pairs = list(zip(rings, rings[1:])) + ([(rings[-1], rings[0])] if closed else [])
    for a, b in pairs:
        for j in range(n): bm.faces.new((a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]))
    if not closed: bm.faces.new(rings[0]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return L._add(bm, material, (0, 0, 0), (0, 0, 0), group, 0, 1)


def arc(c, r, a0, a1, n, plane="XZ", k=0.0):
    """Points d'un arc de cercle dans le plan donné (k = troisième coordonnée)."""
    out = []
    for i in range(n + 1):
        t = math.radians(a0 + (a1 - a0) * i / n); p, q = c[0] + r * math.cos(t), c[1] + r * math.sin(t)
        out.append((p, k, q) if plane == "XZ" else (k, p, q))
    return out


def torus(R, r, loc, material, axis="Y", seg=48, n=10, group="Main"):
    """Tore fermé (jante, joint)."""
    bm = bmesh.new(); V = [[bm.verts.new(((R + r * math.cos(q)) * math.cos(t), (R + r * math.cos(q)) * math.sin(t), r * math.sin(q)))
                            for q in (2 * math.pi * j / n for j in range(n))] for t in (2 * math.pi * i / seg for i in range(seg))]
    for i in range(seg):
        for j in range(n): bm.faces.new((V[i][j], V[(i + 1) % seg][j], V[(i + 1) % seg][(j + 1) % n], V[i][(j + 1) % n]))
    a = {"X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Y": Matrix.Rotation(math.pi / 2, 4, "X"), "Z": Matrix()}[axis]
    bmesh.ops.transform(bm, matrix=a, verts=bm.verts); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return L._add(bm, material, loc, (0, 0, 0), group, 0, 1)


def disc_decal(name, r, loc, seg=28):
    """Cadran rond découpé dans un décal carré, face vers -Y."""
    u0, v0, u1, v1 = L._decals[name]["uv"]; bm = bmesh.new(); uv = bm.loops.layers.uv.new("UV0")
    vs = [bm.verts.new((r * math.cos(t), 0, r * math.sin(t))) for t in (2 * math.pi * i / seg for i in range(seg))]
    f = bm.faces.new(vs)
    for l in f.loops: l[uv].uv = (u0 + (u1 - u0) * (.5 + .49 * l.vert.co.x / r), v0 + (v1 - v0) * (.5 + .49 * l.vert.co.z / r))
    bm.normal_update()
    if f.normal.y > 0: bmesh.ops.reverse_faces(bm, faces=[f])
    o = L._add(bm, "Decal", loc, (0, 0, 0), "Main", 0, 1); o["fitted"] = True; return o


def wrap_decal(name, x, y, z, r, width, ang, n=8):
    """Décal enroulé sur un tuyau d'axe X ; ang = direction du centre (deg, 0 = vers -Y, 90 = vers le bas)."""
    u0, v0, u1, v1 = L._decals[name]["uv"]; h = width / L._decals[name]["aspect"]; bm = bmesh.new(); uv = bm.loops.layers.uv.new("UV0")
    rows = []
    for i in range(n + 1):
        s = i / n; t = math.radians(ang) + (.5 - s) * h / r                       # s : bas -> haut
        rows.append([(bm.verts.new((x + sx * width / 2, y - r * math.cos(t), z - r * math.sin(t))), (u, v0 + (v1 - v0) * s)) for sx, u in ((-1, u0), (1, u1))])
    for a, b in zip(rows, rows[1:]):
        q = (a[0], a[1], b[1], b[0]); f = bm.faces.new([c[0] for c in q])
        for l, c in zip(f.loops, q): l[uv].uv = c[1]
    o = L._add(bm, "Decal", (0, 0, 0), (0, 0, 0), "Main", 0, 1); o["fitted"] = True; return o


def hexbolt(loc, axis="Y", r=.016, h=.012, material="DarkMetal", washer=True, sgn=-1, group="Main"):
    """Boulon six pans + rondelle posé en loc (surface), dépassant de h dans le sens sgn de l'axe."""
    i = "XYZ".index(axis); p = list(loc); q = list(loc)
    if washer:
        p[i] += sgn * .001; cyl(r * 1.45, .006, p, material, axis=axis, seg=12, bevel=0, group=group)
    q[i] += sgn * h / 2
    return cyl(r, h, q, material, axis=axis, seg=6, bevel=r * .12 if washer else 0, segs=1, group=group)


def seg1(o):
    """Chanfrein simple (lathe impose 2 segments)."""
    o.modifiers["b"].segments = 1; return o


def slotted(y, s, z0, z1, za, zb, n, material):
    """Âme de longeron perforée : tôle de 3 mm, n lumières oblongues au pas régulier (couture parfaite entre modules)."""
    bm = bmesh.new(); p = 2 * HL / n; X = [-HL]; hole = []
    for i in range(n): X += [-HL + i * p + p * .28, -HL + i * p + p * .72]
    X.append(HL); Z = [z0, za, zb, z1]; Y = (y, y + s * .003)
    V = {(i, j, k): bm.verts.new((X[i], Y[k], Z[j])) for i in range(len(X)) for j in range(4) for k in (0, 1)}
    for i in range(len(X) - 1):
        for j in range(3):
            if j == 1 and i % 2: continue
            for k in (0, 1): bm.faces.new([V[c] for c in ((i, j, k), (i + 1, j, k), (i + 1, j + 1, k), (i, j + 1, k))])
        if i % 2:
            for a, b in (((i, 1), (i + 1, 1)), ((i + 1, 1), (i + 1, 2)), ((i + 1, 2), (i, 2)), ((i, 2), (i, 1))): bm.faces.new([V[c] for c in ((*a, 0), (*b, 0), (*b, 1), (*a, 1))])
        for j in (0, 3): bm.faces.new([V[c] for c in ((i, j, 0), (i + 1, j, 0), (i + 1, j, 1), (i, j, 1))])
    for i in (0, len(X) - 1):
        for j in range(3): bm.faces.new([V[c] for c in ((i, j, 0), (i, j + 1, 0), (i, j + 1, 1), (i, j, 1))])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return L._add(bm, material, (0, 0, 0), (0, 0, 0), "Main", 0, 1)


def vue(name, shots, lens=35):
    """Vues de contrôle supplémentaires (jamais exportées)."""
    if not VUE: return
    s = bpy.context.scene; tmp = []
    for loc, e, sz in (((-1.5, -2.2, -.9), 60, 1), ((1.6, -1.5, -1.0), 30, .8)):
        l = bpy.data.lights.new("v", "AREA"); l.energy = e; l.size = sz; o = bpy.data.objects.new("v", l); o.location = loc
        o.rotation_euler = (Vector((0, -.1, 0)) - o.location).to_track_quat("-Z", "Y").to_euler(); s.collection.objects.link(o); tmp.append(o)
    c = bpy.data.objects.new("v", bpy.data.cameras.new("v")); c.data.lens = lens; s.collection.objects.link(c); s.camera = c; tmp.append(c)
    s.render.resolution_x, s.render.resolution_y = 1300, 800
    for i, (p, t) in enumerate(shots):
        c.location = p; c.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
        s.render.filepath = os.path.join(L.PREVIEW, f"_{name}_vue{i}.png"); bpy.ops.render.render(write_still=True)
    for o in tmp: bpy.data.objects.remove(o)


# ---------- Porte blindée ----------

def blast_door():
    begin()
    # Cadre à gradins scellé dans le mur
    seg1(lathe([(1.15, 0), (1.15, .05), (1.065, .05), (1.065, .115), (1.035, .145), (.96, .145), (.93, .12), (.93, .0)], (0, 0, 0), "PaintedMetal", axis="Y", seg=64, bevel=.006))
    cyl(.945, .02, (0, -.012, 0), "DarkMetal", axis="Y", seg=48, bevel=0)                   # fond sombre du jeu cadre/battant
    torus(.918, .017, (0, -.075, 0), "Rubber", seg=56, n=5)                                 # joint d'étanchéité
    for i in range(24):                                                                      # boulons d'ancrage
        a = 7.5 + 15 * i
        if 255 < a < 285 or 165 < a < 195: continue
        hexbolt(pol(1.108, a, .05), r=.019, h=.018)
    for i in range(24):                                                                      # goussets du cadre, entre les boulons
        a = 15 * i
        if 250 < a < 290 or 160 < a < 200: continue
        t = math.radians(a); n = Vector((-math.sin(t), 0, math.cos(t))) * .012
        prism([Vector(pol(1.055, a, .045)) - n / 2, Vector(pol(1.14, a, .045)) - n / 2, Vector(pol(1.14, a, .058)) - n / 2, Vector(pol(1.055, a, .105)) - n / 2], n, "PaintedMetal", .002, segs=1)

    # Battant : jante épaisse, couronne en creux, moyeu
    seg1(lathe([(.902, .015), (.902, .17), (.885, .188), (.80, .188), (.785, .173), (.785, .132), (.505, .132), (.505, .168), (.488, .188), (.345, .188), (.335, .178), (.29, .178)],
          (0, 0, 0), "PaintedMetal", axis="Y", seg=64, bevel=.005))
    for i in range(48):                                                                      # rivets de jante
        a = 3.75 + 7.5 * i
        if min(abs((a - 22.5) % 45), 45 - abs((a - 22.5) % 45)) < 5 or 165 < a < 195: continue
        sphere(.0095, pol(.843, a, .187), "PaintedMetal", scale=(1, .6, 1), seg=6, rings=4)
    for q in (45, 135, 225, 315):                                                            # nervures en T des secteurs diagonaux
        for d in (-9, 9):
            rbox(.645, q + d, .150, (.29, .05, .016), "PaintedMetal", .003, segs=1)
            rbox(.645, q + d, .176, (.292, .010, .046), "PaintedMetal", .003, segs=1)
        rbox(.645, q, .140, (.13, .022, .13), "PaintedMetal", .006, segs=1)                  # platine de renfort entre nervures
        for dr in (-.045, .045):
            for o in (-.045, .045): rbox(.645 + dr, q, .153, (.014, .008, .014), "DarkMetal", .003, off=o, segs=1)

    # Verrous radiaux : came centrale, biellettes, tiges, guides, gâches
    lathe([(.325, .17), (.325, .212), (.29, .218), (.20, .218), (.19, .212), (0, .212)], (0, 0, 0), "DarkMetal", axis="Y", seg=40, bevel=0)
    H = .236
    for i in range(8):
        a = 22.5 + 45 * i
        rcyl(.375, 1.0, a, H, .031, "BrushedMetal", seg=18, bevel=0)
        rcyl(.52, .56, a, H, .039, "DarkMetal", seg=16, bevel=.004, segs=1)                  # bague d'arrêt
        rcyl(.372, .405, a, H, .040, "DarkMetal", seg=12, bevel=.004, segs=1)                # chape
        for rr, dr, w in ((.445, .062, .098), (.843, .078, .125)):                           # guides vissés sur le battant
            rbox(rr, a, .230, (dr, .098, w * .72), "PaintedMetal", .010, segs=1)
            rbox(rr, a, .196, (dr, .022, w * 1.35), "PaintedMetal", .004, segs=1)
            for o in (-1, 1): hexbolt((lambda p, t: (p[0] - o * w * .53 * math.sin(t), p[1], p[2] + o * w * .53 * math.cos(t)))(pol(rr, a, .207), math.radians(a)), r=.009, h=.009, washer=False)
        rbox(1.0, a, .200, (.085, .165, .130), "DarkMetal", .012, segs=1)                            # gâche fixée au cadre
        rbox(1.0, a, .140, (.10, .03, .20), "DarkMetal", .005, segs=1)
        rcyl(.948, .965, a, H, .043, "BrushedMetal", seg=16, bevel=0)
        for o in (-.082, .082):
            t = math.radians(a); p = pol(1.0, a, .155); hexbolt((p[0] - o * math.sin(t), p[1], p[2] + o * math.cos(t)), r=.010, h=.011, washer=False, material="BrushedMetal")
        # biellette inclinée came -> tige
        p, q = Vector(pol(.262, a + 17, .226)), Vector(pol(.385, a, .226)); d = q - p; ang = math.degrees(math.atan2(d.z, d.x)); m = (p + q) / 2
        box((d.length + .036, .014, .034), m, "BrushedMetal", .004, rot=(0, -ang, 0), segs=1)
        cyl(.013, .040, (p.x, -.225, p.z), "DarkMetal", axis="Y", seg=8, bevel=0)
        cyl(.012, .062, (q.x, -.250, q.z), "DarkMetal", axis="Y", seg=8, bevel=0)

    # Palier de l'arbre du volant
    lathe([(.155, .205), (.155, .228), (.10, .234), (.075, .262), (.066, .290), (.045, .290), (.045, .28), (0, .28)], (0, 0, 0), "PaintedMetal", axis="Y", seg=28, bevel=0)
    for i in range(6): hexbolt(pol(.127, 30 + 60 * i, .230), r=.010, h=.010, washer=False)

    # Charnière massive à gauche
    X, HB = -1.075, .222
    box((.185, .075, .74), (-1.105, -.0375, 0), "DarkMetal", .008)                            # platine murale
    for z in (-.325, .325):
        for x in (-1.16, -1.05): hexbolt((x, -.075, z), r=.017, h=.016)
    for z, h in ((-.245, .13), (0, .075), (.245, .13)):                                       # charnons fixes et leur massif
        cyl(.074, h, (X, -HB, z), "DarkMetal", seg=24, bevel=.006, segs=1)
        prism([(X - .073, -.06, z - h / 2 + .004), (X + .073, -.06, z - h / 2 + .004), (X + .073, -HB, z - h / 2 + .004), (X - .073, -HB, z - h / 2 + .004)], (0, 0, h - .008), "DarkMetal", .004, segs=1)
    for z in (-.109, .109):                                                                   # pentures du battant
        cyl(.071, .134, (X, -HB, z), "PaintedMetal", seg=24, bevel=.006, segs=1)
        prism([(X, -.172, z - .058), (X, -.172, z + .058), (-.80, -.172, z + .050), (-.50, -.172, z + .036), (-.475, -.172, z + .018), (-.475, -.172, z - .018), (-.50, -.172, z - .036), (-.80, -.172, z - .050)], (0, -.040, 0), "PaintedMetal", .007)
        prism([(X + .055, -.208, z - .010), (X + .055, -.262, z - .010), (-.90, -.250, z - .010), (-.60, -.216, z - .010), (-.60, -.208, z - .010)], (0, 0, .020), "PaintedMetal", .004, segs=1)
        for x, o in ((-.84, .031), (-.72, .029), (-.55, .0)):
            for s in ((-1, 1) if o else (1,)): hexbolt((x, -.212, z + s * o), r=.012, h=.013, material="BrushedMetal", washer=False)
        prism([(-.79, -.125, z - .03), (-.79, -.175, z - .03), (-.50, -.175, z - .03), (-.50, -.125, z - .03)], (0, 0, .06), "PaintedMetal", .004, segs=1)   # cale sous penture
    for s in (-1, 1):
        lathe([(.052, .305), (.052, .325), (.040, .340), (0, .344)], (X, -HB, 0), "BrushedMetal", seg=18, bevel=0, rot=(0 if s > 0 else 180, 0, 0))
        cyl(.007, .03, (X, -HB, s * .352), "BrushedMetal", seg=8, bevel=0)                     # graisseur

    # Manomètre (secteur droit) et sa ligne de prise de pression
    G = (.655, 0, .035)
    lathe([(.108, .125), (.108, .150), (.098, .158), (.098, .200), (.092, .208), (.082, .208), (.078, .196), (0, .196)], (G[0], 0, G[2]), "DarkMetal", axis="Y", seg=32, bevel=0)
    lathe([(.100, .199), (.100, .207), (.092, .214), (.080, .212), (.079, .198)], (G[0], 0, G[2]), "BrushedMetal", axis="Y", seg=32, bevel=0)
    disc_decal("CadranPression", .0795, (G[0], -.1985, G[2]))
    for i in range(3): hexbolt((G[0] + .0, -.150, G[2]) if i < 0 else (G[0] + .103 * math.cos(math.radians(90 + 120 * i)), -.150, G[2] + .103 * math.sin(math.radians(90 + 120 * i))), r=.006, h=.008, washer=False)
    box((.052, .042, .040), (.655, -.150, -.135), "BrushedMetal", .005)                       # robinet d'isolement
    cyl(.014, .034, (.655, -.150, -.098), "BrushedMetal", seg=6, bevel=.002, segs=1)
    cyl(.009, .03, (.655, -.150, -.080), "BrushedMetal", seg=10, segs=1)
    cyl(.010, .024, (.655, -.180, -.135), "DarkMetal", axis="Y", seg=10, segs=1)
    box((.062, .010, .014), (.655, -.192, -.135), "RedPaint", .004, rot=(0, 25, 0), segs=1)
    wire([(.632, -.150, -.135), (.590, -.150, -.135), (.565, -.150, -.120), (.548, -.150, -.085), (.540, -.150, -.02), (.515, -.150, 0), (.49, -.150, 0)], .006, "Pipe", n=9)

    # Plaques
    box((.375, .010, .152), (0, -.136, .650), "DarkMetal", .003, segs=1)
    decal("PlaquePorte", (0, -.1425, .650), width=.362)
    for s in (-1, 1): screw((s * .405 * .362, -.144, .650), r=.0085)
    decal("PochoirAbri", (0, -.1335, -.650), width=.42)
    for s in (-1, 1):                                                                         # butées caoutchouc du battant, en bas
        t = 270 + s * 11; rbox(.735, t, .145, (.05, .04, .05), "DarkMetal", .005, segs=1); x, y, z = pol(.735, t, .175); cyl(.017, .03, (x, y, z), "Rubber", axis="Y", seg=14, bevel=.004, segs=1)

    # Seuil au sol
    extrude([(0, -1.2), (0, -1.095), (-.125, -1.095), (-.285, -1.180), (-.285, -1.2)], 1.12, "DarkMetal", bevel=.006)
    sl = math.degrees(math.atan2(.085, .16))
    for x in (-.40, -.20, 0, .20, .40): box((.15, .012, .006), (x, -.165, -1.115), "DarkMetal", .002, rot=(sl, 0, 0), segs=1); box((.15, .012, .006), (x, -.205, -1.136), "DarkMetal", .002, rot=(sl, 0, 0), segs=1); box((.15, .012, .006), (x, -.245, -1.157), "DarkMetal", .002, rot=(sl, 0, 0), segs=1)

    # Volant (groupe mobile)
    WY = -.345; g = "Wheel"
    torus(.380, .020, (0, WY, 0), "RedPaint", seg=56, n=10, group=g)
    lathe([(.030, .270), (.030, .305), (.072, .305), (.072, .350), (.055, .368), (.034, .372), (0, .372)], (0, 0, 0), "RedPaint", axis="Y", seg=24, bevel=.003, group=g)
    cyl(.026, .024, (0, -.383, 0), "BrushedMetal", axis="Y", seg=6, bevel=.003, segs=1, group=g)
    for i in range(5):
        a = 90 + 72 * i
        wire([pol(.055, a, .328), pol(.14, a, .330), pol(.30, a, .345), pol(.372, a, .345)], .0145, "RedPaint", n=10, group=g)
        rcyl(.340, .366, a, .345, .019, "RedPaint", seg=12, bevel=.005, group=g, segs=1)       # renfort à la jante
    finish("BlastDoor", pivots={"Wheel": (0, WY, 0)}, budget=26000)
    vue("BlastDoor", [((.5, -2.3, .35), (-.05, 0, 0)), ((-1.5, -1.1, .3), (-.75, 0, 0))], 30)


# ---------- Luminaire fluorescent ----------

def neon():
    begin()
    # Réflecteur en tôle pliée : caisson central + ailes, épaisseur réelle
    out = [(-.128, -.082), (-.128, -.066), (-.048, -.040), (-.048, 0), (.048, 0), (.048, -.040), (.128, -.066), (.128, -.082)]
    inn = [(.125, -.082), (.125, -.0685), (.046, -.0432), (-.046, -.0432), (-.125, -.0685), (-.125, -.082)]
    extrude(out + inn, 1.284, "PaintedMetal", bevel=0)
    # doublure réfléchissante (juste sous la tôle) et carter du ballast
    extrude([(-.121, -.071), (-.046, -.0445), (.046, -.0445), (.121, -.071), (.121, -.0725), (.046, -.046), (-.046, -.046), (-.121, -.0725)], 1.27, "BrushedMetal", bevel=0)
    extrude([(-.026, -.044), (-.020, -.064), (.020, -.064), (.026, -.044)], 1.10, "PaintedMetal", bevel=.003, segs=1)
    for x in (-.45, 0, .45): cyl(.007, .006, (x, 0, -.066), "BrushedMetal", seg=10, bevel=.0015, segs=1)
    for s in (-1, 1):                                                                         # joues d'extrémité
        prism([(s * .650, y, z) for y, z in ((-.132, -.090), (-.132, -.062), (-.052, -.036), (-.052, 0), (.052, 0), (.052, -.036), (.132, -.062), (.132, -.090))], (-s * .012, 0, 0), "PaintedMetal", .003, segs=1)
        for y in (-.085, .085): cyl(.005, .006, (s * .6385 , y, -.0785), "BrushedMetal", axis="X", seg=8, bevel=.001, segs=1)
        for y in (-.062, .062):                                                               # douilles bakélite
            box((.020, .036, .058), (s * .610, y, -.078), "Bakelite", .005, segs=1)
            cyl(.0195, .012, (s * .597, y, -.092), "Bakelite", axis="X", seg=16, bevel=.002, segs=1)
            cyl(.0165, .022, (s * .582, y, -.092), "BrushedMetal", axis="X", seg=16, bevel=.002, segs=1)
        cyl(.010, .030, (s * .50, 0, -.074), "Bakelite", seg=12, bevel=.002, segs=1)          # starters
    for y in (-.062, .062):
        cyl(.0155, 1.146, (0, y, -.092), "Neon", axis="X", seg=20, bevel=0, group="Tube")
    # Grille de protection en fil soudé
    w = .0021
    pr = [(-.1265, -.076), (-.1225, -.106), (-.116, -.122), (-.103, -.1315), (-.085, -.1340), (.085, -.1340), (.103, -.1315), (.116, -.122), (.1225, -.106), (.1265, -.076)]
    for i in range(9):
        x = -.60 + .15 * i; wire([(x, y, z) for y, z in pr], w, "BrushedMetal", n=5)
    for y, z in ((-.1235, -.103), (-.062, -.1365), (0, -.1365), (.062, -.1365), (.1235, -.103)):
        wire([(-.6385, y, z), (.6385, y, z)], w, "BrushedMetal", n=5)
    for s in (-1, 1): wire([(s * .637, y, z) for y, z in pr], w * 1.3, "BrushedMetal", n=5)   # cadres d'extrémité, contre les joues
    for x in (-.3, .3):                                                                       # attaches rapides de la grille
        for s in (-1, 1): box((.026, .007, .022), (x, s * .1295, -.080), "DarkMetal", .002, segs=1)
    for s in (-1, 1):                                                                         # joues : opercule défonçable et vis
        cyl(.015, .003, (s * .6505, 0, -.028), "PaintedMetal", axis="X", seg=16, bevel=.001, segs=1)
        for y in (-.105, .105): cyl(.0055, .004, (s * .6505, y, -.073), "BrushedMetal", axis="X", seg=8, bevel=.001, segs=1)
    finish("NeonFixture", budget=5000, size=(1.3, .30, .14))
    vue("NeonFixture", [((-.7, -.75, -.65), (-.12, 0, -.06)), ((-.95, -.35, -.30), (-.5, 0, -.07))])


# ---------- Tuyauterie modulaire ----------

HL = 1.25                                                                                    # demi-longueur du module
HANG = (-.625, .625)                                                                         # supports : pas régulier de 1,25 m une fois répété


def pipe_x(r, y, z, material, seg=20):
    return cyl(r, 2 * HL, (0, y, z), material, axis="X", seg=seg, bevel=0)


def flange(x, y, z, r, R, t, nb, material="Pipe", boltr=.0085, seg=24):
    """Paire de brides boulonnées avec joint."""
    for s in (-1, 1):
        cyl(R, t, (x + s * (t / 2 + .002), y, z), material, axis="X", seg=seg, bevel=.003, segs=1)
        a = [(r * 1.02, .0), (r * 1.28, .0), (r * 1.02, .035)]                                # collet conique soudé
        lathe([(r * 1.30, 0), (r * 1.22, .010), (r * 1.01, .034)], (x + s * (t + .002), y, z), material, axis="X", seg=seg, rot=(0, 0, 0 if s > 0 else 180))
    cyl(R * .93, .006, (x, y, z), "Rubber", axis="X", seg=seg, bevel=0)
    for i in range(nb):
        q = 2 * math.pi * (i + .5) / nb; k = (R + r * 1.22) / 2; yy, zz = y + k * math.cos(q), z + k * math.sin(q)
        for s in (-1, 1): cyl(boltr, .010, (x + s * (t + .006), yy, zz), "BrushedMetal", axis="X", seg=6, bevel=0)
        cyl(boltr * .55, 2 * t + .040, (x, yy, zz), "BrushedMetal", axis="X", seg=6, bevel=0)


def ubolt(x, y, z, r, zb, material="BrushedMetal", rad=.005):
    """Étrier en U passé sur le tuyau, serré sous le rail en zb."""
    R = r + rad * .8
    wire([(x, y - R, zb - .018), (x, y - R, z), *arc((y, z), R, 180, 0, 7, "YZ", x)[1:-1], (x, y + R, z), (x, y + R, zb - .018)], rad, material, n=6)
    for s in (-1, 1): cyl(rad * 2, .008, (x, y + s * R, zb - .005), material, seg=6, bevel=0)


def rod(x, y, z0, z1, ceil=True):
    """Tige filetée du plafond (z=0) au rail, avec platine, écrous et contre-écrous."""
    cyl(.0055, -z1, (x, y, z1 / 2), "BrushedMetal", seg=8, bevel=0)
    box((.075, .060, .008), (x, y, -.004), "DarkMetal", .002, segs=1)
    for dx in (-.026, .026): cyl(.007, .007, (x + dx, y, -.011), "BrushedMetal", seg=6, bevel=0)
    cyl(.0115, .012, (x, y, -.014), "BrushedMetal", seg=6, bevel=0)
    for z in z0: cyl(.0115, .010, (x, y, z), "BrushedMetal", seg=6, bevel=0)


def pipe_run():
    begin()
    A = (-.14, -.42, .05); B = (-.275, -.25, .065); C = (-.475, -.235, .08)                    # (y, z, rayon)
    # A : tuyau peint + vanne à volant
    pipe_x(A[2], A[0], A[1], "PaintedMetal", 18)
    vx = .22; y, z, r = A
    for s in (-1, 1):
        cyl(.080, .018, (vx + s * .098, y, z), "DarkMetal", axis="X", seg=20, bevel=.003, segs=1)
        cyl(.080, .018, (vx + s * .118, y, z), "DarkMetal", axis="X", seg=20, bevel=.003, segs=1)
        for i in range(6):
            q = math.pi * 2 * (i + .5) / 6
            cyl(.0075, .054, (vx + s * .108, y + .064 * math.cos(q), z + .064 * math.sin(q)), "BrushedMetal", axis="X", seg=6, bevel=0)
    lathe([(.052, -.092), (.056, -.06), (.068, -.03), (.071, 0), (.068, .03), (.056, .06), (.052, .092)], (vx, y, z), "DarkMetal", axis="X", seg=20)
    lathe([(.050, .02), (.050, .070), (.060, .072), (.060, .096), (.040, .100), (.024, .112), (.022, .140), (.012, .142), (.012, .150), (0, .150)], (vx, y, z), "DarkMetal", axis="Y", seg=18, bevel=.002)
    for i in range(4): hexbolt((vx + .0 + .048 * math.cos(math.pi / 4 + i * math.pi / 2), y - .096, z + .048 * math.sin(math.pi / 4 + i * math.pi / 2)), r=.007, h=.008, washer=False, material="BrushedMetal")
    cyl(.0075, .075, (vx, y - .172, z), "BrushedMetal", axis="Y", seg=10, bevel=0)
    wy = y - .185
    torus(.062, .0075, (vx, wy, z), "RedPaint", seg=24, n=9)
    cyl(.017, .020, (vx, wy, z), "RedPaint", axis="Y", seg=14, bevel=.003, segs=1)
    for i in range(4): wire([pol2 for pol2 in ((vx + .010 * math.cos(q), wy, z + .010 * math.sin(q)) if k == 0 else (vx + .060 * math.cos(q), wy, z + .060 * math.sin(q)) for q in (math.radians(45 + 90 * i),) for k in (0, 1))], .0052, "RedPaint", n=6)
    cyl(.009, .008, (vx, wy - .013, z), "BrushedMetal", axis="Y", seg=6, bevel=0)

    # B : tuyau acier à brides + manchon
    pipe_x(B[2], B[0], B[1], "Pipe", 22)
    flange(-.12, B[0], B[1], B[2], .108, .020, 8)
    lathe([(B[2], -.004), (B[2] + .005, .0), (B[2] + .005, .012), (B[2], .016)], (.93, B[0], B[1]), "Pipe", axis="X", seg=22)      # cordon de soudure
    lathe([(B[2], -.004), (B[2] + .005, .0), (B[2] + .005, .012), (B[2], .016)], (-.95, B[0], B[1]), "Pipe", axis="X", seg=22)
    wrap_decal("PochoirFleche", .33, B[0], B[1], B[2] + .0015, .32, 62)

    # C : tuyau calorifugé, toile légèrement irrégulière, feuillards
    n = 6; pas = 2 * HL / n; prof = []; r = C[2]
    for i in range(n):                                                                       # rayon identique aux deux bouts
        x0 = -HL + i * pas; b = .0018 * (1 if i % 2 else .4)
        prof += [(r - .004, x0)]
        prof += [(r + b, x0 + pas * .2), (r - .001 + b * .6, x0 + pas * .82)]
    prof.append((r - .004, HL))
    lathe(prof, (0, C[0], C[1]), "Paper", axis="X", seg=24)
    for s in (-1, 1): cyl(r + .0015, .010, (s * (HL - .005), C[0], C[1]), "BrushedMetal", axis="X", seg=24, bevel=0)   # demi-feuillard : complété par le module voisin
    for i in range(1, n):
        x = -HL + i * pas; cyl(r + .0015, .020, (x, C[0], C[1]), "BrushedMetal", axis="X", seg=24, bevel=.001, segs=1)
        q = math.radians(215); box((.026, .016, .010), (x, C[0] + (r + .004) * math.cos(q), C[1] + (r + .004) * math.sin(q)), "DarkMetal", .002, rot=(35 + 90, 0, 0), segs=1)   # agrafe

    # Supports : rail suspendu par tiges filetées pour B et C, console murale pour A
    zb = -.316
    for x in HANG:
        w, e, h = .021, .0035, .041                                                           # rail profilé en C, ouvert vers le bas
        prism([(x + dx, -.590, zb + dz) for dx, dz in ((-w, 0), (w, 0), (w, -h), (w - .011, -h), (w - .011, -h + e), (w - e, -h + e), (w - e, -e), (-w + e, -e), (-w + e, -h + e), (-w + .011, -h + e), (-w + .011, -h), (-w, -h))], (0, .425, 0), "DarkMetal", 0)
        for y in (-.577, -.179): rod(x, y, (zb + .006, zb - .045), zb - .058)
        ubolt(x, B[0], B[1], B[2], zb - .040); ubolt(x, C[0], C[1], C[2] + .003, zb - .040)
        # console murale
        y, z, r = A
        box((.075, .010, .150), (x, -.005, z), "DarkMetal", .003, segs=1)
        for dz in (-.055, .055): hexbolt((x + .0, -.010, z + dz), r=.010, h=.010, washer=True)
        box((.045, .125, .008), (x, -.070, z - r - .006), "DarkMetal", .002, segs=1)
        prism([(x - .004, -.006, z - r - .008), (x - .004, -.120, z - r - .008), (x - .004, -.006, z - r - .020)], (.008, 0, 0), "DarkMetal", 0)
        box((.045, .085, .008), (x, y - .025, z - r - .0055), "DarkMetal", .002, segs=1)
        ubolt(x, y, z, r, z - r - .010, rad=.0045)
    finish("PipeRun", budget=9000)
    vue("PipeRun", [((-1.2, -1.9, -1.35), (.0, -.2, -.28)), ((.35, -1.1, -.75), (.15, -.2, -.33))])


# ---------- Chemin de câbles modulaire ----------

def cable_tray():
    begin()
    y0, y1, zt = -.065, -.315, -.300                                                          # bords et dessus des barreaux
    # longerons pliés en C
    for y, s in ((y0, -1), (y1, 1)):
        slotted(y, s, zt - .032, zt + .045, zt + .010, zt + .026, 20, "PaintedMetal")
        for z in (zt + .0465, zt - .0335): box((2 * HL, .018, .003), (0, y + s * .009, z), "PaintedMetal", 0)
        box((2 * HL, .003, .009), (0, y + s * .0165, zt + .0405), "PaintedMetal", 0)           # retour du pli
    for i in range(10):                                                                       # barreaux en U renversé, au pas de 0,25 m
        x = -HL + .125 + .25 * i
        box((.034, .2475, .010), (x, (y0 + y1) / 2, zt - .005), "PaintedMetal", .002, segs=1)
        for d in (-.0155, .0155): box((.003, .2475, .016), (x + d, (y0 + y1) / 2, zt - .014), "PaintedMetal", 0)
    # éclisses boulonnées au milieu du module
    for y, s in ((y1, -1), (y0, 1)):
        box((.20, .005, .052), (0, y + s * .002, zt + .006), "DarkMetal", .0015, segs=1)
        for dx in (-.075, -.03, .03, .075): cyl(.008, .009, (dx, y + s * .008, zt + .006), "BrushedMetal", axis="Y", seg=6, bevel=0)
    # consoles murales
    for x in HANG:
        box((.070, .008, .230), (x, -.004, zt - .055), "DarkMetal", .002, segs=1)
        for dz in (.035, -.145): hexbolt((x, -.008, zt + dz), r=.011, h=.011)
        zc = zt - .035
        prism([(x - .022, -.004, zc), (x - .022, -.335, zc), (x - .022, -.335, zc - .006), (x - .022, -.004, zc - .006)], (.044, 0, 0), "DarkMetal", .0015, segs=1)
        prism([(x - .003, -.004, zc - .004), (x - .003, -.330, zc - .004), (x - .003, -.330, zc - .018), (x - .003, -.10, zc - .075), (x - .003, -.004, zc - .125)], (.006, 0, 0), "DarkMetal", .0015, segs=1)
        for y in (-.085, -.295): cyl(.008, .010, (x, y, zc - .010), "BrushedMetal", seg=6, bevel=0)
    # câbles : (y, rayon, matière, étage, ondulation) ; mêmes positions et tangentes aux deux bouts
    cab = [(-.094, .015, "Rubber", 0, .001), (-.130, .012, "Rubber", 0, .006), (-.166, .010, "RedPaint", 0, -.010), (-.203, .013, "Rubber", 0, .008),
           (-.243, .010, "DarkMetal", 0, -.011), (-.281, .015, "Rubber", 0, .003), (-.112, .009, "RedPaint", .025, .008), (-.224, .009, "Rubber", .021, -.012)]
    xs = [-HL, -HL + .03] + [-HL + .125 * i for i in range(1, 20)] + [HL - .03, HL]
    for k, (y, r, m, et, w) in enumerate(cab):                                               # flèche entre barreaux, serpentement nul aux coutures
        def pt(x): c = math.cos(math.pi * x / (2 * HL)) ** 2; return (x, y + w * c * math.sin(x * 4.2 + 1.7 * k), zt + r + et - (.002 if et else .0045) * (.5 + .5 * math.cos(8 * math.pi * (abs(x) if abs(x) < HL - .05 else HL))))
        wire([pt(x) for x in xs], r, m, n=10)
    # deux câbles suspendus sous les consoles : point bas (tangente horizontale) à chaque couture
    for y, r, m, zh, sag in ((-.316, .010, "Rubber", zt - .064, .055), (-.284, .007, "RedPaint", zt - .069, .030)):
        def fz(x): return zh - sag * (.5 + .5 * math.cos(2 * math.pi * x / 1.25)) ** .8
        wire([(x, y, fz(x if abs(x) < HL - .05 else HL)) for x in [-HL, -HL + .03] + [-HL + .0625 * i for i in range(1, 40)] + [HL - .03, HL]], r, m, n=9)
        for x in HANG: wire([(x - .010, y - r - .002, zt - .045), (x - .010, y - r - .002, zh - r * .5), (x - .010, y, zh - r - .002), (x - .010, y + r + .002, zh - r * .5), (x - .010, y + r + .002, zt - .045)], .0025, "BrushedMetal", n=5)
    # colliers de fixation sur barreaux
    for x in (-.875, -.125, .625):
        wire([(x, -.066, zt + .002), (x, -.070, zt + .036), (x, -.095, zt + .043), (x, -.115, zt + .050), (x, -.140, zt + .038), (x, -.226, zt + .048), (x, -.255, zt + .036), (x, -.300, zt + .034), (x, -.309, zt + .002)], .0028, "BrushedMetal", n=5)
    finish("CableTray", budget=9000)
    vue("CableTray", [((-1.1, -1.5, -1.2), (.0, -.15, -.30)), ((.2, -.75, -.05), (.45, -.17, -.30))])


for nom, fn in (("BlastDoor", blast_door), ("NeonFixture", neon), ("PipeRun", pipe_run), ("CableTray", cable_tray)):
    if want(nom): fn()
