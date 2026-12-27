"""Finition des personnages : squelette commun, poids de déformation, atlas unique (couleur, relief, matière, équipe), export.

Un personnage = un maillage « Body » + un squelette « Rig » de 18 os, un seul matériau et quatre textures :
- T_<Nom>_Color  : couleur, neutre dans les zones d'équipe ;     T_<Nom>_Normal : relief (cuit depuis le modèle fin) ;
- T_<Nom>_ORM    : occlusion, rugosité, métal ;                  T_<Nom>_Team   : R = uniforme, V = écussons (teintés dans Unity).
Les noms d'os sont lus par `CharacterRig.cs` : les garder identiques pour tous les personnages.
"""
import json, math, os
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector, Quaternion
import np_lib as n

PARENTS = {"Hips": None, "Spine": "Hips", "Chest": "Spine", "Head": "Chest"}
for _s in ("Left", "Right"):
    PARENTS.update({_s + "UpperArm": "Chest", _s + "Forearm": _s + "UpperArm", _s + "Hand": _s + "Forearm",
                    _s + "Thigh": "Hips", _s + "Shin": _s + "Thigh", _s + "Foot": _s + "Shin", _s + "Toes": _s + "Foot"})
BONES = list(PARENTS); IX = {b: i for i, b in enumerate(BONES)}
RES = 2048


