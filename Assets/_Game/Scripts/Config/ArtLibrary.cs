using System;
using UnityEngine;

namespace NuclearProtection.Config
{
    /// <summary>
    /// Catalogue des modèles et matériaux du dossier Art. Rempli automatiquement par le menu
    /// « Nuclear Protection > Art > Reconstruire » : ne pas le modifier à la main.
    /// </summary>
    public class ArtLibrary : ScriptableObject
    {
        [Serializable]
        public class Model
        {
            public string name;
            public GameObject prefab;
            [Tooltip("Masque baké dans Blender : occlusion, arêtes usées, creux sales.")]
            public Texture2D mask;
            [Tooltip("Personnages : portraits du lobby, un par équipe.")]
            public Texture2D portraitRadar, portraitTir;
        }

        public Model[] models = Array.Empty<Model>();
        public Material[] materials = Array.Empty<Material>();

        public Model FindModel(string modelName) => Array.Find(models, m => m.name == modelName);
        public Material FindMaterial(string surface) => Array.Find(materials, m => m != null && m.name == "M_" + surface);
    }
}
