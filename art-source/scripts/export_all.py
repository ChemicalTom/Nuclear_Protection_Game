"""Régénère tous les modèles (FBX, masque, .blend, aperçu) puis les contrôle.
Usage : python art-source/scripts/export_all.py [chemin de blender.exe]
Deux Blender à la fois, bridés par np_lib (2 fils chacun) : le PC s'éteint quand les rendus le poussent à fond."""
import glob, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = sys.argv[1] if len(sys.argv) > 1 else r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
SKIP = {"gen_surfaces.py", "gen_decals.py", "gen_calibration.py"}   # textures et étalon : à lancer à part


def run(script, *args):
    r = subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "--python", os.path.join(HERE, script), "--", *args],
                       capture_output=True, text=True, encoding="utf8", errors="replace")
    keep = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith(("NP_REPORT", "NP_CHECK")) or "Error" in l]
    return script, r.returncode, keep


if __name__ == "__main__":
    scripts = sorted(os.path.basename(p) for p in glob.glob(os.path.join(HERE, "gen_*.py")) if os.path.basename(p) not in SKIP)
    with ThreadPoolExecutor(2) as ex: results = list(ex.map(run, scripts))
    results.append(run("check_assets.py", "--list"))
    for script, code, lines in results: print(f"== {script} : {'ok' if code == 0 else 'ECHEC'}", *lines, sep="\n")
    sys.exit(any(code for _, code, _ in results))