def lisse(a, b, v): t = np.clip((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def lin(c): c = np.asarray(c, float); return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def srgb(c): c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def articulations(j):
    """Points gauches (x > 0) -> tous les os. j : Hips, Spine, Chest, Head, UpperArm, Forearm, Hand, Thigh, Shin, Foot, Toes."""
    out = {}
    for b in BONES:
        k = b.replace("Left", "").replace("Right", ""); p = Vector(j[k]); out[b] = Vector((-p.x, p.y, p.z)) if b.startswith("Right") else p
    return out


def verts(me):
    a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a); return a.reshape(-1, 3)


def aretes(me):
    a = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get("vertices", a); return a.reshape(-1, 2)


def ilots(me):
    e = aretes(me); l = np.arange(len(me.vertices))
    while True:
        a = np.minimum(l[e[:, 0]], l[e[:, 1]]); q = l.copy(); np.minimum.at(q, e[:, 0], a); np.minimum.at(q, e[:, 1], a); q = q[q]
        if (q == l).all(): return np.unique(l, return_inverse=True)[1]
        l = q


# ---------- Poids ----------

def poids(me, J, bras, tete=lambda lo, hi, mat: lo[2] > 1.42, rigide=lambda lo, hi, mat: None, tuyau=lambda lo, hi, mat: False, cou=(1.465, 1.545), jambes=(.95, .82)):
    """Poids par position, lissés le long du maillage. bras : +1 / -1 / 0 par sommet. Les petites pièces dures restent d'un bloc."""
    c = verts(me); x, y, z = c.T; W = np.zeros((len(c), len(BONES)), np.float32); isl = ilots(me); e = aretes(me)
    nb = isl.max() + 1; lo = np.full((nb, 3), 9., np.float32); hi = -lo; np.minimum.at(lo, isl, c); np.maximum.at(hi, isl, c)
    pm = np.zeros(len(c), np.int32)
    for p in me.polygons: pm[list(p.vertices)] = p.material_index
    noms = [m.name.split(".")[0] for m in me.materials]
    tz = np.zeros(len(c), np.float32); fixe = {}; hose = np.zeros(len(c), bool)
    for i in range(nb):
        m = isl == i; q = noms[pm[m][0]]
        if tete[m].any() if isinstance(tete, np.ndarray) else tete(lo[i], hi[i], q): tz[m] = 1
        if tuyau(lo[i], hi[i], q): hose |= m
        r = rigide(lo[i], hi[i], q)
        if r: fixe[i] = r
    hd = tz * lisse(*cou, z); hd[hose] = lisse(.12, -.06, y[hose])
    sp, ch = lisse(1.01, 1.12, z), lisse(1.15, 1.30, z)
    W[:, IX["Hips"]] = 1 - sp; W[:, IX["Spine"]] = sp * (1 - ch); W[:, IX["Chest"]] = sp * ch * (1 - hd); W[:, IX["Head"]] = sp * ch * hd
    for s, sx in (("Left", 1), ("Right", -1)):
        S, E, H = (np.array(J[s + k]) for k in ("UpperArm", "Forearm", "Hand")); u = (H - S) / np.linalg.norm(H - S); ax = np.abs(x)
        ar = np.where(bras == sx, np.maximum(lisse(.145, .235, ax), lisse(1.34, 1.25, z)), lisse(.145, .235, ax) * lisse(1.27, 1.37, z) * (x * sx > 0)) * (1 - tz)
        fo, ma = lisse(-.05, .05, (c - E) @ u), lisse(-.022, .022, (c - H) @ u)
        W *= (1 - ar)[:, None]
        for k, w in (("UpperArm", 1 - fo), ("Forearm", fo * (1 - ma)), ("Hand", fo * ma)): W[:, IX[s + k]] += ar * w
        K, A, O = (np.array(J[s + k]) for k in ("Shin", "Foot", "Toes"))
        le = lisse(*jambes, z) * lisse(-.022, .022, x * sx) * (bras == 0)
        sh = lisse(.058, -.058, z - K[2]); ft = np.maximum(lisse(A[2] + .035, A[2] - .035, z), lisse(A[1] - .05, A[1] - .09, y) * (z < .2)); to = lisse(O[1] + .018, O[1] - .018, y) * (z < .2)
        W *= (1 - le)[:, None]
        for k, w in (("Thigh", 1 - sh), ("Shin", sh * (1 - ft)), ("Foot", sh * ft * (1 - to)), ("Toes", sh * ft * to)): W[:, IX[s + k]] += le * w
    deg = np.zeros(len(c), np.float32); np.add.at(deg, e.ravel(), 1)
    for _ in range(4):
        S_ = np.zeros_like(W); np.add.at(S_, e[:, 0], W[e[:, 1]]); np.add.at(S_, e[:, 1], W[e[:, 0]]); W = .5 * W + .5 * S_ / np.maximum(deg, 1)[:, None]
    for i in range(nb):       # boucles, boutons, sacoches : une seule matrice par pièce
        m = isl == i
        if i in fixe: W[m] = 0; W[m, IX[fixe[i]]] = 1
        elif (hi[i] - lo[i]).max() < .10 and not (hi[i][2] < .30): W[m] = W[m].mean(0)
    o = np.argsort(-W, 1)[:, 4:]; np.put_along_axis(W, o, 0, 1); W[W < .004] = 0; return W / W.sum(1, keepdims=True)


def squelette(ob, J, W):
    a = bpy.data.armatures.new("Rig"); r = bpy.data.objects.new("Rig", a); bpy.context.scene.collection.objects.link(r)
    bpy.ops.object.select_all(action="DESELECT"); bpy.context.view_layer.objects.active = r; r.select_set(True); bpy.ops.object.mode_set(mode="EDIT")
    for b in BONES:
        e = a.edit_bones.new(b); e.head = J[b]; e.tail = J[b] + Vector((0, 0, .08)); e.roll = 0
        if PARENTS[b]: e.parent = a.edit_bones[PARENTS[b]]
    bpy.ops.object.mode_set(mode="OBJECT"); ob.vertex_groups.clear()
    for b in BONES:
        g = ob.vertex_groups.new(name=b); w = W[:, IX[b]]
        for i in np.nonzero(w)[0]: g.add([int(i)], float(w[i]), "REPLACE")
    m = ob.modifiers.new("Rig", "ARMATURE"); m.object = r; return r


def poser(rig, pose):
    """pose = {os: (x, y, z) en degrés, axes du personnage}. Même convention que le jeu : rotation autour de l'articulation au repos."""
    for pb in rig.pose.bones:
        B = pb.bone.matrix_local.to_quaternion(); x, y, z = (math.radians(v) for v in pose.get(pb.name, (0, 0, 0)))
        D = Quaternion((0, 0, 1), z) @ Quaternion((0, 1, 0), y) @ Quaternion((1, 0, 0), x)
        pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = B.inverted() @ D @ B


# ---------- Cuisson ----------

def decoupe(me, faces, dirs=6, mini=60):
    """Coutures du corps : zones de même orientation (normales très lissées), petites zones rattachées à leur voisine."""
    F = len(me.polygons); no = np.empty(F * 3, np.float32); me.polygons.foreach_get("normal", no); no = no.reshape(-1, 3); ar = np.empty(F, np.float32); me.polygons.foreach_get("area", ar)
    ef = {}; [ef.setdefault(tuple(sorted(k)), []).append(p.index) for p in me.polygons for k in p.edge_keys]
    pr = np.array([(v[0], v[1]) for v in ef.values() if len(v) == 2 and faces[v[0]] and faces[v[1]]]); q = no * ar[:, None]
    for _ in range(14):
        s_ = q.copy(); np.add.at(s_, pr[:, 0], q[pr[:, 1]]); np.add.at(s_, pr[:, 1], q[pr[:, 0]]); q = s_ / np.maximum(np.linalg.norm(s_, axis=1, keepdims=True), 1e-9)
    A = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], np.float32) * np.array([1, 1, 1, 1, .8, .8])[:, None]; lab = (q @ A.T).argmax(1); lab[~faces] = -1
    for _ in range(30):
        l = np.arange(F); m = lab[pr[:, 0]] == lab[pr[:, 1]]; e = pr[m]
        while True:
            a = np.minimum(l[e[:, 0]], l[e[:, 1]]); g = l.copy(); np.minimum.at(g, e[:, 0], a); np.minimum.at(g, e[:, 1], a); g = g[g]
            if (g == l).all(): break
            l = g
        nb = np.bincount(l, minlength=F); x = pr[~m]; pet = set(np.nonzero((nb > 0) & (nb < mini))[0]); vote = {}
        for i, j in x:
            for u, v in ((i, j), (j, i)):
                if l[u] in pet and nb[l[v]] > nb[l[u]]: vote.setdefault(l[u], {}); vote[l[u]][lab[v]] = vote[l[u]].get(lab[v], 0) + 1
        if not vote: break
        for k, v in vote.items(): lab[l == k] = max(v, key=v.get)
    ix = {tuple(sorted(e.vertices)): e for e in me.edges}
    for k, v in ef.items(): ix[k].use_seam = bool(faces[v[0]] and (len(v) != 2 or lab[v[0]] != lab[v[1]]))


