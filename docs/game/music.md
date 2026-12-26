# Musique

| Piste | Durée | Niveau | Quand |
|---|---|---|---|
| `Mus_Menu` | 64 s, boucle | -19 LUFS | menu et lobby |
| `Mus_Calme` | 96 s, boucle | -25 LUFS | pendant la partie |
| `Mus_Tension` | 96 s, boucle | -23 LUFS | superposée à Calme (voir plus bas) |
| `Mus_Victoire` / `Mus_Defaite` | 17 s / 19 s | -18 / -19 LUFS | rapport de mission |

- **Règle à garder** : la tension ne suit que ce que le joueur perçoit déjà (panne de **son** bunker, frappe sur la base, dernières secondes de l'horloge). Elle ne doit jamais révéler les compteurs cachés ni la panne de l'autre bunker.
- La musique baisse quand le joueur a un combiné en main. Volume dans le menu, touche F10 pour couper.
- Réglages : `GameConfig > Music` (`MusicSettings`). Lecture : `Scripts/Music/MusicPlayer.cs`.
- **Remplacer une piste** : glisser un autre clip dans `GameConfig > Music`. `Calm` et `Tension` doivent avoir la même durée et le même tempo.
- **Modifier la composition** : éditer la partition dans `art-source/audio/compose_music.py`, puis `python art-source/audio/compose_music.py [Piste]`.
