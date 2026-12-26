using System.IO;
using NuclearProtection.Rooms;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace NuclearProtection.EditorTools
{
    /// <summary>
    /// Outil de contrôle visuel : en Play Mode, photographie chaque poste et les vues d'ensemble des bunkers
    /// toujours aux mêmes endroits (comparaison avant / après). Images dans Temp/Captures/&lt;dossier&gt;.
    /// </summary>
    public static class VisualCapture
    {
        [MenuItem("Nuclear Protection/Captures visuelles (Play Mode)")]
        private static void Menu() => CaptureAll("manuel");

        public static string CaptureAll(string folder)
        {
            if (!Application.isPlaying || BunkerBuilder.CurrentPlan == null) return "Play Mode requis (scène Game).";
            string dir = Path.GetFullPath($"Temp/Captures/{folder}");
            Directory.CreateDirectory(dir);

            var go = new GameObject("CameraCapture");
            var cam = go.AddComponent<Camera>();
            cam.nearClipPlane = 0.02f;
            cam.fieldOfView = 70f;
            var data = cam.GetUniversalAdditionalCameraData();
            data.renderPostProcessing = true;
            data.antialiasing = AntialiasingMode.SubpixelMorphologicalAntiAliasing;

            var plan = BunkerBuilder.CurrentPlan;
            foreach (var b in plan.Bunkers)
            {
                float x = b.Size.x / 2f - 0.5f, z = b.Size.y / 2f - 0.5f;
                Shot(cam, dir, $"bunker{b.Index}_NE", b.Center + new Vector3(-x, 1.75f, -z), b.Center + new Vector3(x, 0.9f, z));
                Shot(cam, dir, $"bunker{b.Index}_SO", b.Center + new Vector3(x, 1.75f, z), b.Center + new Vector3(-x, 0.9f, -z));
                Shot(cam, dir, $"bunker{b.Index}_porte", b.Center + new Vector3(0.5f, 1.65f, 0.5f), b.Center + new Vector3(x, 1.3f, 0f));
                Shot(cam, dir, $"bunker{b.Index}_nord", b.Center + new Vector3(0, 1.65f, -0.5f), b.Center + new Vector3(0, 1.8f, z));
            }

            cam.fieldOfView = 50f;
            foreach (var s in plan.Stations)
            {
                var front = Quaternion.Euler(0, s.YRotation, 0) * Vector3.back;
                var side = Vector3.Cross(Vector3.up, front) * 0.6f;
                Shot(cam, dir, $"poste{s.Id:00}_{s.Type}_{s.Team}", s.Position + front * 1.7f + side + Vector3.up * 1.65f, s.Position + Vector3.up * 0.85f);
            }
            Object.Destroy(go);
            return dir;
        }

        public static void Shot(Camera cam, string dir, string name, Vector3 from, Vector3 to, int w = 1280, int h = 720)
        {
            cam.transform.SetPositionAndRotation(from, Quaternion.LookRotation(to - from));
            var rt = RenderTexture.GetTemporary(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            cam.targetTexture = rt;
            cam.Render();
            var old = RenderTexture.active;
            RenderTexture.active = rt;
            var tex = new Texture2D(w, h, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);
            tex.Apply();
            RenderTexture.active = old;
            cam.targetTexture = null;
            RenderTexture.ReleaseTemporary(rt);
            File.WriteAllBytes(Path.Combine(dir, name + ".png"), tex.EncodeToPNG());
            Object.DestroyImmediate(tex);
        }
    }
}
