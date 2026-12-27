"""Soldat : fantassin de garde des années 60 (casque à filet, lunettes, brelage de toile, sac), face vers -Y.

Méthode : les formes organiques sont des champs de distance (volumes fondus) évalués sur une grille numpy, plis de tissu
compris, puis convertis en maillage par OpenVDB et réduits. Poches, sangles et écussons sont plaqués dessus par lancer de rayon.
Le bras et la jambe gauches (x > 0) sont construits puis copiés à droite.
Les plis fins sont cuits dans la carte de relief depuis le maillage non réduit, puis tout passe par `np_rig` (squelette, atlas, export).
`--reprise` : repart de la dernière cuisson (réglage des couleurs en quelques secondes).
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import math
import bpy, bmesh
import numpy as np
import openvdb
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import tempfile
import np_lib as n, np_rig as r

ARTICULATIONS = dict(Hips=(0, .005, .97), Spine=(0, .01, 1.08), Chest=(0, .01, 1.22), Head=(0, .015, 1.505), UpperArm=(.213, 0, 1.44), Forearm=(.256, -.003, 1.16), Hand=(.2695, -.062, .925),
                     Thigh=(.10, 0, .93), Shin=(.116, 0, .50), Foot=(.1245, .018, .09), Toes=(.143, -.098, .03))
CACHE = os.path.join(tempfile.gettempdir(), "np_cuisson"); os.makedirs(CACHE, exist_ok=True)
DUR = 100            # numéro de pièce des petits objets sans version fine
FINS = {}            # numéro de pièce -> maillages fins, pour cuire le relief
# Surfaces : (couleur sRGB, rugosité, métal, grain)  ; grain : T toile, C cuir, P peinture, X peau, - lisse
SURF = {"Uniform": ((.24, .31, .40), .88, 0, "T"), "Trousers": ((.24, .31, .40), .90, 0, "T"), "Patch": ((.35, .75, 1), .80, 0, "T"), "Skin": ((.80, .61, .49), .52, 0, "X"), "Helmet": ((.31, .34, .24), .70, 0, "P"),
        "Boots": ((.23, .145, .10), .46, 0, "C"), "Belt": ((.34, .21, .125), .52, 0, "C"), "Webbing": ((.60, .54, .39), .90, 0, "T"), "Pack": ((.40, .39, .27), .92, 0, "T"), "Glove": ((.23, .23, .22), .62, 0, "C"),
        "Rubber": ((.10, .10, .10), .70, 0, "-"), "Hair": ((.17, .115, .075), .78, 0, "T"), "Paper": ((.88, .86, .82), .25, 0, "-"), "Iris": ((.30, .42, .50), .18, 0, "-"), "BrushedMetal": ((.62, .60, .55), .38, .9, "-"),
        "Radio": ((.27, .30, .21), .58, 0, "P"), "Lens": ((.16, .24, .25), .07, .25, "-")}
for _k, (_c, _r, _m, _) in SURF.items(): n.MATS[_k] = (tuple(float(v) for v in r.lin(_c)), _r, _m)
rad = math.radians
NOMS = list(SURF)


# ---------- Champs de distance ----------

def grille(lo, hi, pas):
    ax = [np.arange(a, b + pas, pas, dtype=np.float32) for a, b in zip(lo, hi)]
    return (np.meshgrid(*ax, indexing="ij"), np.array(lo, np.float32), pas)


def union(a, b, k=0.):
    if k <= 0: return np.minimum(a, b)
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b + (a - b) * h - k * h * (1 - h)


def inter(a, b, k=0.): return -union(-a, -b, k)
def sauf(a, b, k=0.): return -union(-a, b, k)


def ell(P, c, r, rot=None):
    """Ellipsoïde ; rot = Matrix 3x3 locale -> monde."""
    x, y, z = P[0] - c[0], P[1] - c[1], P[2] - c[2]
    if rot is not None:
        R = np.array(rot, np.float32); x, y, z = (x * R[0, i] + y * R[1, i] + z * R[2, i] for i in range(3))
    k0 = np.sqrt((x / r[0]) ** 2 + (y / r[1]) ** 2 + (z / r[2]) ** 2) + 1e-6
    k1 = np.sqrt((x / r[0] ** 2) ** 2 + (y / r[1] ** 2) ** 2 + (z / r[2] ** 2) ** 2) + 1e-6
    return k0 * (k0 - 1) / k1


def caps(P, a, b, ra, rb=None):
    """Capsule à rayon variable."""
    rb = ra if rb is None else rb
    d = [b[i] - a[i] for i in range(3)]; L = sum(v * v for v in d) + 1e-12
    t = np.clip(sum((P[i] - a[i]) * d[i] for i in range(3)) / L, 0, 1)
    return np.sqrt(sum((P[i] - a[i] - t * d[i]) ** 2 for i in range(3))) - (ra + (rb - ra) * t)


def chaine(P, pts, rs, k=.0):
    d = None
    for (a, b, ra, rb) in zip(pts, pts[1:], rs, rs[1:]):
        c = caps(P, a, b, ra, rb); d = c if d is None else union(d, c, k)
    return d


def courbe(z, zs, vs):
    """Interpolation cubique douce de vs(zs), zs croissants."""
    zs, vs = np.array(zs, float), np.array(vs, float); m = np.gradient(vs, zs)
    i = np.clip(np.searchsorted(zs, z) - 1, 0, len(zs) - 2); h = zs[i + 1] - zs[i]; t = np.clip((z - zs[i]) / h, 0, 1)
    return ((2 * t**3 - 3 * t**2 + 1) * vs[i] + (t**3 - 2 * t**2 + t) * h * m[i] + (-2 * t**3 + 3 * t**2) * vs[i + 1] + (t**3 - t**2) * h * m[i + 1]).astype(np.float32)


def membre(P, sec, rond=.012):
    """Volume défini par des sections horizontales (z, cx, cy, rx, ry_avant, ry_arrière, exposant), de bas en haut."""
    zg = P[2][0, 0, :].astype(float); s = np.array(sorted(sec)); f = [courbe(zg, s[:, 0], s[:, i])[None, None, :] for i in range(1, 7)]
    x, y = P[0] - f[0], P[1] - f[1]; e = f[5]
    q = (np.abs(x / f[2]) ** e + np.abs(y / np.where(y < 0, f[3], f[4])) ** e) ** (1 / e) + 1e-6
    r = np.sqrt(x * x + y * y); d = np.where(q > .15, r * (1 - 1 / q), -f[2])
    return inter(d, np.maximum(s[0, 0] - P[2], P[2] - s[-1, 0]), rond)


def plis(P, d, centre, liste, bande=.03, bruit=.0012, graine=0, force=1.7, ampleur=1.2):
    """Sculpte des plis dans le champ d. Un pli = ([(angle°, z), ...], hauteur, largeur) ; angle 0 = devant, + vers +X.
    centre(z) -> (cx, cy) de l'axe du membre."""
    m = np.abs(d) < bande; X, Y, Z = P[0][m], P[1][m], P[2][m]
    cx, cy = centre(Z); th = np.arctan2(X - cx, -(Y - cy)); R = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2); dep = np.zeros_like(X)
    for pts, amp, larg in liste:
        amp, larg = amp * force, larg * ampleur
        a0 = rad(pts[0][0]); u = ((th - a0 + math.pi) % (2 * math.pi) - math.pi) * R; best = np.full_like(X, 9.); prof = np.zeros_like(X)
        q = [((rad(a) - a0), z) for a, z in pts]; N = len(q) - 1
        for i in range(N):
            ax, az = q[i][0] * R, q[i][1]; bx, bz = q[i + 1][0] * R, q[i + 1][1]; dx, dz = bx - ax, bz - az; L = dx * dx + dz * dz + 1e-9
            t = np.clip(((u - ax) * dx + (Z - az) * dz) / L, 0, 1); ex, ez = u - ax - t * dx, Z - az - t * dz; s = np.sqrt(ex * ex + ez * ez)
            sg = np.sign(ex * dz - ez * dx); g = (i + t) / N; w = np.sqrt(np.clip(np.sin(np.pi * np.clip(g, .02, .98)), 0, 1)); sel = s < best
            v = np.exp(-(s / larg) ** 2) - .55 * np.exp(-((s * sg - 1.7 * larg) / (larg * .9)) ** 2)
            best = np.where(sel, s, best); prof = np.where(sel, v * w, prof)
        dep += amp * prof
    if bruit:
        g = np.random.default_rng(graine)
        for _ in range(7):
            k = g.normal(size=3) * 38; dep += bruit * np.sin(X * k[0] + Y * k[1] + Z * k[2] * .7 + g.uniform(0, 6.28)) * .6
    d = d.copy(); d[m] -= dep; return d


def plis_auto(graine, nb, angles, zs, pente=.03, long=(50, 110), amp=(.002, .004), larg=(.007, .011)):
    """Plis pseudo-aléatoires, en biais."""
    g = np.random.default_rng(graine); out = []
    for i in range(nb):
        a = g.uniform(*angles); z = zs[0] + (zs[1] - zs[0]) * (i + g.uniform(.2, .8)) / nb; l = g.uniform(*long) / 2; p = g.uniform(-pente, pente)
        out.append(([(a - l, z - p), (a, z + g.uniform(-.006, .006)), (a + l, z + p)], g.uniform(*amp), g.uniform(*larg)))
    return out


