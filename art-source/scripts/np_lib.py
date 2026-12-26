"""Boîte à outils Blender partagée par tous les modèles de Nuclear Protection.

CONVENTIONS
- 1 unité = 1 m. Face avant vers -Y, +X = droite du joueur qui regarde l'objet, Z vers le haut, origine au sol.
- UV0 = projection cubique en mètres (textures répétées), UV1 = dépliage unique (masque baké).
- Masque baké T_<Nom>_Mask.png : R = occlusion, G = usure des arêtes, B = saleté.
- Matériaux : slots nommés M_<Surface> ; Unity les remplace par les vrais matériaux.
Lancement : blender -b --factory-startup --python-exit-code 1 --python gen_xxx.py -- [--quick] [--only Nom]
"""
import bpy, bmesh, json, math, os, sys, tempfile, time
from mathutils import Vector, Matrix, Euler

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "Assets", "_Game", "Art", "Models")
BLEND = os.path.join(ROOT, "art-source", "blender")
PREVIEW = os.path.join(ROOT, "Temp", "ArtPreviews")
ATLAS_PNG = os.path.join(ROOT, "Assets", "_Game", "Art", "Textures", "T_Decals.png")
ATLAS_JSON = os.path.join(ROOT, "art-source", "textures", "decals.json")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "--quick" in ARGS            # pas de bake : aperçu de forme en quelques secondes
ONLY = ARGS[ARGS.index("--only") + 1] if "--only" in ARGS else None

# Couleur d'aperçu, rugosité, métal (les vrais matériaux sont dans Unity).
MATS = {
    "PaintedMetal": ((.20, .27, .21), .5, 0), "DarkMetal": ((.035, .037, .04), .45, .6), "BrushedMetal": ((.55, .55, .53), .3, 1),
    "RedPaint": ((.40, .03, .02), .45, 0), "Hazard": ((.8, .5, .02), .6, 0), "Pipe": ((.13, .10, .07), .5, .4),
    "Neon": ((.9, .95, 1), .5, 0), "LampRed": ((1, .06, .03), .3, 0), "LampAmber": ((1, .4, .03), .3, 0), "LampGreen": ((.06, 1, .12), .3, 0),
    "Paper": ((.75, .70, .55), .9, 0), "Leather": ((.09, .04, .02), .5, 0), "Glass": ((.3, .4, .38), .05, 0),
    "Concrete": ((.33, .32, .29), .85, 0), "Wainscot": ((.06, .11, .075), .6, 0), "Rubber": ((.02, .02, .02), .75, 0),
    "Bakelite": ((.012, .011, .010), .22, 0), "Decal": ((1, 1, 1), .6, 0), "Indicator": ((.5, .5, .5), .5, 0),
    "ScreenRadar": ((.05, .5, .15), .2, 0), "ScreenFire": ((.8, .35, .03), .2, 0),
    "Uniform": ((.08, .10, .05), .9, 0), "Trousers": ((.05, .065, .035), .9, 0), "Patch": ((.15, .5, 1), .8, 0),
    "Skin": ((.60, .36, .24), .55, 0), "Helmet": ((.045, .06, .03), .6, 0), "Boots": ((.012, .010, .008), .4, 0), "Belt": ((.05, .035, .018), .6, 0),
}
_parts = []          # objets du modèle en cours

# ---------- Charge du PC ----------
# Ce PC s'éteint d'un coup quand les rendus le poussent à fond : rendu sur CPU, 2 fils, priorité minimale,
# deux Blender au maximum en même temps (cœurs séparés), et chaque rendu découpé en passes séparées par une pause.
THREADS = 2
SLOTS = 2            # Blender simultanés autorisés ; ne pas augmenter sur ce PC
PASSES = 4           # 4 passes de 25 % des échantillons, puis moyenne
PAUSE = 1.5          # secondes de repos entre deux passes