def zones(me):
    """Numéro de zone de chaque face : faces reliées sans traverser de couture."""
    ef = {}; [ef.setdefault(tuple(sorted(k)), []).append(p.index) for p in me.polygons for k in p.edge_keys]; cout = {tuple(sorted(e.vertices)) for e in me.edges if e.use_seam}
    pr = np.array([v[:2] for k, v in ef.items() if len(v) == 2 and k not in cout]); l = np.arange(len(me.polygons))
    while True:
        a = np.minimum(l[pr[:, 0]], l[pr[:, 1]]); g = l.copy(); np.minimum.at(g, pr[:, 0], a); np.minimum.at(g, pr[:, 1], a); g = g[g]
        if (g == l).all(): return np.unique(l, return_inverse=True)[1]
        l = g


def deplier(ob, W, gain_tete=1.55, marge=.0018, dernier=0):
    """Atlas : corps décousu par grandes zones, petites pièces par projection ; visage agrandi."""
    me = ob.data; at = np.empty(len(me.polygons), np.int32); me.attributes["piece"].data.foreach_get("value", at); corps = at <= dernier      # pièces 0..dernier : grandes formes dépliées en coutures
    for u in me.uv_layers: u.active_render = u.name == me.uv_layers[0].name
    me.uv_layers.active = me.uv_layers.new(name="Atlas"); decoupe(me, corps); O = bpy.ops
    O.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    def choisir(sel): O.object.mode_set(mode="OBJECT"); me.vertices.foreach_set("select", np.zeros(len(me.vertices), bool)); me.edges.foreach_set("select", np.zeros(len(me.edges), bool)); me.polygons.foreach_set("select", sel); O.object.mode_set(mode="EDIT")
    O.object.mode_set(mode="EDIT"); O.mesh.select_mode(type="FACE"); choisir(corps); O.uv.unwrap(method="ANGLE_BASED", margin=0)
    def taille():      # surface dans l'atlas / surface réelle, par face
        O.object.mode_set(mode="OBJECT"); a = me.uv_layers["Atlas"]; uv = np.empty(len(me.loops) * 2, np.float32); a.data.foreach_get("uv", uv); u = uv.reshape(-1, 3, 2); ar = np.empty(len(me.polygons), np.float32); me.polygons.foreach_get("area", ar)
        d1, d2 = u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]; return (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / 2, ar
    for methode in ("MINIMUM_STRETCH", "projection"):      # zones ratées par le dépliage (écrasées ou repliées) : autre méthode
        O.uv.select_all(action="SELECT"); O.uv.average_islands_scale(); s_, ar = taille(); z = zones(me); nb = z.max() + 1
        su, sa, sr = (np.bincount(z, w, nb) for w in (np.abs(s_), s_.clip(0), ar)); ref = np.median((np.abs(s_) / np.maximum(ar, 1e-12))[corps]); petit = np.bincount(z, (np.abs(s_) < .05 * ref * ar) * ar, nb) / sr
        mal = ((petit > .08) | (sa / np.maximum(su, 1e-12) < .94))[z] & corps; print("  dépliage : à reprendre", methode, mal.sum(), "faces")
        if not mal.any(): break
        choisir(mal); O.uv.unwrap(method=methode, margin=0, iterations=30) if methode != "projection" else O.uv.smart_project(angle_limit=math.radians(70), island_margin=0, area_weight=.4); choisir(corps)
    if (~corps).any(): choisir(~corps); O.uv.smart_project(angle_limit=math.radians(75), island_margin=0, area_weight=.4)
    choisir(np.ones(len(corps), bool)); O.uv.select_all(action="SELECT"); O.uv.average_islands_scale(); O.object.mode_set(mode="OBJECT")
    a = me.uv_layers["Atlas"]; uv = np.empty(len(me.loops) * 2, np.float32); a.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2); q = 0
    T = np.zeros(len(me.polygons), bool)
    isl = ilots(me)
    lourd = np.bincount(isl, W[:, IX["Head"]]) / np.bincount(isl) > .5        # pièces entières de la tête (jamais une moitié de zone)
    for p in me.polygons:
        r = slice(p.loop_start, p.loop_start + p.loop_total)
        if lourd[isl[p.vertices[0]]]: uv[r] *= gain_tete
        x, y = uv[r].T; q += (np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) < 0
    a.data.foreach_set("uv", uv.ravel()); O.object.mode_set(mode="EDIT"); O.mesh.select_all(action="SELECT"); O.uv.select_all(action="SELECT")
    O.uv.pack_islands(margin=marge, rotate=True, shape_method="CONCAVE"); O.object.mode_set(mode="OBJECT"); print("  dépliage : faces retournées", q, "/", len(me.polygons))


