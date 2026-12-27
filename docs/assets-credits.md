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

Modèles, décalcomanies et écrans : faits pour ce projet par script, aucune source externe, sauf les deux personnages ci-dessous.

Personnages `Officer` et `GasMask` : forme de base produite avec Tripo (offre gratuite) à partir de vues dessinées pour ce projet, puis reprise dans Blender par `art-source/scripts/gen_operators.py`. **À vérifier avant toute vente** : les conditions de l'offre gratuite de Tripo pour un usage commercial. Le personnage `Soldier` est entièrement fait par script.

Musique (`Assets/_Game/Audio/Mus_*.ogg`) : composée et synthétisée pour ce projet par `art-source/audio/compose_music.py`, sans échantillon ni source externe.
