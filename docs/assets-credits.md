# Crédits des ressources externes

Textures de surfaces : [ambientCG](https://ambientcg.com), licence **CC0 1.0** (domaine public, usage commercial permis, crédit non obligatoire). Elles sont modifiées par `art-source/scripts/gen_surfaces.py`.

| Texture du jeu | Source ambientCG |
|---|---|
| Concrete | Concrete031 |
| Ceiling | Concrete027 |
| Floor | Tiles140 |
| Wainscot | PaintedPlaster017 |
| PaintedMetal, Hazard | PaintedMetal004 |
| Pipe | PaintedMetal006 |
| DarkMetal | Metal038 |
| BrushedMetal | Metal009 |
| Paper | Paper006 |
| Leather | Leather037 |
| Fabric | Fabric061 |
| Rubber | Rubber004 |

Pour régénérer : télécharger chaque archive `<Source>_2K-JPG.zip` (sols, murs, plafond) ou `_1K-JPG.zip`, la nommer `a.zip` dans un dossier `<Source>_2K` ou `<Source>_1K`, puis `python -I art-source/scripts/gen_surfaces.py <dossier> Assets/_Game/Art/Textures`.

Modèles, décalcomanies et écrans : faits pour ce projet par script, aucune source externe.

Musique (`Assets/_Game/Audio/Mus_*.ogg`) : composée et synthétisée pour ce projet par `art-source/audio/compose_music.py`, sans échantillon ni source externe.
