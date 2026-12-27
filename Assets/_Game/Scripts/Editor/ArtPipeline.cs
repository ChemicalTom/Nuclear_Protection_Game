using System;
using System.IO;
using System.Linq;
using NuclearProtection.Config;
using NuclearProtection.Core;
using NuclearProtection.Rooms.Visuals;
using UnityEditor;
using UnityEngine;

namespace NuclearProtection.EditorTools
{
    /// <summary>
    /// Chaîne d'import du dossier Art : réglages d'import des FBX et textures produits par art-source/scripts,
    /// création des matériaux M_* (shader NP/Surface), des pistes de musique et du catalogue ArtLibrary lu par le jeu.
    /// À relancer (menu « Nuclear Protection > Art > Reconstruire ») après l'ajout d'un modèle ou d'une texture.
    /// </summary>
    public class ArtPipeline : AssetPostprocessor
    {
        private const string Root = "Assets/_Game/Art/";
        private const string Models = Root + "Models/", TexturesDir = Root + "Textures/", Materials = Root + "Materials/", Portraits = Root + "Portraits/";
        private const string Music = "Assets/_Game/Audio/Mus_";
        private const string LibraryPath = Root + "ArtLibrary.asset", ConfigPath = "Assets/_Game/Config/GameConfig.asset";

        // ---------- Réglages d'import ----------
        private void OnPreprocessTexture()
        {
            if (!assetPath.StartsWith(Root)) return;
            var t = (TextureImporter)assetImporter;
            string n = Path.GetFileNameWithoutExtension(assetPath);
            bool data = n.EndsWith("_ORM") || n.EndsWith("_Mask") || n.EndsWith("_Team");
            t.textureType = n.EndsWith("_Normal") ? TextureImporterType.NormalMap : TextureImporterType.Default;
            t.sRGBTexture = !data && !n.EndsWith("_Normal");
            t.maxTextureSize = 2048;
            t.anisoLevel = n.EndsWith("_Mask") ? 1 : 8;
            t.wrapMode = data && n.EndsWith("_Mask") || n == "T_Decals" ? TextureWrapMode.Clamp : TextureWrapMode.Repeat;
            t.textureCompression = TextureImporterCompression.CompressedHQ;
            if (assetPath.StartsWith(Portraits)) // images d'interface
            {
                t.mipmapEnabled = false;
                t.alphaIsTransparency = true;
                t.npotScale = TextureImporterNPOTScale.None;
                t.wrapMode = TextureWrapMode.Clamp;
            }
            if (n == "T_Decals") // garde les petits textes lisibles de loin malgré la découpe
            {
                t.mipMapsPreserveCoverage = true;
                t.alphaTestReferenceValue = 0.5f;
            }
        }

