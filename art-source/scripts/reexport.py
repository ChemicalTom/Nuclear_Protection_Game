"""Réécrit les FBX depuis les .blend déjà terminés, sans refaire les rendus (utile si seuls les réglages d'export changent).
Usage : blender -b --factory-startup --python-exit-code 1 --python art-source/scripts/reexport.py -- [--only Nom]"""
import glob, os, sys
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import np_lib as L

for path in sorted(glob.glob(os.path.join(L.BLEND, "*.blend"))):
    name = os.path.splitext(os.path.basename(path))[0]
    if name == "Calibration" or (L.ONLY and L.ONLY != name): continue
    bpy.ops.wm.open_mainfile(filepath=path)
    root = bpy.data.objects[name]; final = [o for o in root.children_recursive if o.type == "MESH"]
    L.export_fbx(name, root, final)
    print("NP_EXPORT", name, len(final), "objets", flush=True)
