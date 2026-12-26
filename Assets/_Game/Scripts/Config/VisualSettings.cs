using System;
using UnityEngine;

namespace NuclearProtection.Config
{
    /// <summary>
    /// Habillage « bunker guerre froide » : couleurs des matériaux, décor et post-traitement.
    /// Purement visuel (aucun effet sur les règles), construit localement sur chaque machine.
    /// </summary>
    [Serializable]
    public class VisualSettings
    {
        [Tooltip("Modèles et matériaux du dossier Art (rempli par le menu Nuclear Protection > Art).")]
        public ArtLibrary art;
        [Tooltip("Ajoute le décor (tuyaux, néons, porte blindée, panneaux). Décocher = salle nue.")]
        public bool buildDecor = true;

        [Header("Murs, sol, plafond (couleur moyenne ; le détail vient des textures)")]
        public Color concreteColor = new(0.62f, 0.6f, 0.55f);
        [Tooltip("Bas des murs peint (vert militaire).")]
        public Color wainscotColor = new(0.24f, 0.32f, 0.27f);
        [Min(0f)] public float wainscotHeight = 1.1f;
        public Color floorColor = new(0.33f, 0.34f, 0.33f);
        [Tooltip("Côté d'un carreau du sol (m).")]
        [Min(0.1f)] public float floorTileSize = 0.5f;
        public Color ceilingColor = new(0.42f, 0.42f, 0.4f);
        [Tooltip("Saleté au ras du sol et coulures sur les murs.")]
        [Range(0f, 1f)] public float roomGrime = 0.6f;

        [Header("Métal et consoles")]
        public Color paintedMetalColor = new(0.33f, 0.4f, 0.34f);
        public Color darkMetalColor = new(0.14f, 0.15f, 0.16f);
        public Color brushedMetalColor = new(0.6f, 0.6f, 0.58f);
        public Color redPaintColor = new(0.55f, 0.08f, 0.06f);
        public Color pipeColor = new(0.36f, 0.3f, 0.24f);
        [Tooltip("Peinture écaillée sur les arêtes des machines.")]
        [Range(0f, 1f)] public float edgeWear = 0.8f;

        [Header("Lumières et écrans")]
        [Tooltip("Intensité de l'émission des écrans CRT (multipliée par la couleur du poste).")]
        [Min(0f)] public float screenGlow = 1.6f;
        public Color neonColor = new(0.9f, 0.95f, 1f);
        [Min(0f)] public float neonGlow = 2.5f;
        [Tooltip("Petits voyants (boutons) des consoles et témoins d'état des postes.")]
        [Min(0f)] public float lampGlow = 3f;
        [Tooltip("Ombres de la lumière principale de chaque espace.")]
        public bool roomLightShadows = true;
        public Color ambientColor = new(0.34f, 0.35f, 0.33f);
        [Tooltip("Multiplie l'intensité de la lumière normale de chaque espace (RoomSettings.roomLightIntensity).")]
        [Min(0f)] public float roomLightBoost = 2.5f;

        [Header("Post-traitement")]
        public bool postProcessing = true;
        [Min(0f)] public float bloomIntensity = 0.9f;
        [Min(0f)] public float bloomThreshold = 0.95f;
        [Range(0f, 1f)] public float vignette = 0.3f;
        [Range(0f, 1f)] public float filmGrain = 0.25f;
        [Range(-100f, 100f)] public float saturation = -15f;
        [Range(-100f, 100f)] public float contrast = 12f;
        [Tooltip("Brouillard léger (densité exponentielle, 0 = aucun).")]
        [Min(0f)] public float fogDensity = 0.02f;
        public Color fogColor = new(0.12f, 0.13f, 0.12f);
    }
}