def _limit_load():
    """Priorité basse, 2 cœurs au maximum, et file d'attente entre les Blender lancés en même temps."""
    if os.name != "nt": return None
    import ctypes, msvcrt
    k = ctypes.WinDLL("kernel32", use_last_error=True); k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_ulong); k.SetProcessAffinityMask.argtypes = (ctypes.c_void_p, ctypes.c_size_t)
    me = k.GetCurrentProcess()
    if not k.SetPriorityClass(me, 0x40): raise RuntimeError("priorité basse refusée par Windows")
    waiting = False
    while True:
        for slot in range(SLOTS):
            f = open(os.path.join(tempfile.gettempdir(), f"np_blender_{slot}.lock"), "a+")
            try: f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)      # libéré par Windows à la fin du processus
            except OSError: f.close(); continue
            first = 24 + 4 * slot                                               # deux cœurs physiques par place
            if not k.SetProcessAffinityMask(me, (1 << first) | (1 << (first + 2))): raise RuntimeError("limite de cœurs refusée par Windows")
            return f
        if not waiting: print("NP_WAIT deux Blender travaillent déjà, attente du tour", flush=True); waiting = True
        time.sleep(1)


_lock = _limit_load() if bpy.app.background else None
_decals = json.load(open(ATLAS_JSON, encoding="utf8")) if os.path.exists(ATLAS_JSON) else {}


# ---------- Construction ----------

def begin():
    """Vide la scène avant un nouveau modèle."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _parts.clear()


def mat(name):
    if name not in MATS: raise ValueError(f"Surface inconnue : {name} (choix : {sorted(MATS)})")
    m = bpy.data.materials.get("M_" + name)
    if m: return m
    m = bpy.data.materials.new("M_" + name)
    m.use_nodes = True
    c, r, me = MATS[name]
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Roughness"].default_value = r; b.inputs["Metallic"].default_value = me
    if name.startswith(("Lamp", "Neon", "Screen")):
        b.inputs["Emission Color"].default_value = (*c, 1); b.inputs["Emission Strength"].default_value = 1.5
    if name in ("Decal", "ScreenRadar", "ScreenFire"):
        path = ATLAS_PNG if name == "Decal" else os.path.join(os.path.dirname(ATLAS_PNG), f"T_{name}.png")
        if os.path.exists(path):
            t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(path, check_existing=True)
            m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
            if name == "Decal": m.node_tree.links.new(t.outputs[1], b.inputs["Alpha"])
            else: m.node_tree.links.new(t.outputs[0], b.inputs["Emission Color"])
    return m


def _add(bm, material, loc, rot, group, bevel, segs, smooth=True):
    me = bpy.data.meshes.new("p"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("p", me); bpy.context.scene.collection.objects.link(o)
    me.materials.append(mat(material))
    o.matrix_world = Matrix.LocRotScale(Vector(loc), Euler([math.radians(a) for a in rot]), None)
    if bevel > 0:
        b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = segs; b.limit_method = "ANGLE"; b.angle_limit = math.radians(40)
    o["group"] = group; o["fitted"] = False
    _parts.append(o)
    return o


def box(size, loc, material, bevel=.006, rot=(0, 0, 0), group="Main", segs=2):
    """Pavé centré en loc. size=(x,y,z) en m, rot en degrés."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return _add(bm, material, loc, rot, group, min(bevel, min(size) * .45), segs)


def cyl(r, h, loc, material, axis="Z", seg=24, bevel=.003, r2=None, rot=(0, 0, 0), group="Main", segs=2):
    """Cylindre (ou cône si r2) centré en loc, d'axe X, Y ou Z ; rot (degrés) s'ajoute ensuite."""
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    a = {"X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Y": Matrix.Rotation(math.pi / 2, 4, "X"), "Z": Matrix()}[axis]
    bmesh.ops.transform(bm, matrix=a, verts=bm.verts)
    return _add(bm, material, loc, rot, group, min(bevel, r * .4, h * .45), segs)


def sphere(r, loc, material, scale=(1, 1, 1), seg=24, rings=14, rot=(0, 0, 0), group="Main"):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    return _add(bm, material, loc, rot, group, 0, 1)


