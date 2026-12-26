using System;
using UnityEngine;

namespace NuclearProtection.Config
{
    /// <summary>
    /// Musique : pistes, niveaux et déclencheurs. Les pistes fournies sont composées par
    /// art-source/audio/compose_music.py ; on peut les remplacer ici par n'importe quel clip.
    /// </summary>
    [Serializable]
    public class MusicSettings
    {
        [Tooltip("Menu et lobby (boucle).")]
        public AudioClip menu;
        [Tooltip("Fond calme pendant la partie (boucle).")]
        public AudioClip calm;
        [Tooltip("Couche de tension, superposée au fond calme (boucle). Même durée et même tempo que « calm ».")]
        public AudioClip tension;
        public AudioClip victory;
        public AudioClip defeat;

        [Tooltip("Volume de départ, tant que le joueur ne l'a pas changé dans le menu.")]
        [Range(0f, 1f)] public float defaultVolume = 0.7f;
        [Range(0f, 1f)] public float menuLevel = 1f;
        [Tooltip("La piste est déjà enregistrée bas : téléphones, alarmes et voix restent au premier plan.")]
        [Range(0f, 1f)] public float calmLevel = 0.9f;
        [Range(0f, 1f)] public float tensionLevel = 0.9f;
        [Range(0f, 1f)] public float endLevel = 1f;

        [Tooltip("Part de la musique gardée quand le joueur a un combiné en main.")]
        [Range(0f, 1f)] public float phoneDucking = 0.25f;

        [Tooltip("La tension monte dans les dernières secondes de la partie (s).")]
        [Min(0f)] public float tensionLastSeconds = 90f;
        [Tooltip("Durée de la tension après une frappe ennemie sur la base (s).")]
        [Min(0f)] public float tensionAfterImpact = 25f;

        [Tooltip("Durée d'un fondu complet entre deux ambiances (s).")]
        [Min(0.05f)] public float fadeTime = 3f;
        [Tooltip("Durée du fondu quand on décroche ou raccroche un téléphone (s).")]
        [Min(0.05f)] public float duckTime = 0.4f;

        [Tooltip("Touche pour couper ou remettre la musique (chemin Input System).")]
        public string toggleMusic = "<Keyboard>/f10";
    }
}
