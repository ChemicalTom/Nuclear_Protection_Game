using System.Collections.Generic;
using NuclearProtection.Core;
using NuclearProtection.Network;
using Unity.Netcode;
using UnityEngine;

namespace NuclearProtection.UI
{
    /// <summary>
    /// Lobby (IMGUI, thème terminal) : adresses de l'hôte, paramètres, colonnes d'équipe, bouton Lancer.
    /// Pendant la partie, affiche seulement un bouton Quitter.
    /// </summary>
    public class LobbyUI : MonoBehaviour
    {
        private const float Width = 680f, Gap = 16f;

        private const float ScrollBarWidth = 20f;

        private List<string> _ips;
        private Vector2 _scroll;
        private readonly PanelScroll _infoScroll = new(), _radarScroll = new(), _tirScroll = new();
        private float _contentHeight; // hauteur du lobby mesurée à la frame précédente

        private void OnGUI()
        {
            var nm = NetworkManager.Singleton;
            var session = MatchSession.Instance;
            if (nm == null || !nm.IsListening) { _ips = null; return; }

            UiTheme.Begin();
            if (session == null) { GUI.Label(new Rect(0, 0, UiTheme.Size.x, UiTheme.Size.y), "Connexion…", UiTheme.Center); return; }

            if (session.HasStarted.Value)
            {
                if (GUI.Button(new Rect(10, 10, 100, 30), "Quitter")) ConnectionManager.Instance.Leave();
                return;
            }
            DrawLobby(nm, session);
        }

        private void DrawLobby(NetworkManager nm, MatchSession session)
        {
            UiTheme.DrawBackdrop();
            var size = UiTheme.Size;

            // Défilement si le lobby dépasse l'écran (ex. curseurs du mode Perso sur un petit écran).
            bool scroll = _contentHeight > size.y;
            float viewWidth = scroll ? size.x - ScrollBarWidth : size.x;
            if (scroll) _scroll = GUI.BeginScrollView(new Rect(0, 0, size.x, size.y), _scroll, new Rect(0, 0, viewWidth, _contentHeight));
            else _scroll = Vector2.zero;

            float x = (viewWidth - Width) / 2f, y = Mathf.Max(10f, size.y * 0.05f);

            GUI.Label(new Rect(0, y, size.x, 44), "SALLE DE BRIEFING", UiTheme.Title);
            y += 52;

            // Paramètres de la partie (et adresses à communiquer, côté hôte).
            float infoHeight = nm.IsHost ? 148f : 84f;
            var info = UiTheme.Panel(new Rect(x, y, Width, infoHeight));
            _infoScroll.Begin(info);
            GUILayout.Label($"{UiTheme.Dim("DURÉE")} {UiTheme.Ok(session.DurationMinutes.Value + " min")}      {UiTheme.Dim("SEED")} {UiTheme.Ok(session.Seed.Value.ToString())}");
            var players = session.Snapshot();
            GUILayout.Label($"{UiTheme.Dim("BUNKER")} {UiTheme.Ok(LayoutText(TeamRules.LayoutFor(players.Count, ConnectionManager.Instance.Config.network)))}");
            if (nm.IsHost && ConnectionManager.Instance.JoinCode is { } code) DrawJoinCode(code);
            else if (nm.IsHost) DrawHostAddresses();
            _infoScroll.End();
            y += infoHeight + 10;

            float diffHeight = DifficultyLobbyPanel.Height(nm.IsHost, session.Difficulty.Value);
            DifficultyLobbyPanel.Draw(new Rect(x, y, Width, diffHeight), session, nm.IsHost);
            y += diffHeight + 10;

            if (session.TryGetPlayer(nm.LocalClientId, out var me))
            {
                CharacterLobbyPanel.Draw(new Rect(x, y, Width, CharacterLobbyPanel.Height), session, me);
                y += CharacterLobbyPanel.Height + 10;
            }

            float colWidth = (Width - Gap) / 2f, colHeight = Mathf.Clamp(size.y - y - 110f, 160f, 260f);
            DrawTeam(new Rect(x, y, colWidth, colHeight), TeamId.Radar, players, nm.LocalClientId, session, _radarScroll);
            DrawTeam(new Rect(x + colWidth + Gap, y, colWidth, colHeight), TeamId.Tir, players, nm.LocalClientId, session, _tirScroll);
            y += colHeight + 10;

            if (nm.IsHost)
            {
                string blocker = session.StartBlocker();
                GUI.enabled = blocker == null;
                if (GUI.Button(new Rect(x, y, Width - 130, 40), "LANCER LA PARTIE")) session.ServerStartGame();
                GUI.enabled = true;
                if (blocker != null) GUI.Label(new Rect(x, y + 42, Width, 40), UiTheme.Warn(blocker), UiTheme.Center);
            }
            else GUI.Label(new Rect(x, y, Width - 130, 40), UiTheme.Dim("En attente du lancement par l'hôte…"), UiTheme.Center);

            if (GUI.Button(new Rect(x + Width - 120, y, 120, 40), "Quitter")) ConnectionManager.Instance.Leave();

            _contentHeight = y + 90f; // boutons + message de blocage + marge
            if (scroll) GUI.EndScrollView();
        }

