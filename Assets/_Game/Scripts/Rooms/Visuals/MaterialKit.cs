using System;
using System.Collections.Generic;
using NuclearProtection.Config;
using UnityEngine;

namespace NuclearProtection.Rooms.Visuals
{
    /// <summary>Surfaces du jeu. Mêmes noms que les matériaux des modèles Blender (M_Concrete, M_PaintedMetal…).</summary>
    public enum Mat
    {
        Concrete, Wainscot, Floor, Ceiling, PaintedMetal, DarkMetal, BrushedMetal, RedPaint, Hazard, Pipe, Rubber, Bakelite, Paper, Leather, Glass,
        Neon, LampRed, LampAmber, LampGreen, Decal, Indicator, ScreenRadar, ScreenFire,
        Uniform, Trousers, Patch, Skin, Helmet, Boots, Belt
    }

    /// <summary>
    /// Donne les matériaux du jeu : ceux du dossier Art, colorés d'après VisualSettings.
    /// Une copie par (surface, modèle) car chaque modèle a son propre masque d'usure.
    /// </summary>
    public static class MaterialKit
    {
        private static readonly Dictionary<(Mat, Texture2D, bool), Material> Cache = new();
        private static readonly Dictionary<string, Mat> ByName = new();
        private static GameConfig _config;

        private static readonly int BaseColor = Shader.PropertyToID("_BaseColor");
        private static readonly int Emission = Shader.PropertyToID("_EmissionColor");
        private static readonly int MaskMap = Shader.PropertyToID("_MaskMap");
        private static readonly int WorldUV = Shader.PropertyToID("_WorldUV");
        private static readonly int TileSize = Shader.PropertyToID("_TileSize");
        private static readonly int WearAmount = Shader.PropertyToID("_WearAmount");
        private static readonly int RoomGrime = Shader.PropertyToID("_RoomGrime");
        private static readonly int RoomHeight = Shader.PropertyToID("_RoomHeight");

        private const int FloorTilesPerTexture = 6; // carreaux sur un côté de T_Floor

        public static ArtLibrary Library => _config.visuals.art;

        public static void Init(GameConfig config)
        {
            if (_config == config) return;
            _config = config;
            Cache.Clear();
            if (Library == null) Debug.LogError("GameConfig > Visuals > Art est vide : menu « Nuclear Protection > Art > Reconstruire ».");
        }

        /// <summary>mask = masque baké du modèle ; world = texture projetée en mètres dans le monde (murs, sols, pavés étirés).</summary>
        public static Material Get(Mat kind, Texture2D mask = null, bool world = false)
        {
            var key = (kind, mask, world);
            if (!Cache.TryGetValue(key, out var m) || m == null) Cache[key] = m = Create(kind, mask, world);
            return m;
        }

        /// <summary>Surface correspondant à un nom de matériau de modèle (« M_Pipe » → Pipe).</summary>
        public static Mat Parse(string materialName)
        {
            if (ByName.TryGetValue(materialName, out var kind)) return kind;
            string key = materialName.Replace("M_", "").Split(' ')[0];
            if (!Enum.TryParse(key, out kind))
            {
                Debug.LogWarning($"Surface inconnue dans un modèle : {materialName}");
                kind = Mat.PaintedMetal;
            }
            return ByName[materialName] = kind;
        }

        /// <summary>Rend un matériau lumineux (écrans, néons, voyants).</summary>
        public static void SetGlow(Material m, Color color, float intensity) => m.SetColor(Emission, color * intensity);

        private static Material Create(Mat kind, Texture2D mask, bool world)
        {
            var v = _config.visuals;
            var source = Library != null ? Library.FindMaterial(kind.ToString()) : null;
            if (source == null)
            {
                Debug.LogError($"Matériau M_{kind} absent du catalogue Art.");
                return new Material(Shader.Find("Universal Render Pipeline/Lit"));
            }

            var m = new Material(source);
            if (mask != null) m.SetTexture(MaskMap, mask);
            if (world) m.SetFloat(WorldUV, 1f);
            if (m.GetFloat(WearAmount) > 0f) m.SetFloat(WearAmount, v.edgeWear);

            Color? tint = kind switch
            {
                Mat.Concrete => v.concreteColor,
                Mat.Wainscot => v.wainscotColor,
                Mat.Floor => v.floorColor,
                Mat.Ceiling => v.ceilingColor,
                Mat.PaintedMetal => v.paintedMetalColor,
                Mat.DarkMetal => v.darkMetalColor,
                Mat.BrushedMetal => v.brushedMetalColor,
                Mat.RedPaint => v.redPaintColor,
                Mat.Pipe => v.pipeColor,
                Mat.Neon => v.neonColor,
                _ => null
            };
            if (tint.HasValue) m.SetColor(BaseColor, tint.Value);

            switch (kind)
            {
                case Mat.Floor:
                    m.SetFloat(TileSize, v.floorTileSize * FloorTilesPerTexture);
                    m.SetFloat(RoomGrime, v.roomGrime * 0.5f);
                    break;
                case Mat.Concrete or Mat.Wainscot or Mat.Ceiling:
                    m.SetFloat(RoomGrime, v.roomGrime);
                    m.SetFloat(RoomHeight, _config.rooms.wallHeight);
                    break;
                case Mat.Neon:
                    SetGlow(m, v.neonColor, v.neonGlow);
                    break;
                case Mat.LampRed or Mat.LampAmber or Mat.LampGreen:
                    SetGlow(m, m.GetColor(BaseColor), v.lampGlow);
                    break;
            }
            return m;
        }
    }
}
