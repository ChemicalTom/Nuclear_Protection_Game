using System;
using UnityEngine;

namespace NuclearProtection.Config
{
    /// <summary>
    /// Réglages de l'animation des personnages (CharacterRig). Les couples « lent / course » sont mélangés
    /// selon la vitesse réelle, de l'arrêt jusqu'à runSpeed.
    /// </summary>
    [Serializable]
    public class CharacterAnimationSettings
    {
        [Header("Foulée")]
        [Tooltip("Vitesse où l'allure est une vraie course (m/s).")]
        [Min(0.5f)] public float runSpeed = 5.5f;
        [Tooltip("Longueur de deux pas, lent puis en course (m).")]
        public Vector2 strideLength = new(0.95f, 3.4f);
        [Tooltip("Part du temps où un pied reste posé, lent puis en course.")]
        public Vector2 stanceRatio = new(0.64f, 0.34f);
        [Tooltip("Plus grand trajet d'un pied posé sous le corps (m) : au-delà la jambe se tendrait.")]
        public Vector2 maxReach = new(0.6f, 0.82f);
        [Tooltip("Hauteur du pied pendant le pas (m).")]
        public Vector2 footLift = new(0.09f, 0.34f);
        [Tooltip("Écart entre les pieds : 1 = largeur du modèle, 0 = sur une ligne.")]
        public Vector2 footSpread = new(0.95f, 0.5f);

        [Header("Corps")]
        [Tooltip("Genoux légèrement fléchis : abaissement du bassin (m).")]
        public Vector2 crouch = new(0.012f, 0.06f);
        [Tooltip("Rebond du bassin (m).")]
        public Vector2 bob = new(0.018f, 0.045f);
        [Tooltip("Inclinaison vers l'avant (degrés).")]
        public Vector2 lean = new(2f, 13f);
        [Tooltip("Bascule du corps à l'accélération et au freinage (degrés par m/s²).")]
        [Min(0f)] public float accelerationLean = 0.45f;
        [Tooltip("Rotation du bassin à chaque pas (degrés).")]
        public Vector2 hipTwist = new(5f, 10f);

        [Header("Bras")]
        [Tooltip("Balancement à l'épaule (degrés).")]
        public Vector2 armSwing = new(16f, 42f);
        [Tooltip("Pliure du coude (degrés).")]
        public Vector2 elbowBend = new(12f, 82f);

        [Header("Regard")]
        [Tooltip("À l'arrêt, les pieds ne bougent pas tant que le regard ne tourne pas plus que cet angle.")]
        [Range(0f, 80f)] public float turnThreshold = 48f;
        [Tooltip("Vitesse à laquelle le corps se réaligne sur le regard (degrés/s).")]
        [Min(30f)] public float turnSpeed = 240f;
        [Range(0f, 80f)] public float maxHeadPitch = 48f;

        [Header("Repos")]
        [Tooltip("Respirations par seconde, au calme puis essoufflé.")]
        public Vector2 breathRate = new(0.24f, 0.62f);
        [Tooltip("Ampleur de la respiration (degrés du buste), au calme puis essoufflé.")]
        public Vector2 breathDepth = new(1.1f, 3f);
        [Tooltip("Secondes de course pour être essoufflé, puis pour récupérer.")]
        public Vector2 exertionTime = new(7f, 9f);
        [Tooltip("Changements d'appui et petits mouvements à l'arrêt : 0 = statue.")]
        [Range(0f, 2f)] public float idleMotion = 1f;
    }
}