class Four:
    """Cuissons Cycles vers des tableaux numpy (RES x RES), marges remplies ici."""
    def __init__(s, ob):
        s.ob = ob; s.img = bpy.data.images.new("four", RES, RES, alpha=True, float_buffer=True); s.img.colorspace_settings.name = "Non-Color"; s.mats = list(ob.data.materials)
        s.vu = None; s.vu = s.emettre(lambda t, b: (1, 1, 1))[..., 0] > .5
    def _image(s, m):
        t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = s.img; m.node_tree.nodes.active = t
    def _cuire(s, ob, type_, ech, **k):
        n._light(ech); s.img.pixels.foreach_set(np.zeros(RES * RES * 4, np.float32))
        bpy.ops.object.select_all(action="DESELECT")
        for o in k.pop("src", []): o.select_set(True)
        ob.select_set(True); bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type=type_, margin=0, use_clear=True, **k); a = np.empty(RES * RES * 4, np.float32); s.img.pixels.foreach_get(a); return a.reshape(RES, RES, 4)[..., :3].copy()
    def emettre(s, fn, ech=4):
        """fn(arbre, principled) -> prise de sortie ou couleur constante, par matériau."""
        tmp = []
        for i, m in enumerate(s.mats):
            q = m.copy(); t = q.node_tree; b = next(x for x in t.nodes if x.type == "BSDF_PRINCIPLED"); v = fn(t, b); em = t.nodes.new("ShaderNodeEmission")
            out = next(x for x in t.nodes if x.type == "OUTPUT_MATERIAL")
            if isinstance(v, tuple): em.inputs[0].default_value = (*v, 1)
            else: t.links.new(v, em.inputs[0])
            t.links.new(em.outputs[0], out.inputs[0]); s._image(q); s.ob.data.materials[i] = q; tmp.append(q)
        a = s._cuire(s.ob, "EMIT", ech)
        for i, m in enumerate(s.mats): s.ob.data.materials[i] = m
        for q in tmp: bpy.data.materials.remove(q)
        return a if s.vu is None else s.marge(a)
    def entree(s, nom):
        def fn(t, b):
            p = b.inputs[nom]
            if p.is_linked: return p.links[0].from_socket
            v = p.default_value; return tuple(v)[:3] if hasattr(v, "__len__") else (v, v, v)
        return s.emettre(fn)
    def marge(s, a, vu=None, tours=24):
        a = a.copy(); vu = (s.vu if vu is None else vu).copy(); a[~vu] = 0
        for _ in range(tours):
            S_ = np.zeros_like(a); N = np.zeros(vu.shape, np.float32)
            for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)): S_ += np.roll(a * vu[..., None], d, ax); N += np.roll(vu, d, ax)
            neuf = ~vu & (N > 0); a[neuf] = S_[neuf] / N[neuf][:, None]; vu |= neuf
        return a
    def relief(s, fins, bosses=False):
        """Relief propre au modèle, puis relief du modèle fin pour chaque pièce qui en a un. fins = {n° de pièce: objet fin}."""
        for m in s.mats: s._image(m)
        base = s._cuire(s.ob, "NORMAL", 6); bo = np.full((RES, RES, 1), .5, np.float32)
        at = np.empty(len(s.ob.data.polygons), np.int32); s.ob.data.attributes["piece"].data.foreach_get("value", at)
        for k, fin in fins.items():
            o = s.ob.copy(); o.data = s.ob.data.copy(); o.modifiers.clear(); bpy.context.scene.collection.objects.link(o)
            bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if at[f.index] != k], context="FACES"); bm.to_mesh(o.data); bm.free()
            fin.hide_render = False; K = dict(src=[fin], use_selected_to_active=True, cage_extrusion=.007, max_ray_distance=.016); a = s._cuire(o, "NORMAL", 6, **K)
            v = a * 2 - 1; ok = (np.abs(np.linalg.norm(v, axis=2) - 1) < .35) & (v[..., 2] > .25); base[ok] = a[ok]
            if bosses: courbure(fin); bo[ok] = s._cuire(o, "EMIT", 2, **K)[ok][:, :1]
            fin.hide_render = True; print("  relief pièce", k, "%.3f" % ok.mean()); bpy.data.objects.remove(o)
        v = base * 2 - 1; v /= np.maximum(np.linalg.norm(v, axis=2, keepdims=True), 1e-4); v = s.marge(v * .5 + .5); return (v, s.marge(bo)[..., 0] * 2 - 1) if bosses else v
    def ombre(s, d=.16, ech=16):
        def fn(t, b):
            a = t.nodes.new("ShaderNodeAmbientOcclusion"); a.samples = 6; a.inputs["Distance"].default_value = d; return a.outputs["AO"]
        return s.emettre(fn, ech)[..., 0]
    def lieu(s):
        def fn(t, b): g = t.nodes.new("ShaderNodeNewGeometry"); return g.outputs["Position"]
        return s.emettre(fn)


