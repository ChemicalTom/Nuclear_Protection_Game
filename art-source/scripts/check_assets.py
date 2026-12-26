"""Contrôle les FBX réellement livrés au jeu (pas les sources) : nom, groupes, triangles, échelle, UV, matériaux, masque.
Usage : blender -b --factory-startup --python-exit-code 1 --python art-source/scripts/check_assets.py -- [--only Nom] [--list]
Code de sortie 1 si un modèle est en défaut ou manquant. --list réécrit docs/game/asset-list.md."""
import os, sys
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
MODELS = os.path.join(ROOT, "Assets", "_Game", "Art", "Models")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ONLY = ARGS[ARGS.index("--only") + 1] if "--only" in ARGS else None
LIMBS = {"LeftArm", "RightArm", "LeftLeg", "RightLeg"}
# nom : (catégorie, script, budget de triangles, groupes obligatoires en plus de Main, encombrement maximal x, y, z)
SPEC = {
    "RadarConsole": ("Poste", "gen_consoles.py", 22000, {"Indicator"}, (1.7, .9, 1.6)),
    "FireConsole": ("Poste", "gen_consoles.py", 22000, {"Indicator"}, (1.7, .9, 1.6)),
    "RegistryCabinet": ("Poste", "gen_desk_stations.py", 14000, {"Indicator"}, (.85, .6, 1.4)),
    "PhoneStand": ("Poste", "gen_desk_stations.py", 16000, {"Indicator"}, (.65, .6, 1.35)),
    "BriefcaseTable": ("Poste", "gen_desk_stations.py", 14000, {"Indicator"}, (1.1, .8, 1.0)),
    "KeyPost": ("Poste", "gen_locks.py", 10000, {"Indicator"}, (.45, .5, 1.2)),
    "NuclearLock": ("Poste", "gen_locks.py", 12000, {"Indicator"}, (.45, .5, 1.25)),
    "FuseBox": ("Poste", "gen_locks.py", 14000, {"Indicator", "Conduit"}, (.7, .4, 3.05)),
    "BlastDoor": ("Structure", "gen_structure.py", 26000, {"Wheel"}, (2.9, .45, 2.45)),
    "NeonFixture": ("Structure", "gen_structure.py", 5000, {"Tube"}, (1.4, .4, .16)),
    "PipeRun": ("Structure", "gen_structure.py", 9000, set(), (2.55, .65, .6)),
    "CableTray": ("Structure", "gen_structure.py", 9000, set(), (2.55, .65, .6)),
    "ClockHousing": ("Décor", "gen_props.py", 3000, set(), (1.6, .15, 1.1)),
    "WallSign": ("Décor", "gen_props.py", 1500, set(), (1.3, .1, .55)),
    "VentGrille": ("Décor", "gen_props.py", 4000, set(), (.8, .2, .75)),
    "JunctionBox": ("Décor", "gen_props.py", 5000, set(), (.4, .2, 1.4)),
    "Extinguisher": ("Décor", "gen_props.py", 7000, set(), (.4, .35, .8)),
    "EmergencyLight": ("Décor", "gen_props.py", 4000, {"Indicator"}, (.35, .3, .35)),
    "Loudspeaker": ("Décor", "gen_props.py", 5000, set(), (.5, .5, .8)),
    "PosterFrame": ("Décor", "gen_props.py", 1500, set(), (1.2, .1, 1.0)),
    "Soldier": ("Personnage", "gen_soldier.py", 26000, LIMBS, (.9, .6, 1.9)),
}


def known_materials():
    """Noms de surfaces reconnus par le jeu : la liste MATS de np_lib, seule référence."""
    sys.path.insert(0, HERE); import np_lib
    return {"M_" + n for n in np_lib.MATS}


