using System;
using NuclearProtection.Config;
using NuclearProtection.Core;
using NuclearProtection.Fuse;
using NuclearProtection.Network;
using NuclearProtection.Phone;
using NuclearProtection.Rooms.Visuals;
using UnityEngine;

namespace NuclearProtection.Rooms
{
    /// <summary>
    /// Construit localement (sur chaque machine) les bunkers et leurs postes
    /// à partir du BunkerPlan. Aucune géométrie n'est synchronisée : elle est identique partout.
    /// </summary>
    public class BunkerBuilder : MonoBehaviour
    {
        [SerializeField] private GameConfig config;

        public static BunkerPlan CurrentPlan { get; private set; }
        public static event Action<BunkerPlan> Built;

        private void Start()
        {
            // Hors réseau (test direct de la scène), on prend la disposition 4 joueurs.
            var layout = MatchSession.Instance != null ? MatchSession.Instance.Layout.Value : config.network.fourPlayerLayout;
            CurrentPlan = new BunkerPlan(config, layout);
            MaterialKit.Init(config);
            PostFxSetup.Create(transform, config.visuals);

            foreach (var b in CurrentPlan.Bunkers) BuildShell(b);
            foreach (var s in CurrentPlan.Stations) BuildStation(s);

            // Lumière, bourdonnement et panne : par équipe (dans le bunker commun, chaque moitié a les siens).
            foreach (var team in new[] { TeamId.Radar, TeamId.Tir })
                TeamAmbience.Create(transform, team, CurrentPlan.TeamOrigin(team), CurrentPlan.TeamSpaceSize(team), config);
            BunkerVoice.Create(transform, CurrentPlan, config);
            Built?.Invoke(CurrentPlan);
        }

        private void OnDestroy()
        {
            StationRegistry.Clear();
            CurrentPlan = null;
        }

        // Sol, plafond, 4 murs, décor et horloge murale d'un bunker.
        private void BuildShell(BunkerInfo b)
        {
            var r = config.rooms;
            var root = new GameObject($"Bunker_{b.Index}").transform;
            root.SetParent(transform, false);
            root.position = b.Center;

            float h = r.wallHeight, t = r.wallThickness, w = b.Size.x, d = b.Size.y;
            // Textures projetées en mètres dans le monde : aucune répétition à régler par mur.
            Box(root, "Sol", new Vector3(0, -t / 2, 0), new Vector3(w + 2 * t, t, d + 2 * t), Mat.Floor);
            Box(root, "Plafond", new Vector3(0, h + t / 2, 0), new Vector3(w + 2 * t, t, d + 2 * t), Mat.Ceiling);
            Box(root, "Mur_Nord", new Vector3(0, h / 2, d / 2 + t / 2), new Vector3(w + 2 * t, h, t), Mat.Concrete);
            Box(root, "Mur_Sud", new Vector3(0, h / 2, -d / 2 - t / 2), new Vector3(w + 2 * t, h, t), Mat.Concrete);
            Box(root, "Mur_Est", new Vector3(w / 2 + t / 2, h / 2, 0), new Vector3(t, h, d), Mat.Concrete);
            Box(root, "Mur_Ouest", new Vector3(-w / 2 - t / 2, h / 2, 0), new Vector3(t, h, d), Mat.Concrete);
            bool decor = config.visuals.buildDecor;
            if (decor) RoomDecor.Build(root, CurrentPlan, b, config);
            RoomReflection.Create(root, new Vector3(w, h, d));

            // Horloge murale sur le mur nord, lisible depuis l'intérieur.
            var clock = TextLabel.Create(root, "HorlogeMurale", "00:00", decor ? RoomDecor.ClockTextSize(config.duration.clockShowSeconds) : 0.12f);
            clock.color = config.ui.accent;
            clock.transform.localPosition = new Vector3(0, RoomDecor.ClockHeight(h), d / 2 - (decor ? 0.035f : 0.02f)); // devant le boîtier
            clock.gameObject.AddComponent<WallClockDisplay>();
        }

        private void BuildStation(StationInfo info)
        {
            config.rooms.GetLook(info.Type, out var size, out var color);
            // Racine au sol, non mise à l'échelle : la boîte de collision = zone d'interaction, le modèle est dessous.
            var go = new GameObject($"Poste_{info.Id}_{info.Type}_{info.Team}");
            go.transform.SetParent(transform, false);
            go.transform.SetPositionAndRotation(info.Position, Quaternion.Euler(0, info.YRotation, 0));
            var box = go.AddComponent<BoxCollider>();
            box.center = Vector3.up * size.y / 2;
            box.size = size;

            var indicator = StationModels.Build(go.transform, info.Type, size, config.rooms.wallHeight, out float top);
            var station = go.AddComponent<Station>();
            station.Init(info, color, indicator, StationModels.HasScreen(info.Type) ? config.visuals.screenGlow : config.visuals.lampGlow);
            StationRegistry.Register(station);

            var label = TextLabel.Create(transform, $"Etiquette_{info.Id}", config.ui.LabelFor(info.Type), config.ui.worldLabelSize);
            label.color = config.ui.worldLabelColor;
            label.transform.position = info.Position + Vector3.up * (top + 0.2f);
            label.gameObject.AddComponent<LabelBillboard>();
        }

        // Mur, sol ou plafond (avec collision, contrairement au décor).
        private static void Box(Transform parent, string name, Vector3 localPos, Vector3 size, Mat surface)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = name;
            go.transform.SetParent(parent, false);
            go.transform.localPosition = localPos;
            go.transform.localScale = size;
            go.GetComponent<Renderer>().sharedMaterial = MaterialKit.Get(surface, null, true);
        }
    }
}