def courbure(o, tours=4):
    """Écrit sur le maillage fin l'attribut « bosse » : bosses (> .5) et creux (< .5), mesurés sur la forme."""
    me = o.data; c, e = verts(me).astype(np.float64), aretes(me); N = np.empty(len(c) * 3, np.float32); me.vertex_normals.foreach_get("vector", N); N = N.reshape(-1, 3); nb = np.maximum(np.bincount(e.ravel(), minlength=len(c)), 1)
    voisins = lambda v: np.stack([np.bincount(e[:, 0], v[e[:, 1], i], len(c)) + np.bincount(e[:, 1], v[e[:, 0], i], len(c)) for i in range(v.shape[1])], 1) / nb[:, None]
    q = c
    for _ in range(tours): q = (q + voisins(q)) / 2               # forme lissée : le bruit de grille disparaît, les plis restent
    l2 = ((c[e[:, 0]] - c[e[:, 1]]) ** 2).sum(1); l2 = (np.bincount(e[:, 0], l2, len(c)) + np.bincount(e[:, 1], l2, len(c))) / nb
    k = (((q - voisins(q)) * N).sum(1) / np.maximum(l2, 1e-9) * 4)[:, None]
    for _ in range(tours): k = (k + voisins(k)) / 2
    k = np.clip(k[:, 0] / 90, -1, 1) * .5 + .5; me.attributes.new("bosse", "FLOAT", "POINT").data.foreach_set("value", k.astype(np.float32))
    m = bpy.data.materials.new("bosse"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); a = t.nodes.new("ShaderNodeAttribute"); a.attribute_name = "bosse"; em = t.nodes.new("ShaderNodeEmission"); out = t.nodes.new("ShaderNodeOutputMaterial")
    t.links.new(a.outputs["Fac"], em.inputs[0]); t.links.new(em.outputs[0], out.inputs[0]); me.materials.clear(); me.materials.append(m)