        private void OnPreprocessModel()
        {
            if (!assetPath.StartsWith(Models)) return;
            var m = (ModelImporter)assetImporter;
            m.importAnimation = false;
            // Personnage (il a une carte d'équipe) : il faut garder le squelette, animé en code par CharacterRig.
            bool character = File.Exists($"{Models}T_{Path.GetFileNameWithoutExtension(assetPath)}_Team.png");
            m.animationType = character ? ModelImporterAnimationType.Generic : ModelImporterAnimationType.None;
            m.avatarSetup = ModelImporterAvatarSetup.NoAvatar;
            m.importCameras = m.importLights = m.importBlendShapes = false;
            m.isReadable = false;
            m.addCollider = false;
            m.generateSecondaryUV = false; // UV1 = dépliage baké dans Blender
            m.importNormals = ModelImporterNormals.Import;
            m.importTangents = ModelImporterTangents.CalculateMikk;
            m.meshCompression = ModelImporterMeshCompression.Off;
            m.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
            foreach (Mat kind in Enum.GetValues(typeof(Mat)))
            {
                var mat = AssetDatabase.LoadAssetAtPath<Material>($"{Materials}M_{kind}.mat");
                if (mat != null) m.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), $"M_{kind}"), mat);
            }
            // Personnage : un seul matériau, à son nom.
            string own = "M_" + Path.GetFileNameWithoutExtension(assetPath);
            var body = AssetDatabase.LoadAssetAtPath<Material>($"{Materials}{own}.mat");
            if (body != null) m.AddRemap(new AssetImporter.SourceAssetIdentifier(typeof(Material), own), body);
        }

        private void OnPreprocessAudio()
        {
            if (!assetPath.StartsWith(Music)) return;
            var a = (AudioImporter)assetImporter;
            a.loadInBackground = true;
            var s = a.defaultSampleSettings;
            s.loadType = AudioClipLoadType.CompressedInMemory; // départ précis : « Calme » et « Tension » jouent ensemble
            s.compressionFormat = AudioCompressionFormat.Vorbis;
            s.quality = 0.7f;
            a.defaultSampleSettings = s;
        }

        // ---------- Reconstruction ----------
        [MenuItem("Nuclear Protection/Art/Reconstruire matériaux et catalogue")]
        public static void Rebuild()
        {
            AssetDatabase.Refresh();
            if (!AssetDatabase.IsValidFolder(Root + "Materials")) AssetDatabase.CreateFolder(Root.TrimEnd('/'), "Materials");
            var materials = Enum.GetValues(typeof(Mat)).Cast<Mat>().Select(MakeMaterial).ToArray();
            var characters = AssetDatabase.FindAssets("t:Texture2D", new[] { Models.TrimEnd('/') }).Select(AssetDatabase.GUIDToAssetPath)
                .Where(p => p.EndsWith("_Team.png")).Select(p => Path.GetFileNameWithoutExtension(p)["T_".Length..^"_Team".Length]).ToArray();
            foreach (string c in characters) MakeCharacterMaterial(c);
            AssetDatabase.SaveAssets();

            var paths = AssetDatabase.FindAssets("t:Model", new[] { Models.TrimEnd('/') }).Select(AssetDatabase.GUIDToAssetPath).Distinct().OrderBy(p => p).ToArray();
            foreach (var p in paths) AssetDatabase.ImportAsset(p, ImportAssetOptions.ForceUpdate); // applique les matériaux

            var lib = AssetDatabase.LoadAssetAtPath<ArtLibrary>(LibraryPath);
            if (lib == null)
            {
                lib = ScriptableObject.CreateInstance<ArtLibrary>();
                AssetDatabase.CreateAsset(lib, LibraryPath);
            }
            lib.materials = materials;
            lib.models = paths.Select(p => new ArtLibrary.Model
            {
                name = Path.GetFileNameWithoutExtension(p),
                prefab = AssetDatabase.LoadAssetAtPath<GameObject>(p),
                mask = AssetDatabase.LoadAssetAtPath<Texture2D>($"{Path.GetDirectoryName(p)!.Replace('\\', '/')}/T_{Path.GetFileNameWithoutExtension(p)}_Mask.png"),
                portraitRadar = Portrait(p, TeamId.Radar),
                portraitTir = Portrait(p, TeamId.Tir)
            }).ToArray();
            EditorUtility.SetDirty(lib);

            var config = AssetDatabase.LoadAssetAtPath<GameConfig>(ConfigPath);
            config.visuals.art = lib;
            AssignMusic(config.music);
            EditorUtility.SetDirty(config);
            AssetDatabase.SaveAssets();
            Debug.Log($"Art reconstruit : {materials.Length} matériaux, {lib.models.Length} modèles, {characters.Length} personnages, {lib.models.Count(m => m.mask == null && !characters.Contains(m.name))} sans masque.");
        }

        private static Texture2D Portrait(string model, TeamId team) =>
            AssetDatabase.LoadAssetAtPath<Texture2D>($"{Portraits}P_{Path.GetFileNameWithoutExtension(model)}_{team}.png");

        // Personnage : atlas complet (couleur, relief, ORM) et zones d'équipe, colorées en jeu par PlayerAvatar.
        private static void MakeCharacterMaterial(string name)
        {
            Texture2D Atlas(string kind, string ext) => AssetDatabase.LoadAssetAtPath<Texture2D>($"{Models}T_{name}_{kind}.{ext}");
            string path = $"{Materials}M_{name}.mat";
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (m == null) AssetDatabase.CreateAsset(m = new Material(Shader.Find("NP/Surface")), path);
            m.shader = Shader.Find("NP/Surface");
            Plain(m, Color.gray, 1f, 0f);
            m.SetTexture("_BaseMap", Atlas("Color", "jpg"));
            m.SetTexture("_BumpMap", Atlas("Normal", "jpg"));
            m.SetTexture("_OrmMap", Atlas("ORM", "jpg"));
            m.SetTexture("_MaskMap", Atlas("Team", "png"));
            m.SetColor("_PatchColor", Color.gray);
            m.SetFloat("_Metallic", 1f);
            Toggle(m, "_Team", "_NP_TEAM");
            EditorUtility.SetDirty(m);
        }

        // Ne remplit que les pistes vides : une musique choisie à la main n'est jamais écrasée.
        private static void AssignMusic(MusicSettings m)
        {
            static AudioClip Clip(AudioClip current, string track) => current != null ? current : AssetDatabase.LoadAssetAtPath<AudioClip>($"{Music}{track}.ogg");
            m.menu = Clip(m.menu, "Menu");
            m.calm = Clip(m.calm, "Calme");
            m.tension = Clip(m.tension, "Tension");
            m.victory = Clip(m.victory, "Victoire");
            m.defeat = Clip(m.defeat, "Defaite");
        }

        private static Material MakeMaterial(Mat kind)
        {
            string path = $"{Materials}M_{kind}.mat";
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (m == null) AssetDatabase.CreateAsset(m = new Material(Shader.Find("NP/Surface")), path);
            m.shader = Shader.Find("NP/Surface");
            m.enableInstancing = true;

            // texture, répétition (m), brillance, métal, usure des arêtes, saleté des creux
            switch (kind)
            {
                case Mat.Concrete: Surface(m, "Concrete", 3f, 1f, 0f, 0f, 0.6f); break;
                case Mat.Ceiling: Surface(m, "Ceiling", 3f, 0.8f, 0f, 0f, 0.4f); break;
                case Mat.Floor: Surface(m, "Floor", 3f, 1f, 0f, 0f, 0.4f); break;
                case Mat.Wainscot: Surface(m, "Wainscot", 2f, 1f, 0f, 0f, 0.6f); break;
                case Mat.PaintedMetal: Surface(m, "PaintedMetal", 1f, 1f, 1f, 0.8f, 0.7f); break;
                case Mat.RedPaint: Surface(m, "PaintedMetal", 0.7f, 1.2f, 1f, 0.6f, 0.6f); break;
                case Mat.Hazard:
                    Surface(m, "PaintedMetal", 0.4f, 0.8f, 1f, 0.6f, 0.6f);
                    m.SetTexture("_BaseMap", Tex("T_Hazard_BaseColor"));
                    m.SetFloat("_Gain", 1f);
                    break;
                case Mat.Pipe: Surface(m, "Pipe", 1f, 1f, 1f, 0.4f, 0.8f); break;
                case Mat.DarkMetal: Surface(m, "DarkMetal", 0.8f, 1f, 1f, 0.5f, 0.6f); break;
                case Mat.BrushedMetal: Surface(m, "BrushedMetal", 0.5f, 1f, 1f, 0f, 0.7f); break;
                case Mat.Rubber: Surface(m, "Rubber", 0.5f, 1f, 0f, 0f, 0.4f, new Color(0.17f, 0.17f, 0.17f)); break;
                case Mat.Bakelite: Surface(m, "Rubber", 0.6f, 2f, 0f, 0f, 0.5f, new Color(0.13f, 0.12f, 0.115f)); m.SetFloat("_BumpScale", 0.3f); break;
                case Mat.Paper: Surface(m, "Paper", 0.4f, 1f, 0f, 0f, 0.5f, new Color(0.84f, 0.8f, 0.68f)); break;
                case Mat.Leather: Surface(m, "Leather", 0.5f, 1f, 0f, 0f, 0.7f, new Color(0.36f, 0.24f, 0.16f)); break;
                case Mat.Glass: Plain(m, new Color(0.45f, 0.52f, 0.5f), 0.95f); break;
                case Mat.Neon: Plain(m, Color.white, 0.5f); break;
                case Mat.LampRed: Plain(m, new Color(1f, 0.1f, 0.06f), 0.8f); break;
                case Mat.LampAmber: Plain(m, new Color(1f, 0.55f, 0.08f), 0.8f); break;
                case Mat.LampGreen: Plain(m, new Color(0.15f, 1f, 0.25f), 0.8f); break;
                case Mat.Indicator: Plain(m, Color.white, 0.8f); break;
                case Mat.Decal:
                    Plain(m, Color.white, 0.35f, 0.5f);
                    m.SetTexture("_BaseMap", Tex("T_Decals"));
                    Toggle(m, "_AlphaClip", "_ALPHATEST_ON");
                    m.renderQueue = (int)UnityEngine.Rendering.RenderQueue.AlphaTest;
                    break;
                case Mat.ScreenRadar or Mat.ScreenFire:
                    Plain(m, Color.white, 0.9f);
                    m.SetTexture("_BaseMap", Tex($"T_{kind}"));
                    if (kind == Mat.ScreenRadar) m.SetFloat("_SweepSpeed", 0.25f);
                    Toggle(m, "_Screen", "_NP_SCREEN");
                    break;
            }
            EditorUtility.SetDirty(m);
            return m;
        }

        private static void Surface(Material m, string set, float tile, float smoothness, float metallic, float wear, float grime, Color? color = null)
        {
            m.SetTexture("_BaseMap", Tex($"T_{set}_BaseColor"));
            m.SetTexture("_BumpMap", Tex($"T_{set}_Normal"));
            m.SetTexture("_OrmMap", Tex($"T_{set}_ORM"));
            m.SetFloat("_Gain", 2f);
            m.SetFloat("_TileSize", tile);
            m.SetFloat("_Smoothness", smoothness);
            m.SetFloat("_Metallic", metallic);
            m.SetFloat("_WearAmount", wear);
            m.SetFloat("_GrimeAmount", grime);
            m.SetColor("_BaseColor", color ?? Color.gray);
        }

        // Matière unie : pas de texture de détail (verre, voyants, peau, décalques).
        private static void Plain(Material m, Color color, float smoothness, float grime = 0.3f)
        {
            m.SetTexture("_BaseMap", null);
            m.SetFloat("_Gain", 1f);
            m.SetFloat("_TileSize", 1f);
            m.SetFloat("_Smoothness", smoothness);
            m.SetFloat("_Metallic", 0f);
            m.SetFloat("_WearAmount", 0f);
            m.SetFloat("_GrimeAmount", grime);
            m.SetColor("_BaseColor", color);
        }

        private static void Toggle(Material m, string property, string keyword)
        {
            m.SetFloat(property, 1f);
            m.EnableKeyword(keyword);
        }

        private static Texture2D Tex(string name)
        {
            foreach (string ext in new[] { ".jpg", ".png" })
            {
                var t = AssetDatabase.LoadAssetAtPath<Texture2D>(TexturesDir + name + ext);
                if (t != null) return t;
            }
            Debug.LogError($"Texture absente : {name}");
            return null;
        }
    }
}