def maille(d, G, surface, tris, group="Main", lisse=2, fin=True):
    """Champ -> maillage réduit à `tris` triangles. Renvoie (objet, BVH du maillage fin)."""
    _, lo, pas = G; vg = openvdb.FloatGrid(pas * 4); vg.copyFromArray(np.clip(d, -pas * 4, pas * 4).astype(np.float32))
    pts, tri, quad = vg.convertToPolygons(isovalue=0.0, adaptivity=0.0); pts = np.asarray(pts, np.float32) * pas + lo
    me = bpy.data.meshes.new("t"); me.from_pydata(pts.tolist(), [], [list(map(int, f)) for f in quad] + [list(map(int, f)) for f in tri]); me.update()
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    if lisse:
        for _ in range(lisse): bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bm.calc_volume(signed=True) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bvh = BVHTree.FromBMesh(bm); nb = sum(len(f.verts) - 2 for f in bm.faces)
    o = n._add(bm, surface, (0, 0, 0), (0, 0, 0), group, 0, 1)
    if fin and nb > tris:
        h = bpy.data.objects.new("fin", o.data.copy()); h.data.shade_smooth(); bpy.context.scene.collection.objects.link(h); o["piece"] = len(FINS); FINS[len(FINS)] = [h]
    if nb > tris:
        m = o.modifiers.new("d", "DECIMATE"); m.ratio = tris / nb; m.use_collapse_triangulate = True; n._apply(o)
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.dissolve_degenerate(bm, dist=.0002, edges=bm.edges); bmesh.ops.triangulate(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
    return o, bvh


def deplacer(o, M):
    """Déplace une pièce et sa version fine."""
    n._apply(o); o.data.transform(M @ o.matrix_world); o.matrix_world = Matrix()
    for h in FINS.get(o.get("piece", DUR), []): h.data.transform(M)


def symetrie(objs, group):
    out = n.mirror_x(objs, group)
    for o, c in zip(objs, out):
        k = o.get("piece", DUR)
        if k in FINS:
            c["piece"] = k; h = bpy.data.objects.new("fin", FINS[k][0].data.copy()); h.data.transform(Matrix.Diagonal((-1, 1, 1, 1))); h.data.flip_normals(); bpy.context.scene.collection.objects.link(h); FINS[k].append(h)
    return out


def grouper(group, fn, *a):
    """Range dans `group` toutes les pièces créées par fn. « @Os » : pièce rigide portée par cet os."""
    k = len(n._parts); v = fn(*a)
    for o in n._parts[k:]: o["group"] = group
    return v


def bvh_de(*objs):
    bm = bmesh.new()
    for o in objs: n._apply(o); me = o.data.copy(); me.transform(o.matrix_world); bm.from_mesh(me); bpy.data.meshes.remove(me)
    b = BVHTree.FromBMesh(bm); bm.free(); return b


def pave(P, c, b, r_):
    """Boîte arrondie : centre c, demi-tailles b."""
    q = [np.abs(P[i] - c[i]) - (b[i] - r_) for i in range(3)]
    return np.sqrt(sum(np.maximum(v, 0) ** 2 for v in q)) + np.minimum(np.maximum(np.maximum(q[0], q[1]), q[2]), 0) - r_


# ---------- Pièces plaquées ----------

def plaque(bvhs, fn, nu, nv, ep, surface, group="Main", ferme=False, bord=.12, bombe=0., enfonce=.004, repli=None):
    """Pièce de tissu ou de cuir posée sur un volume. fn(u,v) -> (origine, direction du rayon). Bords biseautés et enfoncés."""
    eu, ev = (bord, bord) if not isinstance(bord, tuple) else bord; nu, nv = max(nu, 3), max(nv, 3)
    us = [i / nu for i in range(nu)] if ferme else [0, 0] + [eu + (1 - 2 * eu) * i / (nu - 2) for i in range(nu - 1)] + [1, 1]
    vs = [0, 0] + [ev + (1 - 2 * ev) * i / (nv - 2) for i in range(nv - 1)] + [1, 1]
    bm = bmesh.new(); g = []
    for i, u in enumerate(us):
        col = []
        for j, v in enumerate(vs):
            o, d = fn(u, v); o, d = Vector(o), Vector(d).normalized(); best = None
            for b in bvhs:
                h = b.ray_cast(o, d)
                if h[0] is not None and (best is None or h[3] < best): best = h[3]
            if best is None:
                pr = [b.find_nearest(o) for b in bvhs]; best = min(p[3] for p in pr)
            ext = j in (0, len(vs) - 1) or (not ferme and i in (0, len(us) - 1)); pre = j in (1, len(vs) - 2) or (not ferme and i in (1, len(us) - 2))
            e = -enfonce if ext else ep * .72 if pre else ep + bombe * (1 if ferme else math.sin(math.pi * u)) * math.sin(math.pi * v)
            if repli and not ext: e += repli(u, v)
            col.append(bm.verts.new(o + d * (best - e)))
        g.append(col)
    nU = len(us)
    for i in range(nU if ferme else nU - 1):
        for j in range(len(vs) - 1):
            q = (g[i][j], g[(i + 1) % nU][j], g[(i + 1) % nU][j + 1], g[i][j + 1])
            if len({tuple(round(c, 5) for c in v.co) for v in q}) >= 3: bm.faces.new(q)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.00005); bm.normal_update()
    o, d = fn(.5, .5); f = min(bm.faces, key=lambda f: (f.calc_center_median() - (Vector(o) + Vector(d).normalized() * .2)).length) if ferme else None
    s = sum(x.normal.dot(Vector(d).normalized()) * x.calc_area() for x in bm.faces) if not ferme else sum(x.normal.dot(x.calc_center_median() - Vector((sum(v.co.x for v in bm.verts) / len(bm.verts), sum(v.co.y for v in bm.verts) / len(bm.verts), x.calc_center_median().z))) * -1 for x in bm.faces)
    if s > 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return n._add(bm, surface, (0, 0, 0), (0, 0, 0), group, 0, 1)


def rect(cx, cz, w, h, recul=-.4, pointe=0., dos=False, biais=0.):
    """Rectangle face avant (ou dos) ; pointe = bas du rabat en V, biais = pente."""
    def fn(u, v):
        x = cx + (u - .5) * w; z = cz + (v - .5) * h - pointe * (1 - v) * (1 - abs(2 * u - 1)) + biais * (u - .5) * w
        return ((x, -recul if dos else recul, z), (0, -1 if dos else 1, 0))
    return fn


def anneau(centre, z0, z1, a0=0, r=.4, pente=lambda t: 0):
    """Bande horizontale autour d'un axe vertical."""
    def fn(u, v):
        t = 2 * math.pi * u + rad(a0); cx, cy = centre; z = z0 + (z1 - z0) * v + pente(t)
        return ((cx + r * math.sin(t), cy - r * math.cos(t), z), (-math.sin(t), math.cos(t), 0))
    return fn


def secteur(centre, a, z, w, h, r=.3, pointe=0.):
    """Rectangle plaqué de côté sur un volume : a = angle du centre (0 devant, 90 = +X)."""
    def fn(u, v):
        t = rad(a); lx = (u - .5) * w; ex = (math.cos(t), math.sin(t)); ray = (math.sin(t), -math.cos(t))
        return ((centre[0] + ray[0] * r + ex[0] * lx, centre[1] + ray[1] * r + ex[1] * lx, z + (v - .5) * h - pointe * (1 - v) * (1 - abs(2 * u - 1))), (-ray[0], -ray[1], 0))
    return fn


def pose(bvh, o, d):
    h = bvh.ray_cast(Vector(o), Vector(d).normalized()); return h[0], h[1]


def bouton(bvh, o, d, r=.0075, surface="BrushedMetal", group="Main", saillie=.004):
    p, no = pose(bvh, o, d)
    q = (-Vector(d).normalized()).to_track_quat("Z", "Y").to_euler()
    return n.lathe([(r, -.004), (r * .96, .0012 + saillie * .3), (0, .0030 + saillie * .3)], p - Vector(d).normalized() * saillie * .5, surface, seg=8, rot=[math.degrees(a) for a in q], group=group)