def graver(nrm, h, texel, vu):
    """Ajoute au relief une hauteur peinte h (m) ; texel = taille d'un pixel sur le modèle (m)."""
    ok = flou(vu.astype(np.float32), 1) > .995; gx, gy = ((np.roll(h, -1, a) - np.roll(h, 1, a)) / (2 * texel) * ok for a in (1, 0))
    v = nrm * 2 - 1; v = np.stack([v[..., 0] - gx, v[..., 1] - gy, v[..., 2]], -1); return v / np.linalg.norm(v, axis=2, keepdims=True) * .5 + .5


def flou(a, r=2):
    for _ in range(r):
        for ax in (0, 1): a = (np.roll(a, 1, ax) + 2 * a + np.roll(a, -1, ax)) / 4
    return a


def bruit(P, f, graine=0):
    """Bruit de valeur 3D (0..1) aux positions P (h, l, 3)."""
    p = P * f + graine * 17.3; i = np.floor(p).astype(np.int64); q = p - i; q = q * q * (3 - 2 * q); out = 0
    def h(a): v = np.sin(a[..., 0] * 127.1 + a[..., 1] * 311.7 + a[..., 2] * 74.7) * 43758.5453; return v - np.floor(v)
    for k in range(8):
        o = np.array([k & 1, k >> 1 & 1, k >> 2]); w = np.prod(np.where(o, q, 1 - q), -1); out = out + w * h(i + o)
    return out.astype(np.float32)


# ---------- Écriture ----------

def _image(nom, a, ext, q=95):
    im = bpy.data.images.new(nom, RES, RES, alpha=False); im.colorspace_settings.name = "Non-Color"; b = np.ones((RES, RES, 4), np.float32); b[..., :3] = a; im.pixels.foreach_set(b.ravel()); im.update()
    f = os.path.join(n.OUT, f"{nom}.{ext}"); im.filepath_raw = f; im.file_format = "JPEG" if ext == "jpg" else "PNG"; im.save(quality=q); return im


def textures(nom, alb, mu, mp, ref_u, ref_p, nrm, ao, rug, met):
    """alb linéaire ; mu / mp = zones uniforme et écusson ; ref_* = couleur (linéaire) que ces zones ont dans alb."""
    mu, mp = np.clip(mu, 0, 1)[..., None], np.clip(mp, 0, 1)[..., None]; mu = mu * (1 - mp)
    k = 1 - mu - mp + 2 * (mu * np.asarray(ref_u) + mp * np.asarray(ref_p)); d = os.path.join(n.OUT, "")
    out = {"Color": _image(f"T_{nom}_Color", srgb(alb / k), "jpg"), "Normal": _image(f"T_{nom}_Normal", nrm, "jpg", 96),
           "ORM": _image(f"T_{nom}_ORM", np.stack([ao, rug, met], -1), "jpg"), "Team": _image(f"T_{nom}_Team", np.concatenate([mu, mp, 0 * mu], -1), "png")}
    return out


