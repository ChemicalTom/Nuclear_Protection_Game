using System;
using System.Collections;
using NuclearProtection.Core;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace NuclearProtection.Network
{
    /// <summary>
    /// Outil de test : démarre automatiquement selon les arguments de lancement.
    ///   -np-join 192.168.1.20   rejoindre cette IP (ou un code en ligne)
    ///   -np-host 7               héberger une partie de 7 minutes
    ///   -np-online 1             avec -np-host : partie en ligne (code écrit dans le log)
    ///   -np-port 7777  -np-name Bob  -np-team Tir
    ///   -np-start 2              avec -np-host : lancer dès que 2 joueurs sont prêts
    ///   -np-character 1         personnage (position dans la liste), sans changer le choix enregistré
    /// Sans argument, ne fait rien (menu normal).
    /// </summary>
    public class CommandLineAutoConnect : MonoBehaviour
    {
        private string _wantedTeam;

        private IEnumerator Start()
        {
            var cm = ConnectionManager.Instance;
            if (cm == null || cm.Config == null) yield break;

            // Attendre le menu : une session créée dans la scène Boot serait détruite au chargement du menu.
            while (SceneManager.GetActiveScene().name != cm.Config.network.menuSceneName) yield return null;

            string name = Arg("-np-name") ?? cm.Config.network.defaultPlayerName;
            ushort port = ushort.TryParse(Arg("-np-port"), out var p) ? p : cm.Config.network.defaultPort;
            _wantedTeam = Arg("-np-team");

            if (byte.TryParse(Arg("-np-character"), out var character)) CharacterPreference.Force(character);

            if (Arg("-np-join") is { } ip) cm.Join(name, ip, port);
            else if (int.TryParse(Arg("-np-host"), out var minutes))
            {
                if (Arg("-np-online") != null) cm.HostOnline(name, minutes, null);
                else cm.Host(name, port, minutes, null);
            }
            else yield break;

            if (Arg("-np-host") == null || !int.TryParse(Arg("-np-start"), out var count)) yield break;
            while (MatchSession.Instance == null || MatchSession.Instance.Players.Count < count
                   || MatchSession.Instance.StartBlocker() != null) yield return new WaitForSeconds(0.5f);
            MatchSession.Instance.ServerStartGame();
        }

        // Demande l'équipe voulue dès que la session est disponible.
        private void Update()
        {
            if (_wantedTeam == null || MatchSession.Instance == null) return;
            if (Enum.TryParse(_wantedTeam, true, out TeamId team)) MatchSession.Instance.RequestTeamRpc(team);
            _wantedTeam = null;
        }

        private static string Arg(string key)
        {
            var args = Environment.GetCommandLineArgs();
            for (int i = 0; i < args.Length - 1; i++)
                if (args[i].Equals(key, StringComparison.OrdinalIgnoreCase)) return args[i + 1];
            return null;
        }
    }
}