def ruban(pts, normales, larg, ep, surface, group="Main", ferme=False):
    """Sangle libre : section rectangulaire balayée le long de points."""
    bm = bmesh.new(); g = []; N = len(pts); pts = [Vector(p) for p in pts]
    for i, p in enumerate(pts):
        t = (pts[(i + 1) % N if ferme else min(i + 1, N - 1)] - pts[(i - 1) % N if ferme else max(i - 1, 0)]).normalized(); no = Vector(normales[i]).normalized(); s = t.cross(no).normalized(); no = s.cross(t)
        g.append([bm.verts.new(p + s * a * larg / 2 + no * b * ep / 2) for a, b in ((-1, -1), (-1, .6), (-.85, 1), (.85, 1), (1, .6), (1, -1))])
    for i in range(N if ferme else N - 1):
        for j in range(6): bm.faces.new((g[i][j], g[(i + 1) % N][j], g[(i + 1) % N][(j + 1) % 6], g[i][(j + 1) % 6]))
    if not ferme: bm.faces.new(g[0]); bm.faces.new(g[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return n._add(bm, surface, (0, 0, 0), (0, 0, 0), group, 0, 1)


def fil(pts, r, surface, group="Main"):
    """Lacet ou trait fin : prisme triangulaire."""
    bm = bmesh.new(); g = []; pts = [Vector(p) for p in pts]
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized(); a = t.cross(Vector((0, -1, 0))).normalized(); b = a.cross(t)
        g.append([bm.verts.new(p + (a * math.cos(k) + b * math.sin(k)) * r) for k in (math.pi / 2, math.pi * 7 / 6, math.pi * 11 / 6)])
    for a, b in zip(g, g[1:]):
        for j in range(3): bm.faces.new((a[j], b[j], b[(j + 1) % 3], a[(j + 1) % 3]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return n._add(bm, surface, (0, 0, 0), (0, 0, 0), group, 0, 1)


def sym(P): return [np.abs(P[0]), P[1], P[2]]


# ---------- Tête ----------

def champ_tete(P):
    """Crâne, visage, oreilles et cou (symétrique, sauf de très légères irrégularités)."""
    S = sym(P); X, Y, Z = S
    d = ell(S, (0, -.006, 1.706), (.0755, .0985, .086))                                            # crâne
    d = union(d, ell(S, (0, -.046, 1.632), (.060, .060, .070)), .03)                               # face
    d = union(d, caps(S, (.050, -.004, 1.606), (.014, -.084, 1.572), .0135, .0145), .024)          # mandibule
    d = union(d, ell(S, (0, -.094, 1.571), (.019, .0165, .015)), .014)                             # menton
    d = union(d, caps(S, (.043, -.079, 1.650), (.066, -.030, 1.662), .0095, .008), .018)           # pommettes
    d = union(d, caps(S, (.010, -.1035, 1.6935), (.046, -.0865, 1.697), .0085, .0075), .012)       # arcades
    d = sauf(d, ell(S, (.0325, -.1125, 1.6735), (.0175, .0165, .0115)), .012)                      # orbites
    d = sauf(d, ell(S, (.044, -.108, 1.612), (.013, .018, .026)), .022)                            # creux des joues
    # Paupières : coque autour du globe, fendue en amande.
    lid = ell(S, (.0320, -.0885, 1.6725), (.0146, .0140, .0136)); d = union(d, lid, .004)
    e = (X - .0322) / .0136; haut = 1.6726 + .0035 * np.sqrt(np.clip(1 - e * e, 0, 1)) - .0006 * e; bas = 1.6722 - .0032 * np.sqrt(np.clip(1 - e * e, 0, 1)) + .0006 * e
    fente = np.maximum(np.maximum(Z - haut, bas - Z), np.maximum(np.abs(X - .0322) - .0134, Y + .080)); d = sauf(d, fente, .0012)
    d = sauf(d, caps(S, (.022, -.1015, 1.6805), (.042, -.0955, 1.6815), .0012), .004)              # pli de la paupière
    # Nez.
    d = union(d, caps(S, (0, -.1015, 1.686), (0, -.1215, 1.6475), .0062, .0085), .010)
    d = union(d, ell(S, (0, -.1235, 1.6420), (.0098, .0105, .0088)), .006)
    d = union(d, ell(S, (.0118, -.1115, 1.6385), (.0062, .0105, .0068)), .005)
    d = sauf(d, ell(S, (.0062, -.1185, 1.6325), (.0032, .0052, .0036)), .003)
    d = sauf(d, caps(S, (.0205, -.108, 1.6365), (.0315, -.100, 1.606), .0014, .0010), .010)        # sillon naso-génien
    # Bouche.
    d = union(d, ell(S, (0, -.0835, 1.6075), (.029, .0275, .021)), .012)
    d = union(d, chaine(S, [(0, -.1085, 1.6115), (.007, -.1080, 1.6125), (.0235, -.0965, 1.6060)], [.0048, .0050, .0020]), .004)
    d = union(d, chaine(S, [(0, -.1075, 1.6000), (.010, -.1060, 1.6005), (.0225, -.0965, 1.6050)], [.0060, .0056, .0020]), .004)
    d = sauf(d, chaine(S, [(0, -.1140, 1.6058), (.012, -.1110, 1.6062), (.0255, -.0990, 1.6050)], [.0021, .0020, .0020]), .003)
    d = sauf(d, caps(S, (0, -.1155, 1.6270), (0, -.1165, 1.6170), .0022), .005)                    # philtrum
    d = sauf(d, caps(S, (0, -.1130, 1.5885), (.012, -.1080, 1.5890), .0026), .008)                 # sous la lèvre
    # Oreilles.
    R = Matrix.Rotation(rad(-22), 3, "Z") @ Matrix.Rotation(rad(-10), 3, "X")
    o = ell(S, (.0785, .010, 1.6610), (.0060, .0175, .0300), R)
    o = sauf(o, ell(S, (.0855, .0050, 1.6590), (.0080, .0095, .0150), R), .002)
    o = sauf(o, ell(S, (.0860, .0110, 1.6750), (.0055, .0085, .0080), R), .002)
    o = union(o, ell(S, (.0765, -.004, 1.6570), (.0045, .0040, .0060)), .003); d = union(d, o, .004)
    # Cou.
    c = caps(S, (0, .030, 1.475), (0, .012, 1.610), .0625, .0545)
    c = union(c, caps(S, (.052, .020, 1.630), (.014, -.026, 1.495), .0100, .0110), .018)
    c = union(c, ell(S, (0, -.0430, 1.5560), (.0085, .0100, .0120)), .010)
    c = union(c, ell(S, (0, -.024, 1.462), (.058, .046, .050)), .02)                                 # haut du sternum, dans l'encolure
    return union(d, c, .012)


def tete():
    G = grille((-.095, -.142, 1.434), (.095, .108, 1.800), .0016); P = G[0]; S = sym(P)
    d = champ_tete(P); d = np.maximum(d, 1.438 - P[2])
    # Le crâne sous le casque ne se voit pas : on l'arase.
    o, bvh = maille(np.maximum(d, P[2] - 1.740), G, "Skin", 2300, lisse=1)
    # Cheveux ras (nuque, tempes) et sourcils : coques fines sur la peau.
    zone = 1.632 - .022 * np.clip((P[1] - .02) / .06, 0, 1) - P[2]; av = .020 - P[1]
    zone = np.maximum(zone, av); patte = np.maximum(np.maximum(np.abs(P[1] + .011) - .0085, 1.664 - P[2] - .5 * (P[1] + .011)), P[2] - 1.72)
    oreille = ell(S, (.082, .009, 1.662), (.016, .022, .034))
    zone = np.maximum(union(zone, patte), -oreille); ch = np.maximum(np.maximum(d - .0022, zone), np.maximum(P[2] - 1.73, -(d + .004)))
    maille(ch, G, "Hair", 240, lisse=1, fin=False)
    sc = chaine(S, [(.0125, -.112, 1.6905), (.030, -.108, 1.6965), (.0475, -.092, 1.6925)], [.0042, .0040, .0022]); sc = np.minimum(sc, 9)
    vert = np.abs(P[2] - (1.6905 + .0055 * np.clip(np.sin((S[0] - .0125) / .035 * math.pi * .75), 0, 1))) - .0032 * np.clip(1.25 - (S[0] - .012) / .045, .4, 1)
    sourc = np.maximum(np.maximum(d - .0016, vert), np.maximum(np.maximum(.012 - S[0], S[0] - .048), np.maximum(P[1] + .06, -(d + .003))))
    maille(sourc, G, "Hair", 130, lisse=1, fin=False)
    for s in (-1, 1):
        n.sphere(.0126, (.0320 * s, -.0885, 1.6725), "Paper", seg=10, rings=6)
        n.lathe([(.0061, -.003), (.0058, .0006), (0, .0012)], (.0316 * s, -.1006, 1.6725), "Iris", axis="Y", seg=12)
        cil = [Vector(((.0322 + .0136 * e) * s, -.1015 + .0055 * e * e + .003 * max(0, e), 1.6731 + .0036 * math.sqrt(max(0, 1 - e * e)) - .0006 * e)) for e in (-.98, -.6, -.1, .4, .8, 1.02)]
        fil(cil, .0009, "Rubber")
    return bvh


def casque():
    """Casque modèle 51 : coque emboutie, visière, bourrelet, casque léger dessous, jugulaire."""
    def bord(t): return 1.6905 + .0165 * (.5 + .5 * math.cos(t)) ** 1.6 - .003 * math.sin(t) ** 2
    def coque(ep, prof, surface, seg=36, creux=False):
        bm = bmesh.new(); ran = []
        for h, k in prof:
            L = []
            for i in range(seg):
                t = 2 * math.pi * i / seg; zb = bord(t); ry = .143 if math.cos(t) > 0 else .134; ev = .0
                if h < .22: ev = (.22 - h) / .22 * (.0045 + .0085 * max(0, math.cos(t)) ** 2)
                z = zb + (1.8605 - ep - zb) * h; L.append(bm.verts.new((( .1185 - ep + ev) * k * math.sin(t), -.006 - (ry - ep + ev) * k * math.cos(t), z)))
            ran.append(L)
        for a, b in zip(ran, ran[1:]):
            for i in range(seg): bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
        s = bm.verts.new((0, -.006, 1.8605 - ep))
        for i in range(seg): bm.faces.new((ran[-1][i], ran[-1][(i + 1) % seg], s))
        bm.normal_update()
        if creux: bmesh.ops.reverse_faces(bm, faces=bm.faces)
        return n._add(bm, surface, (0, 0, 0), (0, 0, 0), "Main", 0, 1)
    pr = [(h, (1 - h ** 2.55) ** (1 / 2.35)) for h in (0, .04, .10, .18, .28, .40, .52, .64, .75, .85, .93, .98)]
    c = coque(0, pr, "Helmet"); coque(.0035, [(0, 1)] + [(h, (1 - h ** 2.55) ** (1 / 2.35)) for h in (.12, .3, .55, .8)], "Rubber", seg=20, creux=True)
    # Bande élastique.
    bm = bmesh.new(); L = []
    for h, e in ((.100, .0005), (.108, .0032), (.205, .0032), (.213, .0005)):
        k = (1 - h ** 2.55) ** (1 / 2.35); ev = max(0, .22 - h) / .22; R_ = []
        for i in range(28):
            t = 2 * math.pi * i / 28; x = ev * (.0045 + .0085 * max(0, math.cos(t)) ** 2) + e; zb = bord(t); R_.append(bm.verts.new(((.1185 + x) * k * math.sin(t), -.006 - ((.143 if math.cos(t) > 0 else .134) + x) * k * math.cos(t), zb + (1.8605 - zb) * h)))
        L.append(R_)
    for a, b in zip(L, L[1:]):
        for i in range(28): bm.faces.new((a[i], a[(i + 1) % 28], b[(i + 1) % 28], b[i]))
    n._add(bm, "Belt", (0, 0, 0), (0, 0, 0), "Main", 0, 1)
    # Bourrelet du bord.
    pts = [((.1185 + .0040) * math.sin(t), -.006 - ((.143 if math.cos(t) > 0 else .134) + .0045 + .0085 * max(0, math.cos(t)) ** 2) * math.cos(t), bord(t)) for t in (2 * math.pi * i / 16 for i in range(16))]
    n.tube(pts, .0026, "Helmet", seg=6, res=2, cyclic=True)
    return bvh_de(c)


def lunettes(b):
    """Lunettes de protection relevées sur le casque, tenues par un élastique."""
    G = grille((-.080, -.190, 1.725), (.080, -.105, 1.812), .0016); P = G[0]; S = sym(P); zc = 1.7690
    Y = P[1] - 4.3 * P[0] ** 2 - .42 * (P[2] - zc); Q = [S[0], Y, P[2]]
    d = pave(Q, (0, -.153, zc), (.069, .0125, .0265), .011); d = sauf(d, ell(Q, (0, -.153, zc - .030), (.017, .03, .014)), .006)     # échancrure du nez
    trou = pave(Q, (.0355, -.170, zc + .0005), (.0262, .0125, .0185), .0095); d = sauf(d, trou, .002)
    maille(d, G, "Rubber", 540, lisse=1)
    maille(pave(Q, (.0355, -.1590, zc + .0005), (.0270, .0032, .0193), .003), G, "Lens", 200, lisse=1, fin=False)
    pts, nos = [], []
    for i in range(26):
        t = 2 * math.pi * i / 26; d_ = Vector((math.sin(t), -math.cos(t), 0)); z = 1.757 + .010 * math.cos(t); h, no = pose(b, Vector((0, -.006, z)) + d_ * .4, -d_); pts.append(h + d_ * .0022); nos.append(no if no.dot(d_) > 0 else -no)
    ruban(pts, nos, .021, .0034, "Rubber", ferme=True)


def jugulaire(bvh):
    """Jugulaire : du bord du casque, devant l'oreille, sous le menton."""
    pts, nos = [], []
    for i in range(19):
        a = -118 + 236 * i / 18; t = rad(a); d = Vector((-math.sin(t), 0, math.cos(t))); av = math.cos(t * .76)
        c = Vector((0, -.016 - .062 * max(0, av) ** 1.3, 1.640)); h, no = pose(bvh, c - d * .2, d)
        pts.append(h - d * .0022); nos.append(-d)
    for k, s in ((0, -1), (-1, 1)):
        h = Vector((.1115 * s, -.022, 1.692)); m = Vector((.097 * s, -.020, 1.676)); no = Vector((s, 0, -.3))
        pts = [h, m] + pts[1:] if k == 0 else pts[:-1] + [m, h]; nos = [no, no] + nos[1:] if k == 0 else nos[:-1] + [no, no]
    ruban(pts, nos, .0150, .0026, "Belt")
    for i, s in ((5, "BrushedMetal"),):
        p = pts[i]; q = Vector(nos[i]).to_track_quat("Z", "Y").to_euler(); t = (pts[i + 1] - pts[i - 1]).normalized()
        q = Matrix((t, Vector(nos[i]).cross(t).normalized(), (t.cross(Vector(nos[i]).cross(t))).normalized())).transposed().to_euler()
        n.box((.016, .021, .003), p + Vector(nos[i]).normalized() * .0015, s, .001, rot=[math.degrees(a) for a in q], segs=1)
    for s in (-1, 1): n.cyl(.0055, .006, (.1165 * s, -.022, 1.697), "Helmet", axis="X", seg=10, bevel=.0015, segs=1)


# ---------- Buste ----------

TORSE = [  # z, cx, cy, demi-largeur, avant, arrière, exposant
    (.893, 0, 0, .193, .157, .151, 2.45), (.935, 0, 0, .188, .150, .144, 2.45), (.985, 0, 0, .171, .129, .121, 2.35), (1.022, 0, 0, .160, .118, .107, 2.35),
    (1.060, 0, 0, .169, .130, .115, 2.35), (1.120, 0, 0, .170, .129, .114, 2.4), (1.200, 0, 0, .175, .131, .118, 2.45), (1.290, 0, 0, .184, .134, .126, 2.5),
    (1.360, 0, 0, .191, .131, .130, 2.5), (1.420, 0, 0, .200, .118, .127, 2.4), (1.470, 0, .004, .212, .100, .114, 2.3), (1.530, 0, .010, .221, .080, .094, 2.2), (1.580, 0, .014, .221, .070, .085, 2.2)]


def torse():
    G = grille((-.229, -.185, .880), (.229, .165, 1.585), .0030); P = G[0]; X, Y, Z = P; S = sym(P)
    d = membre(P, TORSE, .01)
    haut = 1.552 - .044 * (S[0] / .20) ** 1.7 - .9 * np.clip(np.abs(Y - .006) - .025, 0, 1) ** 1.5   # ligne d'épaules
    d = inter(d, Z - haut, .024)
    d = union(d, ell(S, (.078, -.088, 1.345), (.072, .040, .070)), .045)                            # pectoraux
    d = union(d, ell(S, (.085, .085, 1.385), (.080, .042, .095)), .06)                              # omoplates
    d = sauf(d, caps(P, (0, .160, 1.06), (0, .152, 1.40), .012), .05)                               # gouttière du dos
    li = []
    # Blousant au-dessus et au-dessous du ceinturon : fronces verticales.
    g = np.random.default_rng(4)
    for i in range(26):
        a = i * 360 / 26 + g.uniform(-5, 5); h = g.uniform(.035, .085); li.append(([(a, 1.046), (a + g.uniform(-3, 3), 1.05 + h * .6), (a + g.uniform(-6, 6), 1.05 + h)], g.uniform(.002, .0042), g.uniform(.006, .010)))
    for i in range(20):
        a = i * 18 + g.uniform(-4, 4); li.append(([(a, 1.004), (a + g.uniform(-2, 2), .96), (a + g.uniform(-4, 4), .915)], g.uniform(.0016, .0034), g.uniform(.006, .010)))
    for s in (-1, 1):
        li += [([(s * 74, 1.375), (s * 52, 1.345), (s * 34, 1.305)], .0045, .011), ([(s * 80, 1.335), (s * 62, 1.290), (s * 50, 1.235)], .0045, .011),
               ([(s * 88, 1.27), (s * 74, 1.215), (s * 58, 1.175)], .0040, .010), ([(s * 98, 1.22), (s * 88, 1.165), (s * 70, 1.13)], .0038, .010),
               ([(s * 104, 1.375), (s * 128, 1.340), (s * 146, 1.285)], .0045, .012), ([(s * 100, 1.31), (s * 122, 1.265), (s * 140, 1.20)], .0042, .012),
               ([(s * 96, 1.17), (s * 118, 1.14), (s * 150, 1.125)], .0040, .011), ([(s * 60, 1.115), (s * 95, 1.100), (s * 130, 1.105)], .0042, .010),
               ([(s * 20, 1.455), (s * 40, 1.440), (s * 62, 1.440)], .0030, .011)]
    li += [([(150, 1.45), (180, 1.435), (212, 1.452)], .0035, .012), ([(158, 1.18), (190, 1.165), (214, 1.185)], .0030, .010)]
    d = plis(P, d, lambda z: (0 * z, 0 * z), li, bruit=.0016, graine=2)
    # Jupe creusée par-dessous pour que le bas se lise comme un ourlet de tissu.
    d = sauf(d, np.maximum(membre(P, [(z, 0, 0, w - .009, a - .009, b - .009, e) for z, _, _, w, a, b, e in TORSE[:3]], .002), Z - .915), 0)
    # Encolure ouverte en V.
    d = sauf(d, ell(P, (0, .010, 1.560), (.066, .068, .050)), .008)
    v = np.maximum(np.maximum(np.abs(X) - .50 * (Z - 1.466), Y), -.2 - Y); d = sauf(d, v, .006)
    return maille(d, G, "Uniform", 2700)


def col(bvh):
    """Col chemise rabattu : pied de col, pli haut, tombant posé sur les épaules, pointes devant."""
    def lisser(K, s):
        ks = [k[0] for k in K]; return Vector([float(courbe(np.array([s]), ks, [k[i] for k in K])[0]) for i in (1, 2, 3)])
    T = [(-.35, -.062, .046, 1.570), (0, 0, .080, 1.573), (.35, .062, .046, 1.570), (.65, .066, -.008, 1.560), (.85, .050, -.044, 1.543), (1, .025, -.068, 1.522)]
    B = [(-.35, -.080, .064, 1.528), (0, 0, .104, 1.530), (.35, .080, .064, 1.528), (.65, .094, -.006, 1.522), (.85, .084, -.056, 1.500), (1, .056, -.098, 1.470)]
    bm = bmesh.new(); g = []; N = 13
    for i in range(-N, N + 1):
        s = abs(i) / N; t, b = lisser(T, s), lisser(B, s); q, no, _, _ = bvh.find_nearest(b); b = q + no * .0050; ext = Vector((t.x, t.y - .012, 0)).normalized()
        m = (t + b) / 2 + (ext + Vector((0, 0, .5))) * .0055
        L = [t - ext * .010 + Vector((0, 0, -.050)), t - ext * .0045 + Vector((0, 0, -.004)), t + Vector((0, 0, .0005)), t + ext * .0050 + Vector((0, 0, -.003)), m, b, b - no * .0036, m - (ext + Vector((0, 0, .5))) * .0045]
        g.append([bm.verts.new(v if i >= 0 else Vector((-v.x, v.y, v.z))) for v in L])
    for a, b in zip(g, g[1:]):
        for j in range(len(a)): bm.faces.new((a[j], b[j], b[(j + 1) % len(a)], a[(j + 1) % len(a)]))
    bm.faces.new(g[0]); bm.faces.new(g[-1][::-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return n._add(bm, "Uniform", (0, 0, 0), (0, 0, 0), "Main", 0, 1)


def equipement(b):
    """Poches, boutonnage, épaulettes, ceinturon, étui, cartouchières, bidon, baudrier."""
    # Patte de boutonnage.
    plaque([b], rect(0, 1.246, .036, .412), 3, 11, .0030, "Uniform", bord=(.12, .02))
    plaque([b], rect(0, .953, .036, .090), 3, 4, .0030, "Uniform", bord=(.12, .05))
    for z in (1.440, 1.370, 1.300, 1.225, 1.150, 1.080): bouton(b, (0, -.4, z), (0, 1, 0), .0065, saillie=.0055)
    # Poches de poitrine à soufflet + rabat en pointe.
    for s in (-1, 1):
        plaque([b], rect(.093 * s, 1.300, .108, .125), 6, 6, .0060, "Uniform", bombe=.006, bord=.09)
        plaque([b], rect(.093 * s, 1.300, .020, .112), 2, 4, .0135, "Uniform", bord=(.3, .1), enfonce=-.002)
        plaque([b], rect(.093 * s, 1.353, .116, .036, pointe=.014), 8, 3, .0150, "Uniform", bord=(.06, .14))
        bouton(b, (.093 * s, -.4, 1.338), (0, 1, 0), .0065, saillie=.0185)
        # Épaulettes, posées par-dessus, vers le col.
        def ep(u, v, s=s): return ((s * (.092 + .096 * u), .004 + (v - .5) * (.040 + .012 * u), 1.75), (0, 0, -1))
        plaque([b], ep, 7, 3, .0052, "Uniform", bord=(.08, .14), repli=(lambda u, v: .0085 * math.exp(-((u - .34) / .30) ** 4)) if s > 0 else None); bouton(b, (.106 * s, .004, 1.75), (0, 0, -1), .0065, saillie=.0065 + .0085 * (s > 0))
        # Poches basses de la jupe (rabat seul).
        plaque([b], rect(.112 * s, .965, .100, .034, pointe=.004), 6, 2, .0045, "Uniform", bord=(.07, .16))
    # Insigne de poitrine (couleur d'équipe), au-dessus de la poche gauche.
    plaque([b], rect(.0475, 1.412, .058, .034), 4, 3, .0032, "Uniform", bord=(.05, .10))
    plaque([b], rect(.0475, 1.412, .051, .027), 4, 3, .0055, "Patch", bord=(.05, .13))
    # Empiècement du dos.
    plaque([b], rect(0, 1.445, .300, .052, dos=True, pointe=.018), 12, 3, .0028, "Uniform", bord=(.03, .10))
    # Ceinturon.
    zc = 1.0235
    plaque([b], anneau((0, 0), zc - .0235, zc + .0235), 32, 3, .0060, "Webbing", ferme=True, bord=.10)
    y = pose(b, (0, -.4, zc), (0, 1, 0))[0].y
    n.box((.060, .008, .054), (0, y - .0080, zc), "BrushedMetal", .0025, segs=1)
    n.box((.040, .004, .034), (0, y - .0125, zc), "Belt", .0015, segs=1); n.box((.007, .005, .040), (.004, y - .0140, zc), "BrushedMetal", .0015, segs=1)
    for x in (.050, -.050): plaque([b], rect(x, zc, .013, .054), 2, 2, .0085, "Webbing", bord=(.25, .06))
    # Cartouchières.
    for x, a in ((.096, 17), (-.092, -17)):
        p = pose(b, (x, -.4, zc), (0, 1, 0))[0]; c = Vector((x, p.y - .018, zc - .010)); R = Matrix.Rotation(rad(a), 3, "Z")
        def loc(v): return c + R @ Vector(v)
        n.box((.074, .042, .088), loc((0, 0, 0)), "Webbing", .008, rot=(0, 0, a), segs=1); n.box((.080, .048, .034), loc((0, -.0005, .032)), "Webbing", .008, rot=(0, 0, a), segs=1)
        n.box((.017, .0035, .040), loc((0, -.0255, .008)), "Webbing", .0012, rot=(0, 0, a), segs=1)
        n.cyl(.0052, .005, loc((0, -.0280, -.002)), "BrushedMetal", axis="Y", seg=8, bevel=.0012, rot=(0, 0, a), segs=1)
    # Étui de pistolet à droite (x < 0) : corps fuselé, rabat, crosse, passant.
    c = Vector((-.196, -.012, zc)); prof = [(.034, .026), (.040, -.020), (.034, -.060), (.022, -.125), (.006, -.150), (-.012, -.146), (-.026, -.110), (-.040, -.045), (-.044, .000), (-.040, .030), (-.010, .042)]
    n.extrude(prof, .034, "Belt", bevel=.006, segs=1, loc=c + Vector((0, 0, -.004)), rot=(0, 3, 0))
    n.extrude([(.038, .034), (.043, -.012), (.030, -.040), (-.006, -.052), (-.038, -.034), (-.047, .002), (-.043, .036), (-.010, .049)], .042, "Belt", bevel=.007, segs=1, loc=c + Vector((-.001, 0, -.002)), rot=(0, 3, 0))
    n.box((.004, .018, .040), c + Vector((-.0215, -.004, -.048)), "Belt", .0015, rot=(0, 3, 0), segs=1); n.cyl(.0052, .005, c + Vector((-.0225, -.004, -.040)), "BrushedMetal", axis="X", seg=8, bevel=.0012, segs=1)
    # Bidon dans sa housse, au dos à gauche ; pochette à droite.
    p = pose(b, (.092, .4, zc), (0, -1, 0))[0]
    d = n.box((.108, .054, .150), (.094, p.y + .022, zc - .046), "Webbing", .020, rot=(0, 0, 14), segs=2)
    n.taper(d, lambda v: Vector((v.x, v.y - .35 * (v.x - .094) ** 2 / .054, v.z)))
    n.cyl(.019, .030, (.094, p.y + .022, zc + .036), "Webbing", seg=12, bevel=0); n.cyl(.021, .017, (.094, p.y + .022, zc + .055), "Rubber", seg=12, bevel=.003, segs=1)
    n.box((.024, .0035, .135), (.094 + .0068, p.y + .0495, zc - .036), "Webbing", .0012, rot=(0, 0, 14), segs=1); n.cyl(.005, .005, (.0945 + .0068, p.y + .0510, zc - .010), "BrushedMetal", axis="Y", seg=8, bevel=.001, rot=(0, 0, 14), segs=1)
    p = pose(b, (-.080, .4, zc), (0, -1, 0))[0]
    n.box((.092, .040, .074), (-.080, p.y + .014, zc - .006), "Webbing", .008, rot=(0, 0, -12), segs=1); n.box((.097, .045, .034), (-.080, p.y + .014, zc + .018), "Webbing", .008, rot=(0, 0, -12), segs=1)
    n.cyl(.0052, .005, (-.080 - .0045, p.y + .0365, zc + .010), "BrushedMetal", axis="Y", seg=8, bevel=.0012, rot=(0, 0, -12), segs=1)


def brelage(b):
    """Brelage de toile en H : deux bretelles du ceinturon avant au ceinturon arrière, par-dessus les poches et les épaules."""
    out = []
    for s in (-1, 1):
        N = 30; pts, nos = [], []
        for i in range(N):
            a = rad(-148 + 296 * i / (N - 1)); av = -math.sin(a); h = math.cos(a)          # de la taille avant, par l'épaule, à la taille arrière
            z = 1.27 + .33 * h if h > 0 else 1.27 + .27 * h; x = s * float(np.interp(z, [1.04, 1.25, 1.45, 1.6], [.090, .096, .104, .108] if a < 0 else [.045, .070, .100, .108]))
            d = Vector((0, math.sin(a), math.cos(a) * .8 if h > 0 else math.cos(a) * .25)).normalized(); c = Vector((x, 0, z - d.z * .2)); o = c + d * .6; p = pose(b, o, -d)[0]; pts.append(p if p else c + d * .12); nos.append(d)
        for _ in range(5): pts = [pts[0]] + [max((q, (pts[i] + pts[i + 2]) / 2), key=lambda v: (v - Vector((v.x, 0, 1.27))).length) for i, q in enumerate(pts[1:-1])] + [pts[-1]]
        lat = []
        for p, d in zip(pts, nos): no = b.find_nearest(p)[1]; lat.append(max(-.5, min(.5, no.x / max(.4, abs(no.dot(d)))))) 
        for _ in range(4): lat = [lat[0]] + [(lat[i] + 2 * lat[i + 1] + lat[i + 2]) / 4 for i in range(N - 2)] + [lat[-1]]
        nos = [(d + Vector((v, 0, 0))).normalized() for d, v in zip(nos, lat)]
        out.append(ruban([p + d * .0040 for p, d in zip(pts, nos)], nos, .037, .0046, "Webbing"))
        for i, w, e in ((5, .046, .006), (N - 6, .046, .006)):                             # boucles de réglage
            t = (pts[i + 1] - pts[i - 1]).normalized(); no = nos[i]; q = Matrix((t.cross(no).normalized(), t, (t.cross(no)).cross(t).normalized())).transposed()
            if q.determinant() < 0: q = Matrix((-t.cross(no).normalized(), t, (t.cross(no)).cross(t).normalized())).transposed()
            n.box((w, .020, e), pts[i] + no * .0075, "BrushedMetal", .0015, rot=[math.degrees(v) for v in q.to_euler()], segs=1)
    y = pose(b, (0, .6, 1.17), (0, -1, 0))[0].y; return bvh_de(*out)


def lampe(b):
    """Lampe coudée accrochée à la bretelle droite."""
    x, z = -.098, 1.318; y = pose(b, (x, -.6, z), (0, 1, 0))[0].y - .019; M = "Radio"
    n.lathe([(0, -.052), (.0150, -.052), (.0172, -.049), (.0172, -.034), (.0160, -.032), (.0160, .034), (.0175, .037), (.0175, .052), (.0150, .060), (0, .061)], (x, y, z), M, seg=14)
    n.lathe([(0, -.010), (.0165, -.010), (.0205, .010), (.0215, .022), (.0190, .0235), (.0175, .0195), (0, .0195)], (x, y - .004, z + .047), M, axis="Y", seg=14); n.cyl(.0174, .003, (x, y - .0225, z + .047), "Lens", axis="Y", seg=14, bevel=0)
    n.box((.010, .006, .020), (x, y - .0165, z + .008), "Rubber", .002, segs=1); n.box((.012, .010, .070), (x, y + .0165, z + .004), "BrushedMetal", .002, segs=1)


def poste_radio(b):
    """Petit poste portatif sur la bretelle gauche, antenne souple."""
    x, z = .101, 1.300; y = pose(b, (x, -.6, z), (0, 1, 0))[0].y - .019; M = "Radio"
    n.box((.054, .036, .118), (x, y, z), M, .006, segs=2); n.box((.058, .040, .012), (x, y, z + .036), "Webbing", .002, segs=1); n.box((.058, .040, .012), (x, y, z - .036), "Webbing", .002, segs=1)
    for i in range(5): n.box((.032, .003, .0035), (x, y - .0185, z + .022 - i * .0085), "Rubber", .0008, segs=1)
    n.cyl(.0075, .012, (x - .015, y, z + .064), "Rubber", seg=10, bevel=.002, segs=1); n.cyl(.0060, .010, (x, y + .004, z + .063), "BrushedMetal", seg=8, bevel=.0015, segs=1)
    n.cyl(.0062, .026, (x + .017, y, z + .070), "Rubber", seg=10, bevel=.001, segs=1); n.cyl(.0032, .100, (x + .017, y, z + .130), "Rubber", seg=6, bevel=0, r2=.0024); n.sphere(.0042, (x + .017, y, z + .181), "Rubber", seg=8, rings=5)


def sac(b):
    """Sac de toile à rabat et couverture roulée."""
    y0 = pose(b, (0, .6, 1.30), (0, -1, 0))[0].y - .006; G = grille((-.175, y0 - .012, 1.080), (.175, y0 + .165, 1.545), .0034); P = G[0]; S = sym(P); X, Y, Z = P
    c = (0, y0 + .055, 1.262); d = pave(P, c, (.128, .055, .128), .030); d = union(d, ell(P, (0, y0 + .070, 1.240), (.125, .060, .115)), .03)
    d = union(d, pave(S, (.138, y0 + .050, 1.215), (.024, .038, .070), .014), .008)                                              # poches de côté
    rab = pave(P, (0, y0 + .057, 1.330), (.134, .067, .066), .026); rab = np.maximum(rab, 1.284 - Z - .018 * np.cos(np.clip(X / .134, -1, 1) * math.pi / 2)); d = union(d, rab, .002)
    li = plis_auto(12, 9, (110, 250), (1.15, 1.28), .02, (30, 80), (.0015, .0030), (.007, .011)) + plis_auto(13, 4, (120, 240), (1.30, 1.37), .012, (40, 90), (.0012, .0022), (.007, .010))
    d = plis(P, d, lambda z: (0 * z, 0 * z + y0 + .02), li, bruit=.0012, graine=21); maille(d, G, "Pack", 950)
    r_ = np.sqrt((Y - y0 - .062) ** 2 + (Z - 1.452) ** 2); a = np.arctan2(Z - 1.452, Y - y0 - .062); ray = .0555 + .0030 * np.sin(X * 95 + a) + .0022 * np.sin(X * 41 + 2)                      # couverture : boudin bosselé, bouts en spirale
    for u in (-.085, .085): ray = ray - .0065 * np.exp(-((X - u) / .012) ** 2)
    rou = inter(r_ - ray, np.abs(X) - .158, .014); rou = np.where(np.abs(X) > .140, rou + .0022 * np.sin((r_ * 2 * math.pi / .012) - a), rou); maille(rou * .8, G, "Webbing", 520)
    for u in (-.085, .085):
        pts = [Vector((u, y0 + .062 + .0535 * math.sin(t), 1.452 + .0535 * math.cos(t))) for t in (2 * math.pi * i / 14 for i in range(14))]; ruban(pts, [p - Vector((u, y0 + .062, 1.452)) for p in pts], .019, .004, "Belt", ferme=True)
        q = [n._parts[-3]]; y1 = y0 + .128; pts = [Vector((u, y0 + .110, 1.400)), Vector((u, y1 - .004, 1.375)), Vector((u, y1, 1.330)), Vector((u, y1 + .0035, 1.285)), Vector((u, y1 + .0045, 1.235)), Vector((u, y1 + .001, 1.190))]
        ruban(pts, [Vector((0, 1, .6)), Vector((0, 1, .3)), Vector((0, 1, 0)), Vector((0, 1, 0)), Vector((0, 1, 0)), Vector((0, 1, -.1))], .021, .0045, "Belt"); n.box((.030, .005, .024), (u, y1 + .0075, 1.262), "BrushedMetal", .0015, segs=1)


def bassin():
    G = grille((-.20, -.15, .79), (.20, .15, 1.0), .006); P = G[0]; S = sym(P)
    d = membre(P, [(.785, 0, .006, .030, .040, .050, 2.1), (.820, 0, .004, .070, .068, .076, 2.1), (.870, 0, .002, .120, .092, .100, 2.2), (.910, 0, 0, .165, .108, .110, 2.4), (.990, 0, 0, .160, .108, .100, 2.4)], .02)
    maille(d, G, "Trousers", 220)


# ---------- Bras gauche ----------

BRAS = [(.915, .270, -.066, .0370, .040, .040, 2), (.945, .269, -.056, .0400, .043, .043, 2), (1.000, .267, -.040, .0425, .046, .046, 2), (1.080, .262, -.018, .0460, .050, .049, 2),
        (1.150, .256, -.002, .0465, .051, .052, 2), (1.220, .249, .003, .0480, .055, .055, 2), (1.310, .237, .003, .0505, .061, .060, 2), (1.390, .223, .001, .0540, .065, .065, 2), (1.450, .209, 0, .0540, .063, .063, 2), (1.53, .190, 0, .05, .06, .06, 2)]


def axe(sec):
    s = np.array(sorted(sec)); return lambda z: (np.interp(z, s[:, 0], s[:, 1]).astype(np.float32), np.interp(z, s[:, 0], s[:, 2]).astype(np.float32))


def bras():
    out = []; gr = "LeftArm"; G = grille((.14, -.125, .890), (.312, .085, 1.530), .0028); P = G[0]
    d = membre(P, BRAS, .008); d = np.maximum(d, P[2] - 1.45)
    d = union(d, ell(P, (.150, 0, 1.45), (.111, .0640, .0590)), .008)                                       # tête d'épaule, ronde autour de X
    li = [([(-70, 1.165), (-15, 1.150), (45, 1.172)], .0050, .008), ([(-55, 1.140), (0, 1.128), (60, 1.142)], .0052, .008), ([(-40, 1.195), (15, 1.184), (75, 1.210)], .0042, .008),
          ([(-30, 1.105), (20, 1.098), (80, 1.082)], .0040, .008), ([(35, 1.170), (80, 1.195), (130, 1.205)], .0036, .009), ([(50, 1.135), (100, 1.120), (150, 1.095)], .0038, .009),
          ([(-160, 1.180), (-115, 1.165), (-75, 1.170)], .0038, .009), ([(-150, 1.130), (-110, 1.120), (-70, 1.138)], .0036, .009),
          ([(-60, 1.390), (-20, 1.350), (20, 1.335)], .0040, .011), ([(-130, 1.385), (-160, 1.345), (-200, 1.330)], .0040, .011),
          ([(100, 1.260), (140, 1.235), (180, 1.240)], .0032, .010)]
    li += plis_auto(3, 9, (-180, 180), (.955, 1.075), .012, (90, 190), (.0026, .0042), (.0062, .0090))
    d = plis(P, d, axe(BRAS), li, bruit=.0013, graine=5)
    s, b = maille(d, G, "Uniform", 1050, gr); out.append(s)
    # Poignet de manche et bouton.
    c = (.2697, -.064); out.append(plaque([b], anneau(c, .926, .960), 16, 3, .0024, "Uniform", gr, ferme=True, bord=.12, enfonce=.003))
    out.append(bouton(b, (.45, -.045, .943), (-1, -.05, 0), .0055, group=gr, saillie=.005))
    return out + main(), b


def main():
    """Main gauche pendante : pouce vers l'avant, doigts légèrement fléchis vers la cuisse. Repère local : z- doigts, y- pouce, x- paume."""
    G = grille((-.078, -.075, -.200), (.035, .052, .045), .0016); P = G[0]
    d = ell(P, (.001, .001, -.052), (.0165, .0375, .054)); d = union(d, ell(P, (0, -.001, -.080), (.0140, .0370, .024)), .012)
    d = union(d, ell(P, (-.008, -.022, -.040), (.0155, .0190, .034)), .012); d = union(d, ell(P, (-.007, .019, -.052), (.0135, .0165, .036)), .012)   # thénar, hypothénar
    pg = membre(P, [(-.045, 0, 0, .0185, .031, .031, 2), (0, 0, 0, .0195, .0275, .0275, 2), (.043, .0, .0, .0215, .029, .029, 2)], .004); d = union(d, pg, .018)
    for y, L, r, f0, dz in ((-.0285, .080, .0088, 15, 0), (-.0092, .089, .0091, 19, -.003), (.0102, .083, .0087, 24, -.001), (.0282, .066, .0078, 29, .006)):
        p = Vector((.0015, y, -.088 + dz)); pts, a = [p], f0; ec = (y + .002) * .05
        for k, l in enumerate((.46, .30, .24)):
            ca, sa = math.cos(rad(a)), math.sin(rad(a)); p = p + Vector((-sa, ec * (1 if k == 0 else -.4), -ca)) * (L * l); pts.append(p); a += 23 - 4 * k
        rs = [r, r * .95, r * .90, r * .80, r * .42]; pts.append(p + (p - pts[-2]).normalized() * r * .62); do = chaine(P, pts, rs, .002)   # bout de doigt arrondi
        do = union(do, ell(P, pts[1], (r * 1.06, r * 1.02, r * .9)), .003); d = union(d, do, .0045 if y != 0 else 0)
        d = union(d, ell(P, (.0085, y * .97, -.086 + dz), (.0065, .0070, .0095)), .008)              # articulations
    po = chaine(P, [(-.006, -.022, -.022), (-.014, -.047, -.058), (-.0165, -.054, -.088), (-.020, -.052, -.113)], [.0135, .0115, .0100, .0075], .004); d = union(d, po, .007)
    d = union(d, ell(P, (-.0165, -.054, -.088), (.0102, .0104, .0100)), .003)
    d = np.maximum(d, P[2] - .040)
    o, _ = maille(d, G, "Glove", 760, "LeftArm", lisse=1)
    M = Matrix.Translation((.2705, -.0685, .902)) @ Matrix.Rotation(rad(16), 4, "Z") @ Matrix.Rotation(rad(-9), 4, "X") @ Matrix.Rotation(rad(3), 4, "Y")
    deplacer(o, M); return [o]


# ---------- Jambe gauche ----------

JAMBE = [(.215, .1245, .020, .050, .056, .056, 2), (.240, .1245, .019, .067, .074, .071, 2), (.275, .124, .018, .0730, .081, .080, 2), (.330, .122, .016, .0700, .078, .082, 2), (.400, .1195, .013, .0690, .074, .083, 2),
         (.500, .116, .001, .0690, .079, .075, 2.1), (.580, .1125, -.001, .0760, .084, .083, 2.1), (.700, .107, .000, .0870, .092, .096, 2.1), (.800, .1025, .001, .0900, .092, .099, 2.1), (.860, .100, .001, .0860, .088, .094, 2.1), (.930, .098, 0, .0800, .084, .086, 2.1), (1.01, .10, 0, .08, .08, .08, 2)]


def jambe():
    out = []; gr = "LeftLeg"; G = grille((.005, -.115, .205), (.212, .125, 1.02), .0036); P = G[0]
    d = membre(P, JAMBE, .012); d = np.maximum(d, P[2] - .93); d = union(d, ell(P, (.098, 0, .93), (.080, .085, .085)), .012)
    d = np.maximum(d, .0085 - P[0])                                                                # les cuisses ne se traversent pas
    li = [([(-75, .545), (-20, .532), (35, .552)], .0045, .010), ([(-50, .470), (5, .458), (60, .474)], .0048, .010), ([(-30, .435), (25, .428), (85, .445)], .0040, .009),
          ([(120, .520), (180, .505), (238, .524)], .0055, .009), ([(130, .485), (185, .474), (240, .488)], .0055, .009), ([(110, .550), (165, .545), (215, .562)], .0042, .009),
          ([(-60, .850), (-25, .800), (15, .770)], .0045, .012), ([(-75, .800), (-45, .745), (-15, .705)], .0040, .012), ([(-120, .835), (-150, .790), (-190, .770)], .0045, .012),
          ([(60, .700), (95, .660), (140, .640)], .0035, .012), ([(-20, .640), (20, .605), (60, .600)], .0035, .011), ([(150, .720), (190, .690), (230, .700)], .0038, .012)]
    li += plis_auto(8, 8, (-180, 180), (.300, .425), .016, (80, 170), (.0030, .0048), (.0080, .0112))
    g = np.random.default_rng(6)
    for i in range(16): a = i * 22.5 + g.uniform(-6, 6); li.append(([(a, .232), (a + g.uniform(-4, 4), .262), (a + g.uniform(-8, 8), .296)], g.uniform(.0035, .0055), .0065))
    d = plis(P, d, axe(JAMBE), li, bruit=.0016, graine=9)
    s, b = maille(d, G, "Trousers", 1160, gr); out.append(s)
    # Poche de cuisse et rabat, sur le côté.
    c = (.108, 0); out.append(plaque([b], secteur(c, 82, .665, .118, .155), 5, 5, .0060, "Trousers", gr, bombe=.007, bord=.08))
    out.append(plaque([b], secteur(c, 82, .735, .126, .044, pointe=.010), 7, 3, .0150, "Trousers", gr, bord=(.06, .14)))
    t = rad(82)
    for k in (-.036, .036): out.append(bouton(b, (c[0] + .3 * math.sin(t) + k * math.cos(t), -.3 * math.cos(t) + k * math.sin(t), .728), (-math.sin(t), math.cos(t), 0), .0058, "Rubber", gr, saillie=.0185))
    # Genouillère : coque de caoutchouc nervurée, deux sangles.
    for z in (.462, .548): out.append(plaque([b], anneau((.116, .001), z - .011, z + .011), 14, 2, .0068, "Webbing", gr, ferme=True, bord=.12))
    out.append(plaque([b], secteur((.116, 0), 4, .505, .118, .150), 8, 9, .0100, "Rubber", gr, bombe=.012, bord=.10, repli=lambda u, v: .0035 * math.cos(v * math.pi * 10) * (abs(u - .5) < .36)))
    return out + botte(), b


def botte():
    """Brodequin lacé, posé à plat, pointe légèrement ouverte. Repère local : cheville à l'origine, pointe vers -Y."""
    gr = "LeftLeg"; out = []; G = grille((-.062, -.215, .016), (.062, .095, .290), .0036); P = G[0]; X, Y, Z = P
    tige = membre(P, [(.05, 0, .010, .036, .050, .050, 2), (.100, 0, .008, .0385, .054, .048, 2), (.150, 0, .006, .0410, .050, .047, 2), (.210, 0, .004, .0470, .053, .053, 2), (.285, 0, .002, .0530, .058, .060, 2)], .006)
    d = union(tige, ell(P, (0, .026, .052), (.0365, .046, .045)), .02)
    d = union(d, chaine(P, [(.000, -.030, .092), (.001, -.080, .066), (.003, -.130, .046)], [.036, .036, .034], .01), .03)
    d = union(d, ell(P, (.004, -.118, .036), (.0475, .070, .029)), .02); d = union(d, ell(P, (.001, -.150, .040), (.0410, .052, .0290)), .016)
    d = union(d, caps(P, (.003, .030, .040), (.003, -.090, .036), .034, .036), .012)                 # cambrure pleine jusqu'à la semelle
    d = inter(d, .020 - Z, .004)
    # Coutures : bout rapporté, contrefort, quartiers.
    m = np.abs(d) < .02
    cou = np.abs(Y + .137 - 1.2 * np.clip(Z - .03, 0, .1) * 0 + 6 * X * X); d = d - .0024 * np.exp(-((np.clip(Y + .137 + 6 * X * X, -.006, .006) + .006) / .004) ** 2) * m * (Y > -.143 - 6 * X * X)
    d = d + .0026 * np.exp(-(cou / .0028) ** 2) * m
    d = plis(P, d, lambda z: (0 * z, 0 * z + .006), [([(-60, .112), (0, .104), (60, .112)], .0032, .006), ([(-70, .135), (0, .128), (70, .135)], .0030, .006), ([(120, .120), (180, .112), (240, .120)], .0030, .007), ([(-90, .160), (-150, .152), (-200, .160)], .0025, .007)], bruit=.0005, force=.9, ampleur=1)
    s, b = maille(d, G, "Boots", 700, gr); out.append(s)
    # Semelle débordante et talon.
    def contour(t):   # t : 0..1, départ au talon
        a = 2 * math.pi * t; s, c = math.sin(a), math.cos(a); y = -.060 + .137 * c; f = (y + .197) / .274
        w = np.interp(f, [0, .06, .18, .34, .50, .66, .82, .94, 1], [.028, .041, .0505, .0510, .0440, .0385, .0385, .0370, .030]); return (s * w / max(abs(s) ** .35, .2) if abs(s) > 1e-6 else 0) + .003 * (1 - f), y
    def semelle(z0, z1, filtre, e):
        pts = [contour(i / 24) for i in range(24)]; pts = [p for p in pts if filtre(p[1])]; bm = bmesh.new()
        A, B = [[bm.verts.new((x * k + .0 , (y + .06) * k - .06 if k != 1 else y, z)) for x, y in pts] for z, k in ((z0, e), (z1, 1))]
        bm.faces.new(A[::-1]); bm.faces.new(B)
        for i in range(len(A)): bm.faces.new((A[i], A[(i + 1) % len(A)], B[(i + 1) % len(A)], B[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return n._add(bm, "Rubber", (0, 0, 0), (0, 0, 0), gr, .002, 1)
    out += [semelle(.0125, .026, lambda y: True, .985), semelle(0, .0230, lambda y: y > .005, .975), semelle(0, .0135, lambda y: y < -.045, .97)]
    # Languette, œillets et lacets croisés.
    zs = [.092, .112, .132, .152, .172, .192, .212]; L = []
    for i, z in enumerate(zs):
        yy = -.052 if z < .1 else -.2
        def surf(x, z=z):
            o = Vector((x, -.25, z + .10 * (z < .12))); v = Vector((0, 1, -.0 if z >= .12 else -.55)); h = b.ray_cast(o, v.normalized()); return h[0] - v.normalized() * .0022
        L.append((surf(-.0165), surf(.0165), surf(0)))
        for k in (0, 1): out.append(n.lathe([(.0040, -.0015), (0, .0026)], L[-1][k], "BrushedMetal", axis="Y", seg=5, group=gr))
    for i in range(len(L) - 1):
        for k in (0, 1): out.append(fil([L[i][k], (L[i][2] + L[i + 1][2]) / 2 - Vector((0, .0018 + .0014 * k, 0)), L[i + 1][1 - k]], .0023, "Rubber", gr))
    out.append(fil([L[0][0], L[0][2], L[0][1]], .0023, "Rubber", gr))
    M = Matrix.Translation((.1245, .018, 0)) @ Matrix.Rotation(rad(9), 4, "Z")
    for o in out: deplacer(o, M)
    return out


# ---------- Assemblage ----------

def soldat():
    n.begin(); FINS.clear()
    b = grouper("Head", tete); h = grouper("@Head", casque); grouper("@Head", lunettes, h); grouper("@Head", jugulaire, b)
    _, t = torse(); col(t); k = len(n._parts); equipement(t)
    for o in n._parts[k:]:                     # étui, bidon, cartouchières : portés par le bassin
        n._apply(o); z = [(o.matrix_world @ v.co).z for v in o.data.vertices]
        if min(z) > .84 and max(z) < 1.115 and o.data.materials[0].name.split(".")[0] in ("M_Webbing", "M_Belt", "M_BrushedMetal", "M_Rubber") and max(z) - min(z) > .0 and len(z) < 400: o["group"] = "@Hips"
    dessous = bvh_de(n._parts[len(n._parts) - 1], *[o for o in n._parts if o["group"] == "Main"]); b2 = brelage(dessous); grouper("@Chest", lampe, b2); grouper("@Chest", poste_radio, b2); grouper("@Chest", sac, t); bassin()
    gauche, bb = bras(); symetrie(gauche, "RightArm"); j, _ = jambe(); symetrie(j, "RightLeg")
    # Brassard à gauche, écusson à droite (couleur d'équipe) : ajoutés après la symétrie.
    c = (.243, .003); plaque([bb], anneau(c, 1.232, 1.318), 18, 3, .0062, "Patch", "LeftArm", ferme=True, bord=.05)
    e = plaque([bb], secteur((.234, 0), 68, 1.350, .066, .064, pointe=.018), 6, 4, .0040, "Patch", "LeftArm", bord=.08); n.mirror_x([e], "RightArm"); n._parts.remove(e); bpy.data.objects.remove(e)


def cuire():
    """Pièces -> un maillage, poids, atlas, cuissons brutes gardées dans le cache."""
    soldat()
    for L in FINS.values():                    # cachés : sinon ils font de l'ombre au modèle léger pendant les cuissons
        for h in L: h.hide_render = True
    for o in n._parts:                         # petites pièces : allégées, les rivets et pressions davantage
        n._apply(o); t = sum(len(p.vertices) - 2 for p in o.data.polygons); m = o.data.materials[0].name
        if "piece" not in o and t > 60 and m not in ("M_Paper", "M_Iris"): d = o.modifiers.new("d", "DECIMATE"); d.ratio = .5 if t == 92 or m == "M_BrushedMetal" else .88 if m == "M_Helmet" else .76; n._apply(o)
    noms = sorted({o["group"] for o in n._parts})
    for o in n._parts:
        n._apply(o); me = o.data; me.transform(o.matrix_world); o.matrix_world = Matrix(); [me.uv_layers.remove(u) for u in list(me.uv_layers)]
        me.attributes.new("piece", "INT", "FACE").data.foreach_set("value", np.full(len(me.polygons), o.get("piece", DUR), np.int32)); me.attributes.new("grp", "INT", "POINT").data.foreach_set("value", np.full(len(me.vertices), noms.index(o["group"]), np.int32))
    bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in n._parts]; ob = n._parts[0]; bpy.context.view_layer.objects.active = ob; bpy.ops.object.join(); ob.name = "Body"; me = ob.data; me.uv_layers.new(name="UV0")
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces); bmesh.ops.dissolve_degenerate(bm, dist=.00005, edges=bm.edges); bm.to_mesh(me); bm.free(); me.shade_smooth(); me.set_sharp_from_angle(angle=.75)
    g = np.empty(len(me.vertices), np.int32); me.attributes["grp"].data.foreach_get("value", g); G = np.array(noms, dtype=object)[g]; J = r.articulations(ARTICULATIONS)
    W = r.poids(me, J, (G == "LeftArm") * 1 - (G == "RightArm") * 1, tete=(G == "Head") | (G == "@Head"))
    for k in noms:
        if k[0] == "@": W[G == k] = 0; W[G == k, r.IX[k[1:]]] = 1
    r.deplier(ob, W, dernier=DUR - 1); F = r.Four(ob); print("NP Soldier triangles", len(me.polygons), "atlas rempli %.2f" % F.vu.mean(), flush=True)
    it = iter(ob.data.materials); d = dict(vu=F.vu, lieu=F.lieu(), ao=F.ombre(), creux=F.ombre(.022), id=F.emettre(lambda t, b: ((NOMS.index(next(it).name.split(".")[0][2:]) + 1) / 32,) * 3)[..., 0])
    fins = {}
    for k, L in FINS.items():
        bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in L]; bpy.context.view_layer.objects.active = L[0]
        if len(L) > 1: bpy.ops.object.join()
        L[0].hide_render = True; fins[k] = L[0]
    d["nrm"], d["bosse"] = F.relief(fins, bosses=True)
    for o in fins.values(): bpy.data.objects.remove(o)
    ar = sum(p.area for p in me.polygons if me.vertices[p.vertices[0]].co.z < 1.4) ; uv = me.uv_layers["Atlas"].uv; s_ = 0
    for p in me.polygons:
        if me.vertices[p.vertices[0]].co.z < 1.4: a, b, c = (uv[i].vector for i in p.loop_indices); s_ += abs((b - a).cross(c - a)) / 2
    np.savez(os.path.join(CACHE, "Soldier.npz"), W=W, texel=math.sqrt(ar / s_) / r.RES, **{k: v.astype(np.float32) for k, v in d.items()}); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(CACHE, "Soldier.blend"))


def finir():
    """Peinture procédurale de l'atlas : grain des matières, usure des bosses, crasse des creux, visage, filet du casque."""
    bpy.ops.wm.open_mainfile(filepath=os.path.join(CACHE, "Soldier.blend")); D = dict(np.load(os.path.join(CACHE, "Soldier.npz"))); ob = bpy.data.objects["Body"]; vu = D["vu"] > .5; P, ao, creux = D["lieu"], D["ao"], D["creux"]; x, y, z = np.moveaxis(P, -1, 0); L = r.lisse
    ix = np.clip(np.rint(D["id"] * 32).astype(int) - 1, 0, len(NOMS) - 1); M = {k: ix == i for i, k in enumerate(NOMS)}; T = np.array([[*r.lin(c), ru, me] for c, ru, me, _ in SURF.values()], np.float32)[ix]; alb, rug, met = T[..., :3].copy(), T[..., 3].copy(), T[..., 4].copy()
    grain = np.array([v[3] for v in SURF.values()])[ix]; toile, cuir, peint = grain == "T", grain == "C", grain == "P"; texel = float(D["texel"]) / np.where((z > 1.5) & (np.abs(x) < .16), 1.55, 1)
    n1, n2, n3, n4 = r.bruit(P, 7), r.bruit(P, 34, 1), r.bruit(P, 130, 2), r.bruit(P, 420, 3); bosse = D["bosse"]; h = np.zeros_like(x)
    # relief peint : tissage, cuir grenu, filet du casque
    h += toile * .00055 * n4 + cuir * .0005 * r.bruit(P, 210, 4) + (grain == "X") * .00018 * n4
    k = M["Helmet"]; th = np.arctan2(x, -(y + .006)); u, v = th * .128, (z - 1.70) * 1.12; m1, m2 = (np.abs(((u + s * v) / .0165 + .5) % 1 - .5) * .0165 for s in (1, -1)); filet = k * np.maximum(L(.0021, .0009, m1), L(.0021, .0009, m2)) * L(1.852, 1.840, z); h += filet * .0016
    nrm = r.graver(D["nrm"], h, texel, vu)
    # variation, usure, crasse
    f = 1 + .16 * (n1 - .5) + .16 * (n2 - .5) + toile * .26 * (n4 - .5) + cuir * .20 * (n3 - .5) + peint * .10 * (n3 - .5)
    f *= 1 + np.where(toile, .30, .42) * np.maximum(bosse, 0) - .40 * np.maximum(-bosse, 0); f *= (.62 + .38 * ao) * (.70 + .30 * creux); f = np.where(np.isin(ix, [NOMS.index(q) for q in ("Paper", "Iris", "Skin", "Lens")]), 1, f)
    alb *= f[..., None]; alb *= np.where(M["Trousers"], .66, 1)[..., None]
    use = L(.56, .74, n2 * .6 + n3 * .4 + .25 * np.maximum(bosse, 0)) * (M["Belt"] | M["Boots"] | M["Glove"]); alb = alb * (1 - .45 * use)[..., None] + (.45 * use)[..., None] * alb * np.array((2.1, 1.9, 1.7)); rug = rug + .14 * use
    ecl = L(.70, .76, r.bruit(P, 85, 6) * .7 + n1 * .3) * (M["Helmet"] | M["Radio"]) * (1 - filet); alb = alb * (1 - .55 * ecl)[..., None] + (.55 * ecl)[..., None] * np.array((.17, .16, .13)); rug = rug - .18 * ecl
    alb = np.where(filet[..., None] > 0, alb * (1 - filet[..., None]) + filet[..., None] * r.lin((.47, .44, .31)) * (.75 + .5 * n4)[..., None], alb); rug = np.where(filet > .3, .92, rug)
    boue = L(.40, .0, z) * L(.30, .70, .6 * n2 + .4 * n1) * (toile | cuir | M["Rubber"]); k = (.55 * boue)[..., None]; terre = r.lin((.44, .37, .28)); eq = M["Trousers"]; alb = np.where(eq[..., None], alb * (1 - .30 * k), alb * (1 - k) + k * terre); rug = np.where(cuir | M["Rubber"], rug + .35 * boue, rug)
    # visage
    S = M["Skin"]; ax = np.abs(x); peau = r.lin((.80, .61, .49)); rose = r.lin((.78, .47, .40)); c = np.broadcast_to(peau, alb.shape) * (1 + .10 * (n2 - .5) + .10 * (n3 - .5))[..., None]
    def melange(c, w, t): w = np.clip(w, 0, 1)[..., None]; return c * (1 - w) + w * np.asarray(t)
    g_ = lambda a, b_, c_, r_: np.exp(-(((ax - a) ** 2 + (y - b_) ** 2 + (z - c_) ** 2) / r_ ** 2))
    c = melange(c, .55 * g_(.044, -.080, 1.640, .022) + .55 * g_(0, -.122, 1.642, .014) + .60 * g_(.080, .008, 1.662, .024), rose); c = melange(c, .40 * g_(.032, -.098, 1.674, .016), r.lin((.55, .37, .32)))
    barbe = L(1.632, 1.612, z + .10 * np.maximum(y + .085, 0) - .12 * np.maximum(ax - .03, 0)) * L(1.535, 1.565, z) * L(.012, -.012, y); c = melange(c, barbe * (.30 + .22 * n4), r.lin((.36, .29, .25)))
    lev = L(1.15, .80, np.sqrt((ax / .0245) ** 2 + ((z - 1.6062) / (.0098 * (1 - .35 * np.clip(ax / .0245, 0, 1)))) ** 2)) * (y < -.088); c = melange(c, .72 * lev, r.lin((.62, .36, .32))); c *= (.55 + .45 * ao)[..., None] * (1 + .22 * bosse)[..., None] * (.55 + .45 * creux)[..., None]
    maillot = S & (z < 1.502 + .35 * np.maximum(ax - .02, 0)) & (y < .03); c = np.where(maillot[..., None], r.lin((.52, .50, .40)) * (.8 + .4 * n4)[..., None] * ao[..., None], c); alb = np.where(S[..., None], c, alb); rug = np.where(S, np.where(maillot, .9, .50 + .10 * barbe - .10 * lev), rug)
    ri = np.sqrt((ax - .0316) ** 2 + (z - 1.6725) ** 2); alb = np.where((M["Iris"] & (ri < .0026))[..., None], .004, alb); alb = np.where((M["Iris"] & (ri > .0052))[..., None], alb * .35, alb); alb = np.where((M["Paper"])[..., None], alb * (.45 + .55 * creux)[..., None], alb)
    # équipe
    mu, mp = (M["Uniform"] | M["Trousers"]).astype(np.float32), M["Patch"].astype(np.float32); t = M["Patch"] & (x < -.2); la, ha = (y + .0) / .033, (z - 1.350) / .032
    chev = t * np.maximum(L(.13, .08, np.abs(ha + .30 - np.abs(la) * .5)), L(.13, .08, np.abs(ha - .12 - np.abs(la) * .5))) * (np.abs(la) < .62); mp = mp * (1 - chev); alb = alb * (1 - chev)[..., None] + chev[..., None] * np.array((.018, .022, .03))
    q = np.stack([mu, mp, np.clip(rug, .05, 1), met, .25 + .75 * ao, 0 * mu], -1); q = r.Four.marge(None, q, vu); alb = r.Four.marge(None, np.clip(alb, 0, 1), vu)
    im = r.textures("Soldier", alb, q[..., 0], q[..., 1], r.lin(r.BLEU[0]), r.lin(r.BLEU[1]), nrm, q[..., 4], q[..., 2], q[..., 3]); m = r.materiau(ob, "Soldier", im, *r.BLEU); J = r.articulations(ARTICULATIONS); rig = r.squelette(ob, J, D["W"])
    r.apercu("Soldier", rig, m)
    if "--visage" in n.ARGS: r.apercu("Soldier_visage", rig, m, vues=((0, {}, r.BLEU), (-40, {}, r.BLEU), (150, {}, r.OLIVE)), cadre=(1.45, .85))
    return r.exporter("Soldier", ob, rig, J, 26000, (.75, .60, 1.90))


if __name__ == "__main__" and n.ONLY in (None, "Soldier"):
    if "--reprise" not in n.ARGS: cuire()
    if finir(): sys.exit(1)
