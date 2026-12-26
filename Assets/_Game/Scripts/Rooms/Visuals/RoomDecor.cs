using System.Collections.Generic;
using NuclearProtection.Config;
using NuclearProtection.Core;
using UnityEngine;

namespace NuclearProtection.Rooms.Visuals
{
    /// <summary>
    /// Décor d'un bunker (sans collision, purement visuel) : soubassement peint, poutres, néons, tuyaux,
    /// chemin de câbles, portes blindées scellées, horloge et objets muraux placés là où aucun poste ne gêne.
    /// </summary>
    public class RoomDecor
    {
        private enum Wall { North, South, East, West }

        private const float PipeModule = 2.5f;   // longueur des modules PipeRun et CableTray
        private const float DoorHalfWidth = 1.35f, DoorCenterHeight = 1.2f;

        private readonly Transform _root;
        private readonly BunkerPlan _plan;
        private readonly BunkerInfo _b;
        private readonly VisualSettings _v;
        private readonly GameConfig _config;
        private readonly float _w, _d, _h;
        private readonly List<(Wall wall, float along, float half)> _used = new();

        /// <summary>Hauteur du centre de l'horloge : sous les tuyaux du mur nord.</summary>
        public static float ClockHeight(float wallHeight) => wallHeight - 0.85f;

        /// <summary>Taille des chiffres pour tenir dans la fenêtre du boîtier (1,34 x 0,36 m).</summary>
        public static float ClockTextSize(bool withSeconds) => withSeconds ? 0.048f : 0.064f;

        public static void Build(Transform root, BunkerPlan plan, BunkerInfo b, GameConfig config) => new RoomDecor(root, plan, b, config).BuildAll();

        private RoomDecor(Transform root, BunkerPlan plan, BunkerInfo b, GameConfig config)
        {
            _root = root; _plan = plan; _b = b; _config = config; _v = config.visuals;
            _w = b.Size.x; _d = b.Size.y; _h = config.rooms.wallHeight;
        }

        private void BuildAll()
        {
            bool shared = _plan.Bunkers.Count == 1;
            Wainscot(_v.wainscotHeight);
            NeonsAndBeams();
            Run("PipeRun", Wall.North);
            Run("CableTray", Wall.South);
            Door(Wall.East);
            Door(Wall.West);

            float high = ClockHeight(_h);
            ModelKit.Spawn("ClockHousing", _root, At(Wall.North, 0f, high));
            _used.Add((Wall.North, 0f, 0.85f));

            // Bunker commun : chaque moitié reçoit ses propres objets.
            float quarter = _w / 4f;
            foreach (float cx in shared ? new[] { -quarter, quarter } : new[] { 0f })
            {
                Place("WallSign", Wall.North, cx - 2.2f, high, 0.65f, false);
                Place("Loudspeaker", Wall.North, cx + 1.7f, high, 0.3f, false);
                Place("PosterFrame", Wall.South, cx - 2.6f, 1.75f, 0.6f, true);
                Place("VentGrille", Wall.South, cx + 1.9f, _h - 0.85f, 0.45f, false);
                PlaceToCeiling("JunctionBox", Wall.South, cx + 2.9f, 0.25f);
            }
            Place("Extinguisher", Wall.West, -2.1f, 0.95f, 0.25f, true);
            Place("Extinguisher", Wall.East, -2.1f, 0.95f, 0.25f, true);
            Place("PosterFrame", Wall.East, 2.3f, 1.75f, 0.6f, true);
            Place("VentGrille", Wall.West, 2.4f, _h - 0.7f, 0.45f, false);

            if (shared) // ligne jaune au sol entre l'espace Radar et l'espace Tir
                Shapes.Box(_root, "LigneCentrale", new Vector3(0, 0.004f, 0), new Vector3(0.12f, 0.008f, _d), MaterialKit.Get(Mat.Hazard, null, true));
        }

        // ---------- Murs ----------
        private float Length(Wall wall) => wall is Wall.North or Wall.South ? _w : _d;
        private static float Yaw(Wall wall) => wall switch { Wall.North => 0f, Wall.South => 180f, Wall.East => 90f, _ => -90f }; // -Z local = vers l'intérieur

        private Vector3 At(Wall wall, float along, float y) => wall switch
        {
            Wall.North => new Vector3(along, y, _d / 2f),
            Wall.South => new Vector3(along, y, -_d / 2f),
            Wall.East => new Vector3(_w / 2f, y, along),
            _ => new Vector3(-_w / 2f, y, along)
        };

        // Pose un objet mural au plus près de la place voulue, sans recouvrir une porte, un autre objet ou (low) un poste.
        private Transform Place(string model, Wall wall, float along, float y, float half, bool low)
        {
            float limit = Length(wall) / 2f - half - 0.15f;
            for (float step = 0f; step <= limit * 2f; step += 0.2f)
                foreach (float a in new[] { along + step, along - step })
                {
                    if (Mathf.Abs(a) > limit || !IsFree(wall, a, half, low)) continue;
                    _used.Add((wall, a, half));
                    return ModelKit.Spawn(model, _root, At(wall, a, y), Yaw(wall));
                }
            return null; // mur plein : on s'en passe
        }

