# Règles des modèles et textures

## Style
Matériel militaire réaliste des années 1960 (bunker de défense aérienne français) : tôle émaillée gris-vert, bakélite, laiton, béton brut. Lisible dans une pièce sombre : l'état d'un poste se lit sur sa pièce lumineuse (`Indicator`), jamais seulement sur sa teinte.

## Règles
- Tout est généré par script Blender 5.2 : `art-source/scripts/gen_*.py`, avec la boîte à outils `np_lib.py`. On ne retouche jamais un export à la main : on modifie le script puis on régénère.
- 1 unité = 1 m, échelle et rotation appliquées, origine au sol au centre (posé), sur le mur (décor mural), au plafond (néon) ou au coin mur/plafond (tuyaux, câbles).
- Dans Blender l'avant est -Y. Dans Unity l'avant d'un poste est -Z ; `ModelKit.Spawn` s'occupe du reste.
- Un groupe = un maillage enfant. `Main` partout ; `Indicator` = pièce lumineuse d'état, un seul matériau ; `Wheel`, `Tube`, `Conduit` = pièces mobiles ou commandées par le code.
- Deux jeux d'UV : UV0 en mètres (surfaces répétées) ou dans l'atlas (décalcomanies, écrans) ; UV1 sans chevauchement pour le masque.
- Budgets de triangles et encombrements : table `SPEC` de `check_assets.py`, seule référence.

## Matériaux
- Shader `NP/Surface`. Surfaces partagées `M_*` (dans `Assets/_Game/Art/Materials`, créées par le menu Unity), nommées comme dans `MATS` de `np_lib.py`.
- Couleurs : dans la config (`VisualSettings`), pas dans les textures. Les BaseColor sont normalisées pour que la couleur de la config soit la couleur moyenne à l'écran.
- `T_<Surface>_BaseColor`, `_Normal` (OpenGL, Y+), `_ORM` (R occlusion, G rugosité, B métal).
- `T_<Modèle>_Mask` 1024 px : R occlusion, G arêtes usées, B creux sales. Textes et cadrans : atlas `T_Decals.png` (`gen_decals.py`).

## Personnages
- Trois modèles au choix dans le lobby : `Officer` (Militaire), `GasMask` (Masque à gaz), `Soldier` (Soldat). La liste, les noms affichés et les couleurs d'équipe sont dans `AvatarSettings`.
- Un seul maillage `Body` et un squelette de 18 os, le même pour tous (`np_rig.py`). Un seul matériau `M_<Nom>` avec atlas : `T_<Nom>_Color`, `_Normal`, `_ORM`, `_Team` (R uniforme, G écusson : zones colorées par l'équipe dans le shader).
- Aucun clip d'animation : `CharacterRig.cs` calcule la marche, la course, le repos et le poste ; réglages dans `CharacterAnimationSettings`. Contrôle visuel : menu **Nuclear Protection > Art > Pellicule d'animation** (images dans `Temp/Captures/rig`).
- Portraits du lobby : `portraits.py`. À relancer après chaque changement de modèle.
- `gen_operators.py -- --reprise` et `gen_soldier.py -- --reprise` refont seulement les couleurs, sans nouvelle cuisson.

## Export FBX validé (cube étalon, `gen_calibration.py`)
`axis_forward=-Z`, `axis_up=Y`, `bake_space_transform`, `FBX_SCALE_ALL`, sans animation (personnages : squelette gardé, `bake_space_transform` désactivé). Import Unity réglé par `ArtPipeline.cs` (postprocesseur) : rien à cocher à la main.

## Charge de la machine
Un rendu à pleine charge a déjà éteint le PC en plein travail (fichiers perdus). `np_lib.py` bride donc chaque Blender lancé en arrière-plan : processeur seulement, 2 fils, priorité basse, 2 Blender à la fois au maximum (les autres attendent, message `NP_WAIT`), et masque calculé en 4 passes de 25 % avec une pause entre chaque. Ne pas contourner ces limites.

## Ajouter ou modifier un modèle
1. Écrire ou modifier la fonction dans un `gen_*.py` ; aperçu rapide : `blender -b --factory-startup --python art-source/scripts/<script>.py -- --quick --only <Nom>`, image dans `Temp/ArtPreviews/`.
2. Relancer sans `--quick` (bake et export), ajouter le modèle à `SPEC`, puis lancer `check_assets.py`. Pour tout refaire : `python art-source/scripts/export_all.py`.
3. Dans Unity : menu **Nuclear Protection > Art > Reconstruire matériaux et catalogue**.
4. Vérifier en jeu ; captures comparables : menu **Nuclear Protection > Captures visuelles (Play Mode)**.
