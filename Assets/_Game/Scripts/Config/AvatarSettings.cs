using System;
using UnityEngine;

namespace NuclearProtection.Config
{
    /// <summary>Un personnage que le joueur peut choisir dans le lobby.</summary>
    [Serializable]
    public class CharacterChoice
    {
        [Tooltip("Nom du modèle dans Art/Models.")]
        public string model;
        public string label;
        public string description;
        [Tooltip("Écart des bras au repos (degrés) : plus grand pour une tenue plus large.")]
        [Range(0f, 30f)] public float armSpread = 9f;
    }

    /// <summary>Personnages au choix, couleurs d'équipe, animation et nom affiché.</summary>
    [Serializable]
    public class AvatarSettings
    {
        [Header("Personnages au choix (le premier est celui par défaut)")]
        public CharacterChoice[] characters =
        {
            new() { model = "Officer", label = "Militaire", description = "Officier du bunker", armSpread = 13f },
            new() { model = "GasMask", label = "Masque à gaz", description = "Combinaison étanche", armSpread = 13f },
            new() { model = "Soldier", label = "Soldat", description = "Fantassin radio", armSpread = 9f }
        };

        [Header("Uniformes par équipe")]
        public Color radarUniform = new(0.24f, 0.31f, 0.4f);
        public Color tirUniform = new(0.34f, 0.37f, 0.22f);
        [Tooltip("Écusson et brassard (repère d'équipe).")]
        public Color radarPatch = new(0.35f, 0.75f, 1f);
        public Color tirPatch = new(1f, 0.6f, 0.15f);

        [Header("Animation")]
        public CharacterAnimationSettings animation = new();

        [Header("Nom au-dessus de la tête")]
        public bool showNameTag = true;
        public Color nameTagColor = new(0.85f, 0.95f, 0.85f);
        [Min(0.005f)] public float nameTagSize = 0.02f;
        [Min(1f)] public float nameTagHeight = 2.05f;
    }
}
