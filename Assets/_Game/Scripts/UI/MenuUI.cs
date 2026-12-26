using NuclearProtection.Music;
using NuclearProtection.Network;
using Unity.Netcode;
using UnityEngine;

namespace NuclearProtection.UI
{
    /// <summary>
    /// Menu principal (IMGUI, thème terminal) : identité, puis Héberger (en ligne ou local, durée, seed) ou Rejoindre (code ou IP).
    /// Affiché uniquement quand on n'est pas connecté.
    /// </summary>
    public class MenuUI : MonoBehaviour
    {
        private const float ColumnWidth = 330f, Gap = 16f;
        private static readonly string[] HostModes = { "En ligne (code)", "Local (IP)" };

        private string _name, _port, _address = "", _customMinutes = "10", _seed = "";
        private int _hostMode; // 0 = en ligne (code), 1 = réseau local (IP)
        private int _durationChoice; // index dans les préréglages ; = longueur => personnalisé
        private readonly GuideWindow _guide = new();

        /// <summary>Ouvre le guide sur une page (bouton du menu, tests).</summary>
        public void OpenGuide(int page = 0)
        {
            _guide.Page = page;
            _guide.IsOpen = true;
        }

        private readonly PanelScroll _hostScroll = new(), _joinScroll = new();

        private ConnectionManager Cm => ConnectionManager.Instance;

        private void Start()
        {
            if (Cm == null || Cm.Config == null) return;
            _name = Cm.Config.network.defaultPlayerName;
            _port = Cm.Config.network.defaultPort.ToString();
            _hostMode = Cm.Config.network.onlineByDefault ? 0 : 1;
        }

        private void OnGUI()
        {
            var nm = NetworkManager.Singleton;
            if (nm == null || Cm == null || Cm.Config == null || _name == null) return;
            if (nm.IsListening || nm.ShutdownInProgress) return;

            UiTheme.Begin();
            var size = UiTheme.Size;
            UiTheme.DrawBackdrop();
            if (_guide.IsOpen) { _guide.Draw(Cm.Config.guide); return; }

            float total = ColumnWidth * 2 + Gap;
            float x = (size.x - total) / 2f, y = Mathf.Max(10f, size.y * 0.06f);

            GUI.Label(new Rect(0, y, size.x, 44), "NUCLEAR PROTECTION", UiTheme.Title);
            GUI.Label(new Rect(0, y + 42, size.x, 22), UiTheme.Dim("POSTE DE COMMANDEMENT — DÉFENSE AÉRIENNE"), UiTheme.Center);
            y += 76;

            GUI.enabled = Cm.Pending == null; // tout est gelé pendant une connexion en ligne
            DrawIdentity(new Rect(x, y, total, 74));
            y += 84;
            float colHeight = Mathf.Max(220f, size.y - y - 60f);
            DrawHostSection(new Rect(x, y, ColumnWidth, colHeight));
            DrawJoinSection(new Rect(x + ColumnWidth + Gap, y, ColumnWidth, colHeight));

            GUI.enabled = true;

            float bottom = y + colHeight + 8;
            if (GUI.Button(new Rect(x, bottom, 190, 30), Cm.Config.guide.buttonLabel)) OpenGuide();
            DrawMusicVolume(new Rect(x + 206, bottom, total - 412, 30));
            if (Cm.Pending != null)
                GUI.Label(new Rect(x, bottom + 32, total, 22), UiTheme.Warn(Cm.Pending), UiTheme.Center);
            else if (!string.IsNullOrEmpty(Cm.LastError))
                GUI.Label(new Rect(x, bottom + 32, total, 22), UiTheme.Bad(Cm.LastError), UiTheme.Center);
            if (GUI.Button(new Rect(x + total - 190, bottom, 190, 30), DisplayControl.IsFullscreen ? "Fenêtré (F11)" : "Plein écran (F11)"))
                DisplayControl.ToggleFullscreen();
        }

        private static void DrawMusicVolume(Rect r)
        {
            string state = MusicPlayer.Muted ? "coupée" : $"{Mathf.RoundToInt(MusicPlayer.Volume * 100f)} %";
            GUI.Label(new Rect(r.x, r.y - 4, r.width, 20), UiTheme.Dim($"MUSIQUE : {state} (F10)"), UiTheme.Center);
            float volume = GUI.HorizontalSlider(new Rect(r.x, r.y + 18, r.width, 12), MusicPlayer.Volume, 0f, 1f);
            if (Mathf.Approximately(volume, MusicPlayer.Volume)) return;
            MusicPlayer.Volume = volume;
            MusicPlayer.Muted = false; // bouger le curseur remet la musique
        }