        private bool IsFree(Wall wall, float along, float half, bool low)
        {
            foreach (var u in _used)
                if (u.wall == wall && Mathf.Abs(u.along - along) < u.half + half + 0.1f) return false;
            if (!low) return true;
            foreach (var s in _plan.Stations)
            {
                if (s.BunkerIndex != _b.Index) continue;
                var p = s.Position - _b.Center;
                bool x = wall is Wall.North or Wall.South;
                float toWall = Mathf.Abs((x ? p.z : p.x) - (x ? At(wall, 0, 0).z : At(wall, 0, 0).x));
                _config.rooms.GetLook(s.Type, out var size, out _);
                if (toWall < 1.3f && Mathf.Abs((x ? p.x : p.z) - along) < half + Mathf.Max(size.x, size.z) / 2f + 0.15f) return false;
            }
            return true;
        }

        // Boîte de dérivation : remontée pour que ses gaines touchent le plafond.
        private void PlaceToCeiling(string model, Wall wall, float along, float half)
        {
            var t = Place(model, wall, along, 0f, half, true);
            if (t != null) t.localPosition += Vector3.up * (_h + _root.position.y - ModelKit.Top(t));
        }

        // ---------- Éléments ----------
        // Bas des murs peint en vert militaire, avec une baguette sombre.
        private void Wainscot(float height)
        {
            if (height <= 0f) return;
            const float e = 0.02f;
            var paint = MaterialKit.Get(Mat.Wainscot, null, true);
            var trim = MaterialKit.Get(Mat.DarkMetal, null, true);
            foreach (var wall in new[] { Wall.North, Wall.South, Wall.East, Wall.West })
            {
                bool x = wall is Wall.North or Wall.South;
                var size = x ? new Vector3(_w, height, e) : new Vector3(e, height, _d);
                var inward = Quaternion.Euler(0, Yaw(wall), 0) * Vector3.back;
                Shapes.Box(_root, $"Soubassement_{wall}", At(wall, 0, height / 2f) + inward * e / 2f, size, paint);
                Strip("Baguette", height, 0.04f, 0.035f);
                Strip("Plinthe", 0.05f, 0.1f, 0.03f);

                void Strip(string stripName, float y, float tall, float thick) =>
                    Shapes.Box(_root, $"{stripName}_{wall}", At(wall, 0, y) + inward * thick / 2f, x ? new Vector3(_w, tall, thick) : new Vector3(thick, tall, _d), trim);
            }
        }

        // Rangées de tubes néon au plafond (environ un tous les 3 m), séparées par des poutres en béton.
        private void NeonsAndBeams()
        {
            int cols = Mathf.Max(1, Mathf.RoundToInt(_w / 3f));
            for (int c = 0; c < cols; c++)
            {
                float x = -_w / 2f + (c + 0.5f) * _w / cols;
                for (int row = -1; row <= 1; row += 2)
                {
                    var neon = ModelKit.Spawn("NeonFixture", _root, new Vector3(x, _h, row * _d / 4f));
                    ModelKit.NoShadow(neon);
                    PoweredLight.Attach(ModelKit.Part(neon, "Tube"), TeamAt(x), false, _v.neonColor, _v.neonGlow);
                }
                if (c > 0)
                    Shapes.Box(_root, $"Poutre_{c}", new Vector3(-_w / 2f + c * _w / cols, _h - 0.08f, 0), new Vector3(0.28f, 0.16f, _d), MaterialKit.Get(Mat.Concrete, null, true));
            }
        }

        // Modules mis bout à bout le long d'un mur, légèrement étirés pour tomber juste.
        private void Run(string model, Wall wall)
        {
            int n = Mathf.Max(1, Mathf.RoundToInt(_w / PipeModule));
            for (int i = 0; i < n; i++)
            {
                var t = ModelKit.Spawn(model, _root, At(wall, -_w / 2f + (i + 0.5f) * _w / n, _h), Yaw(wall));
                t.localScale = new Vector3(_w / n / PipeModule, 1f, 1f);
            }
        }

        // Porte blindée ronde (scellée : les bunkers sont isolés) et sa lampe de secours.
        private void Door(Wall wall)
        {
            ModelKit.Spawn("BlastDoor", _root, At(wall, 0f, DoorCenterHeight), Yaw(wall));
            var lamp = ModelKit.Spawn("EmergencyLight", _root, At(wall, 0f, Mathf.Min(_h - 0.2f, 2.62f)), Yaw(wall));
            float x = At(wall, 0f, 0f).x;
            PoweredLight.Attach(ModelKit.Part(lamp, ModelKit.Indicator), TeamAt(x), true, _config.fuse.emergencyLightColor, _v.lampGlow * 2f);
            _used.Add((wall, 0f, DoorHalfWidth));
        }

        // Équipe dont l'espace contient cette position (repère du bunker).
        private TeamId TeamAt(float x)
        {
            if (_plan.Bunkers.Count == 1) return x < 0f ? TeamId.Radar : TeamId.Tir;
            return _plan.BunkerOf(TeamId.Radar) == _b.Index ? TeamId.Radar : TeamId.Tir;
        }
    }
}