def extrude(profile_yz, width, material, x=0, bevel=.006, group="Main", segs=2, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Profil 2D [(y,z),...] (contour fermé, non croisé) extrudé sur X, centré en x. Idéal pour pupitres, tôles pliées."""
    bm = bmesh.new()
    a = [bm.verts.new((x - width / 2, y, z)) for y, z in profile_yz]; b = [bm.verts.new((x + width / 2, y, z)) for y, z in profile_yz]
    bm.faces.new(a); bm.faces.new(b[::-1]); n = len(a)
    for i in range(n): bm.faces.new((a[i], b[i], b[(i + 1) % n], a[(i + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _add(bm, material, loc, rot, group, bevel, segs)


def lathe(profile_rz, loc, material, axis="Z", seg=32, bevel=0, rot=(0, 0, 0), group="Main"):
    """Profil [(rayon, hauteur),...] tourné autour de l'axe. Rayon 0 aux extrémités = fermé."""
    bm = bmesh.new(); rings = []
    for r, z in profile_rz:
        rings.append([bm.verts.new((0, 0, z))] if r < 1e-6 else [bm.verts.new((r * math.cos(t), r * math.sin(t), z)) for t in (2 * math.pi * i / seg for i in range(seg))])
    for p, q in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            v = [p[0], q[j], q[i]] if len(p) == 1 else [p[i], p[j], q[0]] if len(q) == 1 else [p[i], p[j], q[j], q[i]]
            if len(p) > 1 or len(q) > 1: bm.faces.new(v)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    a = {"X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Y": Matrix.Rotation(math.pi / 2, 4, "X"), "Z": Matrix()}[axis]
    bmesh.ops.transform(bm, matrix=a, verts=bm.verts)
    return _add(bm, material, loc, rot, group, bevel, 2)


def tube(points, r, material, seg=10, res=6, group="Main", cyclic=False):
    """Câble ou tuyau souple passant par points (courbe lissée)."""
    c = bpy.data.curves.new("t", "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = max(1, seg // 4 - 1); c.resolution_u = res; c.use_fill_caps = True
    s = c.splines.new("BEZIER"); s.bezier_points.add(len(points) - 1); s.use_cyclic_u = cyclic
    for bp, p in zip(s.bezier_points, points): bp.co = p; bp.handle_left_type = bp.handle_right_type = "AUTO"
    tmp = bpy.data.objects.new("t", c); bpy.context.scene.collection.objects.link(tmp); bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(tmp)
    bm = bmesh.new(); bm.from_mesh(me); return _add(bm, material, (0, 0, 0), (0, 0, 0), group, 0, 1)


def screw(loc, axis="Y", r=.006, material="BrushedMetal", group="Main"):
    """Tête de vis bombée (peu de triangles)."""
    return cyl(r, r * .6, loc, material, axis=axis, seg=8, bevel=r * .25, group=group, segs=1)


def decal(name, loc, width=None, height=None, rot=(0, 0, 0), group="Main", material="Decal"):
    """Plaque imprimée de l'atlas (texte, cadran, papier), face vers -Y avant rotation. Garder 1-2 mm devant la surface.
    Pour la coucher sur un plan horizontal (face vers le haut) : rot=(-90,0,0). Donner width OU height."""
    if name not in _decals: raise ValueError(f"Décal inconnue : {name} (choix : {sorted(_decals)})")
    u0, v0, u1, v1 = _decals[name]["uv"]; asp = _decals[name]["aspect"]
    w = width or height * asp; h = height or width / asp
    return _quad(w, h, (u0, v0, u1, v1), loc, rot, group, material)


def screen(w, h, loc, material, rot=(0, 0, 0), group="Indicator", bulge=.012, round_=False):
    """Écran CRT bombé, UV0 = 0..1 sur toute la dalle. group='Indicator' : Unity y affiche l'état du poste."""
    n = 16; bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=1)
    uv = bm.loops.layers.uv.new("UV0")
    for f in bm.faces:
        for l in f.loops: l[uv].uv = (l.vert.co.x * .5 + .5, l.vert.co.y * .5 + .5)
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        if round_: x, y = x * math.sqrt(1 - y * y / 2), y * math.sqrt(1 - x * x / 2)
        v.co = (x * w / 2, -bulge * (1 - (x * x + y * y) / 2), y * h / 2)
    if round_:
        for f in bm.faces:
            for l in f.loops: l[uv].uv = (l.vert.co.x / w + .5, l.vert.co.z / h + .5)
    bm.normal_update()
    if sum(f.normal.y for f in bm.faces) > 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    o = _add(bm, material, loc, rot, group, 0, 1); o["fitted"] = True; return o


def _quad(w, h, uvr, loc, rot, group, material):
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UV0")
    f = bm.faces.new([bm.verts.new(p) for p in ((-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2))])
    for l, t in zip(f.loops, ((uvr[0], uvr[1]), (uvr[2], uvr[1]), (uvr[2], uvr[3]), (uvr[0], uvr[3]))): l[uv].uv = t
    o = _add(bm, material, loc, rot, group, 0, 1); o["fitted"] = True; return o


def cut(obj, cutter):
    """Soustrait cutter (retiré du modèle) à obj : évidements, fentes, niches."""
    for o in (obj, cutter): _apply(o)
    m = obj.modifiers.new("c", "BOOLEAN"); m.object = cutter; m.solver = "EXACT"; _apply(obj)
    _parts.remove(cutter); bpy.data.objects.remove(cutter)
    b = obj.modifiers.new("b", "BEVEL"); b.width = .003; b.segments = 1; b.limit_method = "ANGLE"; b.angle_limit = math.radians(50)
    return obj


def mirror_x(objs, group=None):
    """Copie symétrique (x -> -x) des pièces données."""
    out = []
    for o in objs:
        _apply(o); me = o.data.copy(); me.transform(o.matrix_world); me.transform(Matrix.Diagonal((-1, 1, 1, 1))); me.flip_normals()
        n = bpy.data.objects.new("p", me); bpy.context.scene.collection.objects.link(n)
        n["group"] = group or o["group"]; n["fitted"] = o["fitted"]; _parts.append(n); out.append(n)
    return out


def taper(obj, fn):
    """Déforme les sommets (coordonnées monde) : fn(Vector) -> Vector. Pour les formes organiques."""
    _apply(obj); mw = obj.matrix_world; inv = mw.inverted()
    for v in obj.data.vertices: v.co = inv @ Vector(fn(mw @ v.co))
    return obj


def subdiv(obj, levels=2):
    m = obj.modifiers.new("s", "SUBSURF"); m.levels = m.render_levels = levels; _apply(obj); return obj


def _apply(o):
    if not o.modifiers: return
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me


# ---------- Finition : UV, bake, contrôle, export ----------

def _clean_flat_tris(me):
    """Redécoupe les seules faces dont le découpage par défaut donnerait un triangle d'aire nulle (sommets alignés)."""
    me.calc_loop_triangles(); bad = {t.polygon_index for t in me.loop_triangles if t.area < 1e-10}
    if not bad: return
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    bmesh.ops.triangulate(bm, faces=[bm.faces[i] for i in bad], quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges[:]); bm.to_mesh(me); bm.free()


def _anonymize(path):
    """Le FBX contient des chemins absolus : on masque le nom de session Windows (même longueur, le format binaire l'exige)."""
    user = os.path.basename(os.path.expanduser("~")).encode()
    with open(path, "rb") as f: data = f.read()
    clean = data.replace(b"\\Users\\" + user + b"\\", b"\\Users\\" + b"x" * len(user) + b"\\")
    if clean != data:
        with open(path, "wb") as f: f.write(clean)


def export_fbx(name, root, final, front="-Z"):
    """Tourne le modèle vers l'avant du jeu et l'écrit. Les faces de plus de 4 côtés sont découpées ici :
    Unity jette celles que son propre découpage juge croisées, ce qui laisserait des trous."""
    turn = Matrix.Rotation(math.pi, 4, "Z") if front == "-Z" else Matrix()
    for o in final:
        if any(len(p.vertices) > 4 for p in o.data.polygons):
            t = o.modifiers.new("t", "TRIANGULATE"); t.min_vertices = 5; t.ngon_method = "BEAUTY"
            with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]): bpy.ops.object.modifier_apply(modifier="t")
        o.data.transform(turn); o.location = turn @ o.location
    bpy.ops.object.select_all(action="DESELECT")
    for o in [root, *final]: o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
                             bake_space_transform=True, axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE", use_mesh_modifiers=False, bake_anim=False, object_types={"EMPTY", "MESH"})
    _anonymize(os.path.join(OUT, name + ".fbx"))