def materiau(ob, nom, im, uniforme, ecusson):
    """Matériau d'aperçu Blender, même calcul que le shader NP/Surface (_NP_TEAM)."""
    ob.data.uv_layers["Atlas"].active_render = True; m = bpy.data.materials.new("M_" + nom); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]; im["Color"].colorspace_settings.name = "sRGB"
    def tex(k): x = t.nodes.new("ShaderNodeTexImage"); x.image = im[k]; return x.outputs[0]
    def mx(op, a, c, f=1): x = t.nodes.new("ShaderNodeMix"); x.data_type = "RGBA"; x.blend_type = op; x.inputs[0].default_value = f; x.clamp_result = False; [t.links.new(v, x.inputs[i]) if not isinstance(v, tuple) else setattr(x.inputs[i], "default_value", v) for i, v in ((6, a), (7, c))]; return x
    s = t.nodes.new("ShaderNodeSeparateColor"); t.links.new(tex("Team"), s.inputs[0])
    a = mx("MIX", (1, 1, 1, 1), tuple(2 * lin(uniforme)) + (1,)); t.links.new(s.outputs[0], a.inputs[0]); a.name = "Uniforme"
    e = mx("MIX", a.outputs[2], tuple(2 * lin(ecusson)) + (1,)); t.links.new(s.outputs[1], e.inputs[0]); e.name = "Ecusson"
    o = t.nodes.new("ShaderNodeSeparateColor"); t.links.new(tex("ORM"), o.inputs[0])
    f = mx("MULTIPLY", tex("Color"), e.outputs[2]); t.links.new(f.outputs[2], b.inputs["Base Color"]); t.links.new(o.outputs[1], b.inputs["Roughness"]); t.links.new(o.outputs[2], b.inputs["Metallic"])
    nm = t.nodes.new("ShaderNodeNormalMap"); t.links.new(tex("Normal"), nm.inputs[1]); t.links.new(nm.outputs[0], b.inputs["Normal"])
    ob.data.materials.clear(); ob.data.materials.append(m); ob.data.polygons.foreach_set("material_index", np.zeros(len(ob.data.polygons), np.int32)); return m


def exporter(nom, ob, rig, J, budget, taille):
    me = ob.data; pb = []; at = me.uv_layers["Atlas"]; uv = np.empty(len(me.loops) * 2, np.float32); at.data.foreach_get("uv", uv)
    for u in [u.name for u in me.uv_layers]: me.uv_layers.remove(me.uv_layers[u])
    for k in ("UV0", "UV1"): me.uv_layers.new(name=k).data.foreach_set("uv", uv)
    me.uv_layers["UV0"].active = me.uv_layers["UV0"].active_render = True
    for a in [a.name for a in me.attributes if a.name in ("piece", "grp")]: me.attributes.remove(me.attributes[a])
    me.calc_loop_triangles(); tris = len(me.loop_triangles); c = verts(me); dim = c.max(0) - c.min(0)
    if tris > budget: pb.append(f"triangles {tris} > {budget}")
    if (dim > np.array(taille) * 1.02).any(): pb.append(f"encombrement {dim.round(3).tolist()} > {taille}")
    ob.name = me.name = "Body"; poser(rig, {})
    for o in list(bpy.data.objects):
        if o not in (ob, rig): bpy.data.objects.remove(o)
    for i in list(bpy.data.images):
        if i.name.startswith("T_" + nom) and not i.packed_file: i.pack()
    os.makedirs(n.BLEND, exist_ok=True); bpy.ops.outliner.orphans_purge(do_recursive=True); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(n.BLEND, nom + ".blend"), compress=True)
    tour = Matrix.Rotation(math.pi, 4, "Z"); me.transform(tour); rig.data.transform(tour)
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); rig.select_set(True); f = os.path.join(n.OUT, nom + ".fbx")
    bpy.ops.export_scene.fbx(filepath=f, use_selection=True, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", bake_space_transform=False, axis_forward="-Z", axis_up="Y",
                             mesh_smooth_type="FACE", use_mesh_modifiers=False, bake_anim=False, add_leaf_bones=False, object_types={"ARMATURE", "MESH"})
    n._anonymize(f); print("NP_REPORT " + json.dumps({"name": nom, "tris": tris, "budget": budget, "bounds": [c.min(0).round(3).tolist(), c.max(0).round(3).tolist()], "problems": pb}, ensure_ascii=False)); return pb


