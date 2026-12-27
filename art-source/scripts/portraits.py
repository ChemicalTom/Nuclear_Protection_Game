"""Portraits des personnages pour le lobby : un par équipe, fond transparent.
Lit art-source/blender/<Nom>.blend et les couleurs d'équipe de np_rig. Sortie : Assets/_Game/Art/Portraits/P_<Nom>_<Equipe>.png
Usage : blender -b --factory-startup --python-exit-code 1 --python art-source/scripts/portraits.py -- [--only Nom]"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
import np_lib as n, np_rig as g

NOMS = ["Officer", "GasMask", "Soldier"]; L, H = 256, 288
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SORTIE = os.path.join(n.ROOT, "Assets", "_Game", "Art", "Portraits")
POSE = {"Head": (0, 0, 10), "LeftUpperArm": (0, 0, 0)}


def portrait(nom):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(n.BLEND, nom + ".blend"))
    s = n._light(24); s.cycles.use_denoising = True; s.cycles.denoiser = "OPENIMAGEDENOISE"; s.cycles.denoising_use_gpu = False
    s.view_settings.view_transform = "AgX"; s.render.film_transparent = True; s.render.image_settings.color_mode = "RGBA"
    w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True; f = w.node_tree.nodes["Background"]; f.inputs[0].default_value = (.35, .42, .4, 1); f.inputs[1].default_value = .7
    for v, e in (((-1.6, -2.4, 3.0), 120), ((2.2, -1.2, 2), 40), ((.8, 2.4, 2.8), 140)):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA")); l.data.energy = e; l.data.size = 1.2; l.location = v
        l.rotation_euler = (Vector((0, 0, 1.5)) - Vector(v)).to_track_quat("-Z", "Y").to_euler(); s.collection.objects.link(l)
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); c.data.lens = 85; c.location = (-1.05, -3.0, 1.66); c.rotation_euler = (Vector((0, 0, 1.52)) - c.location).to_track_quat("-Z", "Y").to_euler()
    c.data.sensor_fit = "VERTICAL"; c.data.sensor_height = 24; s.collection.objects.link(c); s.camera = c
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = L, H, 100
    # Pas de métadonnées : Blender y écrirait le chemin du fichier, donc le nom d'utilisateur (dépôt public).
    for k in dir(s.render):
        if k.startswith("use_stamp"): setattr(s.render, k, False)
    ob = bpy.data.objects["Body"]; m = ob.data.materials[0]; g.poser(next(o for o in bpy.data.objects if o.type == "ARMATURE"), POSE)
    for eq, cols in (("Radar", g.BLEU), ("Tir", g.OLIVE)):
        for k, col in zip(("Uniforme", "Ecusson"), cols): m.node_tree.nodes[k].inputs[7].default_value = tuple(2 * g.lin(col)) + (1,)
        s.render.filepath = os.path.join(SORTIE, f"P_{nom}_{eq}.png"); bpy.ops.render.render(write_still=True); print("NP_PORTRAIT", s.render.filepath)


os.makedirs(SORTIE, exist_ok=True)
for nom in NOMS:
    if "--only" not in ARGS or ARGS[ARGS.index("--only") + 1] == nom: portrait(nom)