def finish(name, pivots=None, budget=12000, front="-Z", mask=1024, size=None):
    """Assemble, déplie, bake, contrôle et exporte. pivots = {groupe: (x,y,z)} pour les pièces mobiles.
    front='-Z' : poste ou décor (regarde le joueur) ; front='+Z' : personnage. size=(x,y,z) : encombrement attendu (contrôle)."""
    if ONLY and ONLY != name: return
    pivots = pivots or {}; groups = sorted({o["group"] for o in _parts}); problems = []
    for o in _parts:
        _apply(o); me = o.data; me.transform(o.matrix_world); o.matrix_world = Matrix()
        bm = bmesh.new(); bm.from_mesh(me)
        uv = bm.loops.layers.uv.get("UV0") or bm.loops.layers.uv.new("UV0")
        gi = bm.faces.layers.int.get("grp") or bm.faces.layers.int.new("grp")
        bm.normal_update()
        for f in bm.faces:
            f[gi] = groups.index(o["group"]); f.smooth = True
            if o["fitted"]: continue
            n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
            for l in f.loops:
                c = l.vert.co; l[uv].uv = (c.y, c.z) if ax == 0 else (c.x, c.z) if ax == 1 else (c.x, c.y)
        for extra in [l for l in bm.loops.layers.uv if l.name != "UV0"]: bm.loops.layers.uv.remove(extra)
        bm.to_mesh(me); bm.free()
    bpy.ops.object.select_all(action="DESELECT")
    for o in _parts: o.select_set(True)
    ob = _parts[0]; bpy.context.view_layer.objects.active = ob
    if len(_parts) > 1: bpy.ops.object.join()
    ob.name = ob.data.name = "SM_" + name; me = ob.data
    _clean_flat_tris(me)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(42))
    w = ob.modifiers.new("w", "WEIGHTED_NORMAL"); w.keep_sharp = True; w.weight = 60; bpy.ops.object.modifier_apply(modifier="w")
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    lo = [min(v.co[i] for v in me.vertices) for i in range(3)]; hi = [max(v.co[i] for v in me.vertices) for i in range(3)]
    if tris > budget: problems.append(f"triangles {tris} > budget {budget}")
    if size and any((hi[i] - lo[i]) > size[i] * 1.02 for i in range(3)): problems.append(f"encombrement {[round(hi[i]-lo[i],3) for i in range(3)]} > {size}")
    if any(p.area < 1e-10 for p in me.polygons): problems.append(f"{sum(p.area < 1e-10 for p in me.polygons)} faces nulles")

    img = None
    if not QUICK:
        me.uv_layers.new(name="UV1"); me.uv_layers["UV1"].active = True
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.003, area_weight=.3)
        bpy.ops.uv.pack_islands(margin=.004, rotate=True); bpy.ops.object.mode_set(mode="OBJECT")
        img = _bake(ob, name, mask)
        me.uv_layers["UV0"].active = True; me.uv_layers["UV0"].active_render = True

    # Séparation des groupes, pivots, orientation.
    os.makedirs(OUT, exist_ok=True); os.makedirs(BLEND, exist_ok=True); os.makedirs(PREVIEW, exist_ok=True)
    root = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(root)
    final = _split(ob, groups, pivots, root)
    _preview(name, final, img, lo, hi)
    if not QUICK:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BLEND, name + ".blend"), compress=True)
        export_fbx(name, root, final, front)
    rep = {"name": name, "tris": tris, "budget": budget, "bounds": [[round(x, 3) for x in lo], [round(x, 3) for x in hi]], "groups": groups,
           "materials": [m.name for m in me.materials] if me.users else sorted({m.name for o in final for m in o.data.materials}), "problems": problems, "quick": QUICK}
    print("NP_REPORT " + json.dumps(rep, ensure_ascii=False)); return rep


