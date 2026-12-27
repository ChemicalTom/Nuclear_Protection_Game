using System.IO;
using System.Linq;
using System.Text;
using NuclearProtection.Config;
using NuclearProtection.Player;
using UnityEditor;
using UnityEngine;

namespace NuclearProtection.EditorTools
{
    /// <summary>
    /// Contrôle de l'animation sans lancer le jeu : photographie chaque allure image par image et mesure
    /// le glissement des pieds posés. Images dans Temp/Captures/rig.
    /// </summary>
    public static class CharacterFilmStrip
    {
        private const float Dt = 1f / 60f, Altitude = 500f; // loin au-dessus de la scène ouverte

        private static GameObject _world;
        private static Camera _cam;
        private static GameConfig _config;
        private static StringBuilder _report;

        [MenuItem("Nuclear Protection/Art/Pellicule d'animation")]
        private static void Menu() => Debug.Log(CaptureAll());

        public static string Folder => Path.GetFullPath("Temp/Captures/rig");

        public static string CaptureAll()
        {
            _config = AssetDatabase.LoadAssetAtPath<GameConfig>(AssetDatabase.GUIDToAssetPath(AssetDatabase.FindAssets("t:GameConfig")[0]));
            _report = new StringBuilder();
            if (Directory.Exists(Folder)) Directory.Delete(Folder, true);
            Directory.CreateDirectory(Folder);
            _world = new GameObject("Pellicule") { hideFlags = HideFlags.DontSave };
            try
            {
                BuildSet();
                float walk = _config.player.walkSpeed, run = _config.player.sprintSpeed;
                Film("a_lent", 0, Vector3.forward * 1.5f, 0f);
                Film("b_marche", 1, Vector3.forward * walk, 0f);
                Film("c_course", 2, Vector3.forward * run, 0f);
                Film("d_recul", 1, Vector3.back * walk, 0f);
                Film("e_cote", 0, Vector3.right * walk, 0f, front: true);
                Film("f_repos", 1, Vector3.zero, 25f, front: true);
                Film("g_poste", 2, Vector3.zero, 10f, front: true, busy: true);
                Film("h_tourne", 0, Vector3.zero, 0f, front: true, spin: 120f);
            }
            finally
            {
                Object.DestroyImmediate(_world);
            }
            return _report.ToString();
        }

        private static void BuildSet()
        {
            _cam = Child("Camera").AddComponent<Camera>();
            _cam.fieldOfView = 30f;
            _cam.clearFlags = CameraClearFlags.SolidColor;
            _cam.backgroundColor = new Color(0.3f, 0.33f, 0.36f);
            _cam.nearClipPlane = 0.05f;
            _cam.farClipPlane = 30f;
            var sun = Child("Soleil").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.intensity = 1.6f;
            sun.shadows = LightShadows.Soft;
            sun.transform.rotation = Quaternion.Euler(40f, -150f, 0f);
            var floor = GameObject.CreatePrimitive(PrimitiveType.Cube).transform;
            floor.SetParent(_world.transform);
            floor.position = new Vector3(0f, Altitude - 0.05f, 0f);
            floor.localScale = new Vector3(60f, 0.1f, 60f);
        }

        private static GameObject Child(string name)
        {
            var go = new GameObject(name);
            go.transform.SetParent(_world.transform);
            return go;
        }

        private static void Film(string name, int character, Vector3 velocity, float pitch, bool front = false, bool busy = false, float spin = 0f)
        {
            var s = _config.avatar;
            var choice = s.characters[character];
            var player = Child(name).transform;
            player.position = new Vector3(0f, Altitude, 0f);
            var rig = new CharacterRig(_config.visuals.art.FindModel(choice.model).prefab, player, choice.armSpread, s.animation);
            var material = new Material(rig.Renderer.sharedMaterial);
            material.SetColor("_BaseColor", s.radarUniform);
            material.SetColor("_PatchColor", s.radarPatch);
            rig.Renderer.enabled = false; // on photographie une copie figée : le maillage animé n'est pas à jour hors Play Mode
            var mesh = new UnityEngine.Mesh();
            var copy = Child("Copie");
            copy.AddComponent<MeshFilter>().sharedMesh = mesh;
            copy.AddComponent<MeshRenderer>().sharedMaterial = material;

            var bones = player.GetComponentsInChildren<Transform>().GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());
            Transform[] toes = { bones["LeftToes"], bones["RightToes"] };
            void Advance()
            {
                player.position += velocity * Dt;
                player.Rotate(0f, spin * Dt, 0f);
                rig.Animate(pitch, busy, Dt);
            }

            for (int i = 0; i < 90; i++) Advance();
            var last = toes.Select(t => t.position).ToArray();
            const int shots = 8;
            float speed = velocity.magnitude, run = Mathf.Clamp01(speed / s.animation.runSpeed);
            float period = speed > 0f ? Mathf.Lerp(s.animation.strideLength.x, s.animation.strideLength.y, run) / speed : 2f;
            int frames = Mathf.Max(shots, Mathf.RoundToInt(period / Dt)), contacts = 0, airborne = 0, shot = 0;
            float slip = 0f, low = 9f, high = 0f, hipLow = 9f, hipHigh = 0f;
            for (int i = 0; i < frames; i++)
            {
                Advance();
                int down = 0;
                for (int f = 0; f < 2; f++)
                {
                    Vector3 p = toes[f].position, d = (p - last[f]) / Dt;
                    last[f] = p;
                    float y = p.y - Altitude;
                    low = Mathf.Min(low, y);
                    high = Mathf.Max(high, y);
                    if (y > 0.055f) continue;
                    down++;
                    contacts++;
                    slip += new Vector2(d.x, d.z).magnitude;
                }
                if (down == 0) airborne++;
                float hip = bones["Hips"].position.y - Altitude;
                hipLow = Mathf.Min(hipLow, hip);
                hipHigh = Mathf.Max(hipHigh, hip);
                if (i != shot * frames / shots) continue;
                rig.Renderer.BakeMesh(mesh, true);
                var source = rig.Renderer.transform;
                copy.transform.SetPositionAndRotation(source.position, source.rotation);
                copy.transform.localScale = source.lossyScale;
                Vector3 center = player.position + Vector3.up * 0.95f;
                if (shot == 1 && speed == 0f) VisualCapture.Shot(_cam, Folder, $"gros_plan_{name}", center + new Vector3(1.1f, 0.5f, 2f), center + Vector3.up * 0.3f, 900, 900);
                VisualCapture.Shot(_cam, Folder, $"{name}_{shot++}", center + (front ? new Vector3(1.6f, 0.3f, 4f) : new Vector3(4.2f, 0.25f, 1f)), center, 230, 330);
            }
            _report.AppendLine($"{name} : glissement {(contacts > 0 ? slip / contacts : 0f):F2} m/s, orteils {low:F3}..{high:F3} m, bassin {hipLow:F3}..{hipHigh:F3} m, en l'air {airborne}/{frames}");
            Object.DestroyImmediate(material);
            Object.DestroyImmediate(mesh);
            Object.DestroyImmediate(copy);
            Object.DestroyImmediate(player.gameObject);
        }
    }
}