def check(name, mats):
    cat, script, budget, groups, size = SPEC[name]; bad = []; fbx = os.path.join(MODELS, name + ".fbx"); mask = os.path.join(MODELS, f"T_{name}_Mask.png")
    if not os.path.exists(fbx): return 0, ["FBX absent"]
    if not os.path.exists(mask): bad.append("masque absent")
    else:
        im = bpy.data.images.load(mask); w, h = im.size
        if w != h or w & (w - 1): bad.append(f"masque {w}x{h}")
        px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px)
        if px.reshape(-1, 4)[:, :3].std(0).min() < .005: bad.append("masque uniforme (bake raté)")
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete()
    bpy.ops.import_scene.fbx(filepath=fbx, use_custom_normals=True); bpy.context.view_layer.update()
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]; have = {o.name.split(".")[0] for o in obs}; tris = 0; pts = []
    if have != groups | {"Main"}: bad.append(f"groupes {sorted(have)}, attendu {sorted(groups | {'Main'})}")
    for o in obs:
        me = o.data; me.calc_loop_triangles(); tris += len(me.loop_triangles); s = o.matrix_world.to_scale()
        if any(abs(x - 1) > .001 for x in s): bad.append(f"{o.name} : échelle {tuple(round(x, 3) for x in s)}")
        unknown = {m.name.split(".")[0] if m else "aucun" for m in me.materials} - mats
        if unknown: bad.append(f"{o.name} : matériaux inconnus {sorted(unknown)}")
        if "Indicator" == o.name.split(".")[0] and len(me.materials) != 1: bad.append("Indicator : un seul matériau attendu")
        if len(me.uv_layers) != 2: bad.append(f"{o.name} : {len(me.uv_layers)} jeux d'UV, 2 attendus")
        else:
            uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[1].data.foreach_get("uv", uv)
            if uv.min() < -.001 or uv.max() > 1.001: bad.append(f"{o.name} : UV du masque hors 0..1")
        area = np.empty(len(me.loop_triangles), np.float32); me.loop_triangles.foreach_get("area", area)
        if (area < 1e-11).any(): bad.append(f"{o.name} : {(area < 1e-11).sum()} triangles nuls")
        co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co)
        if not np.isfinite(co).all(): bad.append(f"{o.name} : sommets invalides")
        pts.append(np.c_[co.reshape(-1, 3), np.ones(len(me.vertices))] @ np.array(o.matrix_world).T[:, :3])
    if tris > budget: bad.append(f"{tris} triangles > {budget}")
    p = np.vstack(pts); dim = p.max(0) - p.min(0)
    if (dim > np.array(size)).any(): bad.append(f"encombrement {dim.round(2).tolist()} > {size}")
    return tris, bad


def main():
    mats = known_materials(); rows = []; fail = 0
    for name in SPEC:
        if ONLY and ONLY != name: continue
        tris, bad = check(name, mats); fail += bool(bad); rows.append((name, tris))
        print(f"NP_CHECK {'KO' if bad else 'ok'} {name:16s} {tris:6d}/{SPEC[name][2]} {' ; '.join(bad)}")
    extra = {f[:-4] for f in os.listdir(MODELS) if f.endswith(".fbx")} - set(SPEC)
    if extra: fail += 1; print("NP_CHECK KO fichiers non déclarés :", sorted(extra))
    print(f"NP_CHECK total : {len(rows)} modèles, {sum(t for _, t in rows)} triangles, {fail} en défaut")
    if "--list" in ARGS and not ONLY:
        with open(os.path.join(ROOT, "docs", "game", "asset-list.md"), "w", encoding="utf8", newline="\n") as f:
            f.write("# Liste des modèles\n\nFichier généré par `check_assets.py --list`, ne pas modifier à la main.\n\n| Nom | Catégorie | Statut | Source | Licence | Triangles | Fichier |\n|---|---|---|---|---|---|---|\n")
            for n, t in rows: f.write(f"| {n} | {SPEC[n][0]} | {'intégré' if t else 'à faire'} | Blender maison, `{SPEC[n][1]}` | projet | {t} | `Art/Models/{n}.fbx` |\n")
    if fail: sys.exit(1)


if __name__ == "__main__": main()
