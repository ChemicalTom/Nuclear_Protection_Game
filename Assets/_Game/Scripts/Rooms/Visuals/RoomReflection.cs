using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace NuclearProtection.Rooms.Visuals
{
    /// <summary>
    /// Reflets de la salle sur les métaux : une photo à 360° prise une fois après la construction,
    /// puis à chaque coupure ou retour du courant (jamais en continu).
    /// </summary>
    public class RoomReflection : MonoBehaviour
    {
        private const int Resolution = 128;
        private static readonly List<RoomReflection> All = new();
        private ReflectionProbe _probe;

        /// <summary>size = largeur, hauteur, profondeur de la salle ; origine au sol, au centre.</summary>
        public static void Create(Transform room, Vector3 size)
        {
            var go = new GameObject("Reflets");
            go.transform.SetParent(room, false);
            go.transform.localPosition = Vector3.up * size.y * 0.55f;
            var probe = go.AddComponent<ReflectionProbe>();
            probe.mode = ReflectionProbeMode.Realtime;
            probe.refreshMode = ReflectionProbeRefreshMode.ViaScripting;
            probe.timeSlicingMode = ReflectionProbeTimeSlicingMode.NoTimeSlicing;
            probe.resolution = Resolution;
            probe.boxProjection = true;
            probe.size = size + Vector3.one * 0.1f;
            probe.center = Vector3.up * (size.y * 0.5f - go.transform.localPosition.y);
            probe.nearClipPlane = 0.05f;
            probe.farClipPlane = 40f;
            probe.clearFlags = ReflectionProbeClearFlags.SolidColor;
            probe.backgroundColor = Color.black;
            go.AddComponent<RoomReflection>()._probe = probe;
        }

        public static void RefreshAll()
        {
            foreach (var r in All) r.StartCoroutine(r.Refresh());
        }

        // Une image d'attente : les lumières doivent avoir changé avant la photo.
        private IEnumerator Refresh()
        {
            yield return null;
            _probe.RenderProbe();
        }

        private void OnEnable() => All.Add(this);
        private void OnDisable() => All.Remove(this);
        private void Start() => StartCoroutine(Refresh());
    }
}
