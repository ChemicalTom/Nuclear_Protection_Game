"""Deux personnages au choix : Officer (militaire au béret) et GasMask (opérateur au masque à gaz).

Point de départ : `art-source/blender/<Nom>_source.blend` (corps généré par Tripo puis nettoyé, tête, sac et radio faits maison).
Ces sources sont locales (non versionnées) : sans elles le script s'arrête sans rien changer, les FBX du dépôt restent valables.
`--reprise` : repart de la dernière cuisson (réglage des couleurs en quelques secondes).
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tempfile
import bpy, bmesh
import numpy as np
import np_lib as n, np_rig as r

CACHE = os.path.join(tempfile.gettempdir(), "np_cuisson"); os.makedirs(CACHE, exist_ok=True)
SPEC = {
    "Officer": dict(budget=26000, articulations=dict(Hips=(0, .01, .97), Spine=(0, .02, 1.08), Chest=(0, .02, 1.22), Head=(0, .015, 1.51), UpperArm=(.205, .005, 1.43), Forearm=(.31, -.012, 1.17), Hand=(.376, -.05, .95),
                    Thigh=(.10, .005, .93), Shin=(.112, -.008, .50), Foot=(.121, .03, .10), Toes=(.134, -.095, .03))),
    "GasMask": dict(budget=26000, articulations=dict(Hips=(0, .01, .97), Spine=(0, .02, 1.08), Chest=(0, .02, 1.22), Head=(0, .015, 1.51), UpperArm=(.21, .005, 1.42), Forearm=(.326, -.012, 1.16), Hand=(.366, -.05, .95),
                    Thigh=(.105, .005, .93), Shin=(.131, .0, .50), Foot=(.134, .03, .10), Toes=(.146, -.09, .03))),
}


def tri(o): return sum(len(p.vertices) - 2 for p in o.data.polygons)


def seul(o): bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o


def reduire(o, nb):
    t = tri(o)
    if t > nb: seul(o); m = o.modifiers.new("d", "DECIMATE"); m.ratio = nb / t; m.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier="d")


def cuire(nom):
    """Modèle fin -> modèle de jeu + poids + atlas + cuissons brutes, gardés dans le cache."""
    bpy.ops.wm.open_mainfile(filepath=os.path.join(n.BLEND, nom + "_source.blend")); S = SPEC[nom]; T, O = bpy.data.objects["TripoBody"], bpy.data.objects["OurParts"]
    fin = T.copy(); fin.data = T.data.copy(); bpy.context.scene.collection.objects.link(fin); fin.name = "Fin"; fin.data.shade_smooth()
    bm = bmesh.new(); bm.from_mesh(O.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.to_mesh(O.data); bm.free()
    fin.hide_render = True       # sinon il fait de l'ombre au modèle léger pendant les cuissons (veines sur le tissu)
    fin.hide_set(True); seul(O); bpy.ops.mesh.separate(type="LOOSE"); P = [o for o in bpy.context.scene.objects if o.type == "MESH" and o not in (T, fin)]
    nb = np.array([tri(o) for o in P], float); lo, hi = 0, 1000.
    for _ in range(50):       # chaque pièce reçoit une part de triangles selon sa taille
        a = (lo + hi) / 2; t = np.minimum(nb, np.maximum(16, a * nb ** .62)); lo, hi = (a, hi) if t.sum() < S["budget"] * .42 else (lo, a)
    for o, k in zip(P, t): reduire(o, int(k))
    reduire(T, S["budget"] - sum(tri(o) for o in P) - 200)
    seul(P[0]); [o.select_set(True) for o in P]; bpy.ops.object.join(); O = bpy.context.view_layer.objects.active
    for o, v in ((T, 0), (O, 1)): a = o.data.attributes.new("piece", "INT", "FACE"); a.data.foreach_set("value", np.full(len(o.data.polygons), v, np.int32))
    seul(T); O.select_set(True); bpy.ops.object.join(); ob = T; ob.name = "Body"; me = ob.data
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.dissolve_degenerate(bm, dist=.0001, edges=bm.edges); bmesh.ops.triangulate(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    for a in [a.name for a in me.attributes if a.data_type == "FLOAT_COLOR" or a.data_type == "BYTE_COLOR"]: me.attributes.remove(me.attributes[a])
    me.shade_smooth(); me.set_sharp_from_angle(angle=.9)
    # bras : ce qui est relié à la main sans passer par le torse
    c = r.verts(me); e = r.aretes(me); br = np.zeros(len(c), np.int8)
    for sx in (1, -1):
        x = c[:, 0] * sx; ok = x > np.where(c[:, 2] > 1.10, .188, .20); vu = ok & (x > .36) & (c[:, 2] < 1.0); av = 0
        while vu.sum() != av: av = vu.sum(); a = vu[e[:, 0]] | vu[e[:, 1]]; vu[e[a].ravel()] = True; vu &= ok
        br[vu] = sx
    J = r.articulations(S["articulations"])
    W = r.poids(me, J, br, rigide=lambda lo, hi, m: "Head" if lo[2] > 1.468 and m != "M_Hose" else "Chest" if lo[2] > 1.02 and m not in ("M_Uniform", "M_Vest", "M_Hood", "M_Knit", "M_Hose") and lo[2] < 1.43 and hi[0] - lo[0] < .5 else None,
                tuyau=lambda lo, hi, m: m == "M_Hose")
    r.deplier(ob, W); F = r.Four(ob); print("NP", nom, "triangles", tri(ob), "atlas rempli %.2f" % F.vu.mean(), flush=True)
    d = dict(vu=F.vu, alb=F.entree("Base Color"), rug=F.entree("Roughness")[..., 0], met=F.entree("Metallic")[..., 0], lieu=F.lieu(), ao=F.ombre())
    nomsm = [m.name.split(".")[0] for m in F.mats]; it = iter(range(len(F.mats)))
    code = {"M_Uniform": (1, 0, 0), "M_Hood": (1, 0, 0), "M_Patch": (0, 1, 0)}
    d["zones"] = F.emettre(lambda t, b: code.get(nomsm[next(it)], (0, 0, 0))); it = iter(range(len(F.mats)))
    d["tripo"] = F.emettre(lambda t, b: (1, 1, 1) if nomsm[next(it)] == nomsm[0] else (0, 0, 0))[..., 0]
    fin.hide_set(False); d["nrm"] = F.relief({0: fin}); bpy.data.objects.remove(fin)
    np.savez(os.path.join(CACHE, nom + ".npz"), W=W, **{k: v.astype(np.float32) for k, v in d.items()}); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(CACHE, nom + ".blend"))


def teinte(alb):
    """Zones bleues de l'image d'origine -> (uniforme, écusson)."""
    p = r.srgb(np.clip(alb, 0, 1) ** (1 / 1.35)); R, G, B = np.moveaxis(p, -1, 0); mx, mn = p.max(-1), p.min(-1); d = np.maximum(mx - mn, 1e-5); sat = d / np.maximum(mx, 1e-5)
    h = np.where(mx == B, 4 + (R - G) / d, np.where(mx == G, 2 + (B - R) / d, ((G - B) / d) % 6)) / 6; ch = r.lisse(.44, .48, h) * (1 - r.lisse(.66, .70, h))
    ec = ch * r.lisse(.36, .44, sat) * r.lisse(.46, .54, mx); return ch * r.lisse(.16, .24, sat) * r.lisse(.12, .18, mx) * (1 - ec), ec


def finir(nom):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(CACHE, nom + ".blend")); D = dict(np.load(os.path.join(CACHE, nom + ".npz"))); S = SPEC[nom]; ob = bpy.data.objects["Body"]
    J = r.articulations(S["articulations"]); alb, P = D["alb"], D["lieu"]; mu, mp = teinte(alb); t = D["tripo"] > .5
    mu = np.where(t, mu, D["zones"][..., 0]); mp = np.where(t, mp, D["zones"][..., 1]); vu = D["vu"] > .5
    L = alb.max(-1); ru = np.median(alb[(mu > .9) & vu & t], 0); rp = np.median(alb[(mp > .9) & vu & t], 0); print("NP réf", r.srgb(ru).round(2), r.srgb(rp).round(2))
    alb, mu, mp, rug, met, ao, nrm = retouches(nom, D, alb, mu, mp, ru, rp, t, vu)
    im = r.textures(nom, alb, mu, mp, ru, rp, nrm, ao, rug, met); m = r.materiau(ob, nom, im, *r.BLEU); rig = r.squelette(ob, J, D["W"])
    r.apercu(nom, rig, m)
    return r.exporter(nom, ob, rig, J, S["budget"], (1.0, .70, 1.95))


def boucher(m, vu, tours=5, bas=.30, haut=.55):
    """Bouche les petits trous d'une zone sans déborder des îlots de l'atlas."""
    v = vu.astype(np.float32); return np.maximum(m, r.lisse(bas, haut, r.flou(m * v, tours) / np.maximum(r.flou(v, tours), 1e-3))) * v


def retouches(nom, D, alb, mu, mp, ru, rp, t, vu):
    """Remet au propre, en 3D, ce que la génération a laissé brouillon : brassard, écussons, reflets peints, boucles."""
    lu = ru.max(); P = D["lieu"]; x, y, z = np.moveaxis(P, -1, 0); L = alb.max(-1); mn = alb.min(-1); sat = (L - mn) / np.maximum(L, 1e-5); J = r.articulations(SPEC[nom]["articulations"]); rug = np.where(t, .84, D["rug"]); met = D["met"].copy()
    bleu = alb[..., 2] / np.maximum(alb[..., 0], 1e-4); bras = np.abs(x) > .188 + np.clip(1.34 - z, 0, 1) * .35      # plis sombres : même tissu que le reste
    drap = ((bras & (z > .985)) | ((z > .885) & (z < 1.0) & (np.abs(x) < .2))) & (bleu > 1.08) if nom == "Officer" else (z > .47) & (bleu > 1.25) & (L > .012) & ~(bras & (z < .99))
    manches = t & bras & (z > (.985 if nom == "Officer" else 1.065)) & (z < 1.47) & (mp < .1) & (mu < .6); drap |= manches; alb = np.where(manches[..., None], ru * np.clip(L / lu, .78, 1.1)[..., None], alb); L = alb.max(-1)
    mu = np.where(t, boucher(np.where(drap & (mp < .1), 1., mu), vu & t), mu)
    def tissu(z_): nonlocal alb, mu, mp; k = z_[..., None]; alb = alb * (1 - k) + k * ru * np.clip(L / lu, .7, 1.15)[..., None] * (L < 1.4 * lu)[..., None] + k * ru * (L >= 1.4 * lu)[..., None]; mu = np.maximum(mu, z_); mp = mp * (1 - z_)
    for s, sx in (("Left", 1), ("Right", -1)):
        S, E, H = (np.array(J[s + k]) for k in ("UpperArm", "Forearm", "Hand")); u = (E - S) / np.linalg.norm(E - S); d = P - S; q = d @ u; e = d - q[..., None] * u; rayon = np.linalg.norm(e, axis=-1)
        haut = t & (x * sx > .17) & (rayon < np.where(q < .09, .14, .095)) & (x * sx > .188 + np.clip(1.34 - z, 0, 1) * .35) & (q > -.03) & (q < .30); band = np.zeros_like(q)
        if sx > 0:
            m = haut & (mp > .5) & (z < 1.345); q0, q1 = np.percentile(q[m], (3, 97)); print("  brassard %.3f..%.3f" % (q0, q1)); q0, q1 = max(q0, q1 - .10), q1
            band = haut * r.lisse(q0 - .003, q0 + .001, q) * r.lisse(q1 + .003, q1 - .001, q)
        else: q0 = .095
        manche = haut * r.lisse(-.02, .0, q) * r.lisse(.29, .27, q); tissu(manche * (mp > .02).astype(np.float32))
        v = (q - (q0 - .046)) / .033; lat = (y - S[1] - .004) / .027; ecu = haut * (e[..., 0] * sx > .0)                      # écu : haut droit, pointe en bas
        b = np.maximum(np.maximum(np.abs(lat), -v), np.where(v > .1, np.abs(lat) + (v - .1) * .95, 0)); ins = ecu * r.lisse(1.05, .98, b); fond = ecu * r.lisse(.84, .78, b)
        chev = fond * np.maximum(r.lisse(.13, .08, np.abs(v + .35 - np.abs(lat) * .5)), r.lisse(.13, .08, np.abs(v - .05 - np.abs(lat) * .5)))
        p = np.maximum(band, fond * (1 - chev)); bord = np.clip(ins - fond, 0, 1) + chev; omb = np.clip(L / np.maximum(r.flou(L, 6), 1e-4), .85, 1.1)
        cout = band * np.maximum(r.lisse(.0035, .001, np.abs(q - q0 - .007)), r.lisse(.0035, .001, np.abs(q - q1 + .007))) if sx > 0 else 0 * q
        alb = alb * (1 - p - bord)[..., None] + p[..., None] * rp * (omb * (1 - .35 * cout))[..., None] + bord[..., None] * np.array((.018, .022, .03)); mp = np.maximum(mp * (1 - bord), p); mu = mu * (1 - np.clip(p + bord, 0, 1)); rug = np.where(p + bord > .5, .78, rug)
    if True:                  # barrette de poitrine
        cx, cz = (-.080, 1.390) if nom == "Officer" else (-.080, 1.360)
        zone = t & (np.abs(x - cx) < .045) & (np.abs(z - cz) < .040) & (y < -.08); vest = np.median(alb[t & (np.abs(x) < .12) & (z > 1.15) & (z < 1.35) & (y < -.08) & (mp < .1)], 0) if nom == "Officer" else ru
        k = (zone * (mp > .03))[..., None]; alb = alb * (1 - k) + k * vest; mp = mp * (1 - k[..., 0]); mu = mu if nom == "Officer" else np.maximum(mu, k[..., 0])
        k = zone * r.lisse(.0275, .026, np.abs(x - cx)) * r.lisse(.0125, .011, np.abs(z - cz)); alb = alb * (1 - k[..., None]) + k[..., None] * rp; mp = np.maximum(mp, k); mu = mu * (1 - k)
    k = np.clip(mu, 0, 1)[..., None] * t[..., None]; alb = alb * (1 - k) + k * ru * np.clip(alb.max(-1) / lu, .45, 1.35)[..., None]                       # teinte unique du tissu
    # reflets peints sur le cuir et le caoutchouc
    main = np.zeros_like(t)
    for s, sx in (("Left", 1), ("Right", -1)):
        E, H = np.array(J[s + "Forearm"]), np.array(J[s + "Hand"]); u = (H - E) / np.linalg.norm(H - E); main |= (x * sx > .2) & ((P - H) @ u > -.05)
    for zone in (t & main, t & (z < .44) & (mu < .3)):
        sombre = zone & (sat < .45) & (L > 0); med = np.median(L[sombre]); trop = zone & (sat < .42) & (L > 1.7 * med); f = np.where(trop, 1.35 * med / np.maximum(L, 1e-5), 1); alb = alb * f[..., None]; clair = zone & ~trop & (sat < .62) & (alb[..., 0] > .16) & (alb[..., 2] > .3 * alb[..., 0]); alb = np.where(clair[..., None], np.array((.045, .028, .018)), alb); rug = np.where(zone, .52 + .12 * r.bruit(P, 30), rug)
    # boucles et chaînettes : du laiton
    R, G, B = np.moveaxis(alb, -1, 0); laiton = t * r.lisse(.10, .17, R) * r.lisse(2.6, 4.0, R / np.maximum(B, 1e-4)) * r.lisse(1.35, 1.6, R / np.maximum(G, 1e-4)) * (mp < .1) * (mu < .3) * ~((y > .06) & (z > .85) & (z < 1.08)); laiton = boucher(laiton, vu & t, 2, .25, .5); k = laiton[..., None]
    alb = alb * (1 - k) + k * np.array((.62, .42, .16)) * np.clip(L / .3, .5, 1)[..., None]; met = np.maximum(met, laiton * .9); rug = rug * (1 - laiton) + laiton * .36
    gr = (1 + .10 * (r.bruit(P, 22) - .5) + .12 * (r.bruit(P, 170, 3) - .5)) * (1 - .16 * r.lisse(.55, .0, z) * r.bruit(P, 9, 5)); tis = (t & (met < .5)) | (mu > .5)
    alb = alb * np.where(tis, gr, 1)[..., None] * (.72 + .28 * D["ao"])[..., None]; rug = np.clip(rug + np.where(tis, .07 * (r.bruit(P, 60, 7) - .5), 0), .05, 1)
    g = r.Four.marge(None, np.stack([mu, mp, rug, met, D["ao"], 0 * mu], -1), vu); return r.Four.marge(None, alb, vu), *(g[..., i] for i in range(5)), D["nrm"]


for nom in SPEC:
    if n.ONLY and n.ONLY != nom: continue
    if not os.path.exists(os.path.join(n.BLEND, nom + "_source.blend")): print("NP_REPORT source absente, FBX conservé :", nom); continue
    if "--reprise" not in n.ARGS: cuire(nom)
    if finir(nom): sys.exit(1)