# ---------- Aperçu ----------

MARCHE = {"Hips": (3, 0, 0), "Chest": (3, 0, 8), "Head": (-4, 0, -6), "LeftUpperArm": (26, -6, 0), "LeftForearm": (-18, 0, 0), "RightUpperArm": (-30, 6, 0), "RightForearm": (-48, 0, 0),
          "LeftThigh": (-34, 0, 0), "LeftShin": (24, 0, 0), "LeftFoot": (-6, 0, 0), "RightThigh": (22, 0, 0), "RightShin": (38, 0, 0), "RightFoot": (14, 0, 0), "RightToes": (-18, 0, 0)}
BLEU, OLIVE = ((.24, .31, .40), (.35, .75, 1)), ((.34, .37, .22), (1, .6, .15))


def apercu(nom, rig, mat, vues=((0, {}, BLEU), (90, {}, BLEU), (180, {}, BLEU), (-35, MARCHE, OLIVE), (80, MARCHE, OLIVE)), L=420, H=760, cadre=None, ech=12):
    """Bande d'images : (angle, pose, équipe). cadre = (hauteur visée, hauteur vue) pour un gros plan."""
    s = n._light(ech); s.cycles.use_denoising = True; s.cycles.denoiser = "OPENIMAGEDENOISE"; s.cycles.denoising_use_gpu = False; s.view_settings.view_transform = "AgX"; s.render.film_transparent = False
    ex = []; w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.42, .45, .5, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .8
    piv = bpy.data.objects.new("piv", None); s.collection.objects.link(piv); ex.append(piv)
    for v, e in (((-1.6, -2.4, 3.2), 130), ((2.4, -1, 2), 45), ((.5, 3, 2.6), 90)):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA")); l.data.energy = e; l.data.size = 1.6; l.location = v; l.rotation_euler = (Vector((0, 0, 1)) - Vector(v)).to_track_quat("-Z", "Y").to_euler(); l.parent = piv; s.collection.objects.link(l); ex.append(l)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); cam.data.type = "ORTHO"; z, h = cadre or (.93, 2.0); cam.data.ortho_scale = h; cam.data.sensor_fit = "VERTICAL"; cam.parent = piv; cam.location = (0, -6, z + .5); cam.rotation_euler = (math.atan2(6, .5), 0, 0); s.collection.objects.link(cam); s.camera = cam; ex.append(cam)
    s.render.resolution_x, s.render.resolution_y = L, H; s.render.resolution_percentage = 100; os.makedirs(n.PREVIEW, exist_ok=True); T = []
    for a, pose, (u, p) in vues:
        poser(rig, pose); piv.rotation_euler.z = math.radians(a)
        for k, c in (("Uniforme", u), ("Ecusson", p)): mat.node_tree.nodes[k].inputs[7].default_value = tuple(2 * lin(c)) + (1,)
        f = os.path.join(n.PREVIEW, f"_{nom}.png"); s.render.filepath = f; bpy.ops.render.render(write_still=True); im = bpy.data.images.load(f); im.colorspace_settings.name = "Non-Color"; q = np.empty(L * H * 4, np.float32); im.pixels.foreach_get(q); T.append(q.reshape(H, L, 4)); bpy.data.images.remove(im); os.remove(f)
    im = bpy.data.images.new("bande", L * len(T), H); im.colorspace_settings.name = "Non-Color"; im.pixels.foreach_set(np.hstack(T).ravel()); im.filepath_raw = os.path.join(n.PREVIEW, nom + ".png"); im.file_format = "PNG"; im.save(); bpy.data.images.remove(im); poser(rig, {})
    for o in ex: bpy.data.objects.remove(o)