        private void DrawIdentity(Rect r)
        {
            var inner = UiTheme.Panel(r);
            float half = (inner.width - Gap) / 2f;
            GUI.Label(new Rect(inner.x, inner.y, half, 20), UiTheme.Dim("INDICATIF (ton nom)"));
            _name = GUI.TextField(new Rect(inner.x, inner.y + 22, half, 30), _name, 20);
            GUI.Label(new Rect(inner.x + half + Gap, inner.y, half, 20), UiTheme.Dim("PORT UDP (réseau local)"));
            _port = GUI.TextField(new Rect(inner.x + half + Gap, inner.y + 22, half, 30), _port, 5);
        }

        private void DrawHostSection(Rect r)
        {
            var inner = UiTheme.Panel(r, "» HÉBERGER");
            // Bouton fixe en bas du panneau : toujours visible, même si les réglages défilent.
            if (GUI.Button(new Rect(inner.x, inner.yMax - 38f, inner.width, 38f), "CRÉER LA PARTIE") && TryParsePort(out var port))
            {
                int? seed = int.TryParse(_seed, out var s) ? s : null;
                if (_hostMode == 0) Cm.HostOnline(_name, SelectedMinutes(), seed);
                else Cm.Host(_name, port, SelectedMinutes(), seed);
            }
            inner.height -= 42f;

            _hostScroll.Begin(inner);
            GUILayout.Label(UiTheme.Dim("CONNEXION"));
            _hostMode = GUILayout.Toolbar(_hostMode, HostModes, GUILayout.Height(30));
            GUILayout.Label(_hostMode == 0 ? "Tes amis entrent un code, même s'ils sont sur un autre réseau." : "Tes amis entrent ton IP (même wifi, ou VPN).", UiTheme.Small);
            GUILayout.Label(UiTheme.Dim("DURÉE DE LA PARTIE"));
            var presets = Cm.Config.duration.presetMinutes;
            var labels = new string[presets.Length + 1];
            for (int i = 0; i < presets.Length; i++) labels[i] = $"{presets[i]} min";
            labels[presets.Length] = "Perso";
            _durationChoice = GUILayout.Toolbar(_durationChoice, labels, GUILayout.Height(30));

            if (_durationChoice == presets.Length)
            {
                var d = Cm.Config.duration;
                GUILayout.Label(UiTheme.Dim($"MINUTES ({d.customMinMinutes}-{d.customMaxMinutes})"));
                _customMinutes = GUILayout.TextField(_customMinutes, 3);
            }

            GUILayout.Label(UiTheme.Dim("SEED (vide = aléatoire)"));
            _seed = GUILayout.TextField(_seed, 11);
            _hostScroll.End();
        }

        private void DrawJoinSection(Rect r)
        {
            var inner = UiTheme.Panel(r, "» REJOINDRE");
            if (GUI.Button(new Rect(inner.x, inner.yMax - 38f, inner.width, 38f), "SE CONNECTER") && TryParsePort(out var port))
                Cm.Join(_name, _address, port);
            inner.height -= 42f;

            _joinScroll.Begin(inner);
            GUILayout.Label(UiTheme.Dim("CODE DE LA PARTIE (ou IP)"));
            _address = GUILayout.TextField(_address, 20);
            GUILayout.Label("L'hôte voit le code (ou son IP) dans le lobby.", UiTheme.Small);
            _joinScroll.End();
        }

        private int SelectedMinutes()
        {
            var presets = Cm.Config.duration.presetMinutes;
            if (_durationChoice < presets.Length) return presets[_durationChoice];
            return Cm.Config.duration.ClampCustom(int.TryParse(_customMinutes, out var m) ? m : 0);
        }

        private bool TryParsePort(out ushort port)
        {
            if (ushort.TryParse(_port, out port) && port > 0) return true;
            port = Cm.Config.network.defaultPort;
            _port = port.ToString();
            return true; // Port invalide : on revient au port par défaut.
        }
    }
}