def _split(ob, groups, pivots, root):
    final = []
    for i, g in enumerate(groups):
        o = ob.copy(); o.data = ob.data.copy(); o.name = o.data.name = g; bpy.context.scene.collection.objects.link(o)
        bm = bmesh.new(); bm.from_mesh(o.data); gi = bm.faces.layers.int["grp"]
        # Les normales pondérées sont des attributs de coin : la suppression de faces les conserve.
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[gi] != i], context="FACES"); bm.faces.layers.int.remove(gi); bm.to_mesh(o.data); bm.free()
        used = sorted({p.material_index for p in o.data.polygons}); keep = [o.data.materials[k] for k in used]; remap = {k: n for n, k in enumerate(used)}
        idx = [remap[p.material_index] for p in o.data.polygons]; o.data.materials.clear()
        for m in keep: o.data.materials.append(m)
        o.data.polygons.foreach_set("material_index", idx)
        p = Vector(pivots.get(g, (0, 0, 0))); o.data.transform(Matrix.Translation(-p)); o.location = p; o.parent = root
        final.append(o)
    bpy.data.objects.remove(ob); return final


def _light(samples):
    """Cycles sur CPU avec THREADS fils : jamais de pic de charge."""
    s = bpy.context.scene; s.render.engine = "CYCLES"; s.cycles.device = "CPU"
    s.render.threads_mode = "FIXED"; s.render.threads = THREADS
    s.cycles.samples = samples; s.cycles.use_denoising = False; return s