        private static string LayoutText(BunkerLayout layout) => layout == BunkerLayout.UnBunkerCommun
            ? "un seul bunker pour tout le monde, avec tous les postes"
            : "deux bunkers scellés, une équipe dans chacun";

        private static void DrawJoinCode(string code)
        {
            GUILayout.Label(UiTheme.Dim("CODE À DONNER À TES AMIS"));
            GUILayout.BeginHorizontal();
            GUILayout.Label(UiTheme.Warn($"<size=26>{code}</size>"), GUILayout.Width(200f), GUILayout.Height(36f));
            if (GUILayout.Button("Copier le code", GUILayout.Width(180f), GUILayout.Height(32f))) GUIUtility.systemCopyBuffer = code;
            GUILayout.EndHorizontal();
        }

        private void DrawHostAddresses()
        {
            _ips ??= LocalIpUtility.GetLocalIPv4Addresses();
            ushort port = ConnectionManager.Instance.Config.network.defaultPort;
            var transport = NetworkManager.Singleton.GetComponent<Unity.Netcode.Transports.UTP.UnityTransport>();
            if (transport != null) port = transport.ConnectionData.Port;

            GUILayout.Label(UiTheme.Dim($"À DONNER À TES AMIS (port UDP {port})"));
            GUILayout.Label(UiTheme.Warn(string.Join("    ", _ips)));
        }

        private static void DrawTeam(Rect r, TeamId team, List<LobbyPlayer> players, ulong localId, MatchSession session, PanelScroll scroll)
        {
            var net = ConnectionManager.Instance.Config.network;
            var inner = UiTheme.Panel(r, $"ÉQUIPE {team.ToString().ToUpperInvariant()}   {TeamRules.Count(players, team)}/{TeamRules.MaxPerTeam(net)}");

            // Bouton fixe en bas du panneau : toujours visible, même si la liste défile.
            bool localInTeam = players.Exists(p => p.ClientId == localId && p.Team == team);
            if (net.playersCanChooseTeam && !localInTeam && TeamRules.HasRoom(players, team, net))
            {
                if (GUI.Button(new Rect(inner.x, inner.yMax - 32f, inner.width, 32f), $"Rejoindre {team}")) session.RequestTeamRpc(team);
                inner.height -= 36f;
            }

            scroll.Begin(inner);
            GUILayout.Label(team == TeamId.Radar ? "Surveille le ciel, identifie les contacts." : "Abat les ennemis, tient les clés de lancement.", UiTheme.Small);
            foreach (var p in players)
            {
                if (p.Team != team) continue;
                bool me = p.ClientId == localId;
                string look = UiTheme.Dim(CharacterLobbyPanel.LabelFor(p.Character));
                GUILayout.Label($"{(me ? UiTheme.Ok($"■ {p.Name}  (toi)") : $"■ {p.Name}")}  {look}");
            }
            scroll.End();
        }
    }
}
