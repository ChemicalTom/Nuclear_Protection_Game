using UnityEngine;
using UnityEngine.Rendering;

namespace NuclearProtection.Rooms.Visuals
{
    /// <summary>Pose un modèle du dossier Art (sans collision) avec les matériaux du jeu et son masque d'usure.</summary>
    public static class ModelKit
    {
        /// <summary>Partie du modèle qui affiche l'état du poste (nom de groupe dans Blender).</summary>
        public const string Indicator = "Indicator";

        /// <summary>Crée le modèle sous parent. Renvoie toujours un objet (vide si le modèle manque).</summary>
        public static Transform Spawn(string model, Transform parent, Vector3 localPos, float yRotation = 0f)
        {
            var entry = MaterialKit.Library != null ? MaterialKit.Library.FindModel(model) : null;
            GameObject go;
            if (entry == null || entry.prefab == null)
            {
                Debug.LogError($"Modèle {model} absent du catalogue Art.");
                go = new GameObject();
            }
            else go = Object.Instantiate(entry.prefab);

            go.name = model;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localRotation = Quaternion.Euler(0f, yRotation, 0f);

            foreach (var r in go.GetComponentsInChildren<Renderer>())
            {
                var mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++)
                    mats[i] = MaterialKit.Get(mats[i] != null ? MaterialKit.Parse(mats[i].name) : Mat.PaintedMetal, entry.mask);
                r.sharedMaterials = mats;
            }
            return go.transform;
        }

        /// <summary>Partie mobile ou témoin d'un modèle, null si absente.</summary>
        public static Transform Part(Transform model, string group)
        {
            foreach (var t in model.GetComponentsInChildren<Transform>())
                if (t.name == group) return t;
            return null;
        }

        /// <summary>Point le plus haut du modèle (monde).</summary>
        public static float Top(Transform model)
        {
            float top = model.position.y;
            foreach (var r in model.GetComponentsInChildren<Renderer>()) top = Mathf.Max(top, r.bounds.max.y);
            return top;
        }

        public static void NoShadow(Transform t)
        {
            foreach (var r in t.GetComponentsInChildren<Renderer>()) r.shadowCastingMode = ShadowCastingMode.Off;
        }
    }
}