def _bake(ob, name, res):
    import numpy as np
    s = _light(48 // PASSES); img = bpy.data.images.new(f"T_{name}_Mask", res, res, alpha=False); img.colorspace_settings.name = "Non-Color"
    work = bpy.data.images.new("passe", res, res, alpha=False, float_buffer=True); work.colorspace_settings.name = "Non-Color"
    m = bpy.data.materials.new("bake"); m.use_nodes = True; t = m.node_tree; N, L = t.nodes, t.links; N.clear()
    out = N.new("ShaderNodeOutputMaterial"); em = N.new("ShaderNodeEmission"); comb = N.new("ShaderNodeCombineColor"); L.new(comb.outputs[0], em.inputs[0]); L.new(em.outputs[0], out.inputs[0])
    def ao(d):
        a = N.new("ShaderNodeAmbientOcclusion"); a.samples = 8; a.inputs["Distance"].default_value = d; return a.outputs["AO"]
    def math_(op, a, b=None, clamp=True):
        n = N.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: L.new(v, n.inputs[i])
        return n.outputs[0]
    L.new(ao(.25), comb.inputs[0])
    bev = N.new("ShaderNodeBevel"); bev.samples = 8; bev.inputs["Radius"].default_value = .008
    geo = N.new("ShaderNodeNewGeometry"); dot = N.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
    L.new(bev.outputs[0], dot.inputs[0]); L.new(geo.outputs["True Normal"], dot.inputs[1])
    near = ao(.02); edge = math_("MULTIPLY", math_("SUBTRACT", 1.0, dot.outputs["Value"]), 7.0)
    L.new(math_("MULTIPLY", edge, math_("POWER", near, 3.0)), comb.inputs[1])        # arêtes saillantes seulement
    L.new(math_("SUBTRACT", 1.0, math_("POWER", ao(.06), 1.5)), comb.inputs[2])      # creux = saleté
    tex = N.new("ShaderNodeTexImage"); tex.image = work; N.active = tex
    old = list(ob.data.materials); idx = [p.material_index for p in ob.data.polygons]
    for i in range(len(old)): ob.data.materials[i] = m
    total = np.zeros(res * res * 4, np.float32); buf = np.empty_like(total)
    for k in range(PASSES):
        s.cycles.seed = 101 * k + 1; bpy.ops.object.bake(type="EMIT", margin=6, use_clear=True)
        work.pixels.foreach_get(buf); total += buf / PASSES; time.sleep(PAUSE)
    img.pixels.foreach_set(total); img.update(); bpy.data.images.remove(work)
    for i, o in enumerate(old): ob.data.materials[i] = o
    ob.data.polygons.foreach_set("material_index", idx)
    os.makedirs(OUT, exist_ok=True); img.filepath_raw = os.path.join(OUT, f"T_{name}_Mask.png"); img.file_format = "PNG"; img.save(); return img


def _preview(name, objs, img, lo, hi):
    """Planche de contrôle 2x2 dans Temp/ArtPreviews/<Nom>.png : 3/4 gauche, face, 3/4 droit-haut, dos."""
    import numpy as np
    s = _light(8 if QUICK else 16); s.cycles.use_denoising = True; s.cycles.denoiser = "OPENIMAGEDENOISE"; s.cycles.denoising_use_gpu = False; s.render.film_transparent = False; s.view_settings.view_transform = "AgX"
    if img:
        for m in {m for o in objs for m in o.data.materials}:
            if m.name.split(".")[0] in ("M_Decal", "M_Neon", "M_ScreenRadar", "M_ScreenFire"): continue
            t = m.node_tree; b = t.nodes["Principled BSDF"]; c = tuple(b.inputs["Base Color"].default_value)
            uv = t.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UV1"; tx = t.nodes.new("ShaderNodeTexImage"); tx.image = img; t.links.new(uv.outputs[0], tx.inputs[0])
            sp = t.nodes.new("ShaderNodeSeparateColor"); t.links.new(tx.outputs[0], sp.inputs[0])
            mx = t.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[6].default_value = c; mx.inputs[7].default_value = (.4, .39, .36, 1)
            nz = t.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 40; gt = t.nodes.new("ShaderNodeMath"); gt.operation = "MULTIPLY"
            t.links.new(sp.outputs[1], gt.inputs[0]); t.links.new(nz.outputs[0], gt.inputs[1]); t.links.new(gt.outputs[0], mx.inputs[0]); t.links.new(mx.outputs[2], b.inputs["Base Color"])
    ctr = (Vector(lo) + Vector(hi)) / 2; rad = (Vector(hi) - Vector(lo)).length / 2
    extra = []
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, min(lo[2], 0) - .001)); extra.append(bpy.context.object)
    fm = bpy.data.materials.new("sol"); fm.use_nodes = True; fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.12, .12, .12, 1); extra[0].data.materials.append(fm)
    wd = bpy.data.worlds.new("w"); s.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.35, .37, .4, 1); wd.node_tree.nodes["Background"].inputs[1].default_value = .6
    for v, e in (((-1.2, -1.6, 2), 90), ((1.8, -.6, 1.4), 35), ((0, 2, 1.6), 45)):
        l = bpy.data.lights.new("l", "AREA"); l.energy = e * rad * rad; l.size = rad * 1.2; lo_ = bpy.data.objects.new("l", l); lo_.location = ctr + Vector(v) * rad * 1.6
        lo_.rotation_euler = (ctr - lo_.location).to_track_quat("-Z", "Y").to_euler(); s.collection.objects.link(lo_); extra.append(lo_)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(cam); s.camera = cam; extra.append(cam); cam.data.lens = 60
    W, H = (520, 424) if QUICK else (760, 620); s.render.resolution_x, s.render.resolution_y = W, H; tiles = []
    for i, v in enumerate(((-.75, -1, .45), (0, -1, .08), (.7, -1, 1.0), (.8, 1, .5))):
        d = Vector(v).normalized(); cam.location = ctr + d * rad * 4.3; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        f = os.path.join(PREVIEW, f"_{name}_{i}.png"); s.render.filepath = f; bpy.ops.render.render(write_still=True); time.sleep(.3)
        im = bpy.data.images.load(f); im.colorspace_settings.name = "Non-Color"; a = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(a); tiles.append(a.reshape(H, W, 4)); bpy.data.images.remove(im); os.remove(f)
    sheet = np.vstack([np.hstack(tiles[2:]), np.hstack(tiles[:2])]); im = bpy.data.images.new("sheet", W * 2, H * 2); im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(sheet.ravel()); im.filepath_raw = os.path.join(PREVIEW, name + ".png"); im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)
    for o in extra: bpy.data.objects.remove(o)
