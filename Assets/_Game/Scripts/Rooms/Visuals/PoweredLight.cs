using System.Collections.Generic;
using NuclearProtection.Core;
using UnityEngine;

namespace NuclearProtection.Rooms.Visuals
{
    /// <summary>
    /// Lampe du décor reliée au courant d'une équipe : néon (éteint pendant une panne)
    /// ou lampe de secours (allumée seulement pendant une panne).
    /// </summary>
    public class PoweredLight : MonoBehaviour
    {
        private static readonly List<PoweredLight> All = new();

        private TeamId _team;
        private bool _emergency;
        private Color _color;
        private float _glow;
        private Material _material;

        public static void Attach(Transform part, TeamId team, bool emergency, Color color, float glow)
        {
            if (part == null || !part.TryGetComponent<Renderer>(out var r)) return;
            var l = part.gameObject.AddComponent<PoweredLight>();
            l._team = team;
            l._emergency = emergency;
            l._color = color;
            l._glow = glow;
            l._material = r.material;
            l.Apply(false);
        }

        /// <summary>Applique l'état du courant à toutes les lampes d'une équipe.</summary>
        public static void SetDark(TeamId team, bool dark)
        {
            foreach (var l in All)
                if (l._team == team) l.Apply(dark);
        }

        private void Apply(bool dark)
        {
            bool on = dark == _emergency;
            _material.color = _color * (on ? 1f : 0.35f);
            MaterialKit.SetGlow(_material, _color, on ? _glow : 0f);
        }

        private void OnEnable() => All.Add(this);
        private void OnDisable() => All.Remove(this);
        private void OnDestroy() => Destroy(_material);
    }
}
