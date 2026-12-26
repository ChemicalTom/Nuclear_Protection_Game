using NuclearProtection.Core;
using UnityEngine;

namespace NuclearProtection.Rooms.Visuals
{
    /// <summary>
    /// Modèle « guerre froide » de chaque type de poste (fichiers FBX du dossier Art).
    /// Repère : pied du poste au sol, face avant vers -Z (vers le joueur), taille = boîte d'interaction.
    /// Renvoie la pièce « témoin » qui prend la couleur d'état du poste (écran ou voyant).
    /// </summary>
    public static class StationModels
    {
        private const float FuseBoxHeight = 1.6f, FuseConduitTop = 3f; // cotes du modèle FuseBox

        /// <summary>labelHeight = hauteur du sommet du modèle, au-dessus de laquelle placer l'étiquette.</summary>
        public static Renderer Build(Transform root, StationType type, Vector3 size, float wallHeight, out float labelHeight)
        {
            var (name, native) = Model(type);
            var model = ModelKit.Spawn(name, root, Vector3.zero);
            // Taille modifiée dans la config : le modèle suit la boîte d'interaction.
            model.localScale = new Vector3(size.x / native.x, size.y / native.y, size.z / native.z);

            var conduit = ModelKit.Part(model, "Conduit");
            if (conduit != null) // gaine du boîtier électrique : étirée jusqu'au plafond
            {
                conduit.gameObject.SetActive(false);
                labelHeight = Mathf.Max(size.y, ModelKit.Top(model) - root.position.y);
                conduit.gameObject.SetActive(true);
                conduit.localScale = new Vector3(1f, (wallHeight - size.y) / (FuseConduitTop - FuseBoxHeight) / model.localScale.y, 1f);
            }
            else labelHeight = Mathf.Max(size.y, ModelKit.Top(model) - root.position.y);

            if (type is StationType.SerrureNucA or StationType.SerrureNucB or StationType.CleConv1 or StationType.CleConv2) HazardFrame(root, size);

            var indicator = ModelKit.Part(model, ModelKit.Indicator);
            return indicator != null ? indicator.GetComponent<Renderer>() : null;
        }

        /// <summary>L'écran prend toute la couleur du poste ; les autres témoins sont de petits voyants.</summary>
        public static bool HasScreen(StationType type) => type is StationType.Radar or StationType.PupitreTir;

        // Modèle et taille (boîte d'interaction) pour laquelle il a été dessiné.
        private static (string, Vector3) Model(StationType type) => type switch
        {
            StationType.Radar => ("RadarConsole", new Vector3(1.6f, 1f, 0.8f)),
            StationType.PupitreTir => ("FireConsole", new Vector3(1.6f, 1f, 0.8f)),
            StationType.Registre => ("RegistryCabinet", new Vector3(0.8f, 0.9f, 0.5f)),
            StationType.CleConv1 or StationType.CleConv2 => ("KeyPost", new Vector3(0.4f, 1.1f, 0.4f)),
            StationType.SerrureNucA or StationType.SerrureNucB => ("NuclearLock", new Vector3(0.4f, 1.2f, 0.4f)),
            StationType.Telephone => ("PhoneStand", new Vector3(0.4f, 1.2f, 0.4f)),
            StationType.Fusible => ("FuseBox", new Vector3(0.6f, 1.6f, 0.3f)),
            _ => ("BriefcaseTable", new Vector3(0.7f, 0.9f, 0.5f))
        };

        // Cadre de danger peint au sol autour des postes à clé.
        private static void HazardFrame(Transform root, Vector3 s)
        {
            const float margin = 0.3f, band = 0.08f, e = 0.006f;
            float w = s.x + 2 * margin, d = s.z + 2 * margin;
            var mat = MaterialKit.Get(Mat.Hazard, null, true);
            for (int side = -1; side <= 1; side += 2)
            {
                Shapes.Box(root, "CadreDanger", new Vector3(0, e / 2f, side * (d - band) / 2f), new Vector3(w, e, band), mat);
                Shapes.Box(root, "CadreDanger", new Vector3(side * (w - band) / 2f, e / 2f, 0), new Vector3(band, e, d - 2 * band), mat);
            }
        }
    }
}
