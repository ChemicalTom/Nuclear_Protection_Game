using System;
using System.Threading.Tasks;
using NuclearProtection.Config;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace NuclearProtection.Network
{
    /// <summary>
    /// Point d'entrée réseau : Héberger / Rejoindre (code en ligne ou IP) / Quitter.
    /// Posé sur le même objet que le NetworkManager (persistant entre les scènes).
    /// </summary>
    [RequireComponent(typeof(NetworkManager), typeof(UnityTransport))]
    public class ConnectionManager : MonoBehaviour
    {
        public static ConnectionManager Instance { get; private set; }

        [SerializeField] private GameConfig config;
        [Tooltip("Prefab réseau de la session (lobby, durée, seed).")]
        [SerializeField] private MatchSession sessionPrefab;

        public GameConfig Config => config;
        public ConnectionApprovalHandler Approval { get; private set; }

        /// <summary>Dernier message d'erreur à afficher dans le menu.</summary>
        public string LastError { get; private set; }

        /// <summary>Code à donner aux amis (null en réseau local ou côté invité).</summary>
        public string JoinCode { get; private set; }

        /// <summary>Opération en ligne en cours à afficher dans le menu (null = rien).</summary>
        public string Pending { get; private set; }

        private NetworkManager _nm;
        private UnityTransport _transport;

        private void Awake()
        {
            Instance = this;
            if (config == null || sessionPrefab == null)
                Debug.LogError("[Réseau] ConnectionManager : assigne GameConfig et le prefab MatchSession dans l'Inspector.");
            _nm = GetComponent<NetworkManager>();
            _transport = GetComponent<UnityTransport>();
            Approval = new ConnectionApprovalHandler(_nm, config);
            _nm.NetworkConfig.ConnectionApproval = true;
            _nm.ConnectionApprovalCallback = Approval.Approve;
            _nm.OnClientStopped += OnLocalStopped;
            _nm.OnTransportFailure += OnTransportFailure;
        }

        private void OnDestroy()
        {
            if (_nm == null) return;
            _nm.OnClientStopped -= OnLocalStopped;
            _nm.OnTransportFailure -= OnTransportFailure;
        }

        /// <summary>Héberge en ligne : passe par un relais et obtient un code à donner aux amis.</summary>
        public async void HostOnline(string playerName, int durationMinutes, int? fixedSeed)
        {
            await RunOnline("Création de la partie en ligne…", async () =>
            {
                var (data, code) = await RelayConnector.Create(config.network.maxPlayers - 1);
                if (!CanStart()) return;
                _transport.SetRelayServerData(data);
                JoinCode = code;
                if (!StartHost(playerName, durationMinutes, fixedSeed)) { JoinCode = null; Fail("Impossible d'héberger en ligne."); }
                else Debug.Log($"[Réseau] Partie en ligne, code {code}");
            });
        }

        /// <summary>Rejoint avec ce que l'hôte a donné : un code en ligne, ou une adresse IP.</summary>
        public void Join(string playerName, string codeOrIp, ushort port)
        {
            if (string.IsNullOrWhiteSpace(codeOrIp)) { Fail("Entre le code (ou l'adresse IP) donné par l'hôte."); return; }
            if (codeOrIp.Contains('.')) { JoinIp(playerName, codeOrIp, port); return; }

            string code = RelayConnector.NormalizeCode(codeOrIp);
            if (!RelayConnector.IsValidCode(code)) { Fail("Code invalide : il fait 6 lettres ou chiffres."); return; }
            JoinOnline(playerName, code);
        }

        private async void JoinOnline(string playerName, string code)
        {
            await RunOnline("Recherche de la partie…", async () =>
            {
                var data = await RelayConnector.Join(code);
                if (!CanStart()) return;
                _transport.SetRelayServerData(data);
                _nm.NetworkConfig.ConnectionData = ConnectionApprovalHandler.EncodePayload(playerName);
                if (!_nm.StartClient()) Fail("Impossible de démarrer le client.");
            });
        }

        // Une seule opération en ligne à la fois ; toute erreur devient un message dans le menu.
        private async Task RunOnline(string label, Func<Task> action)
        {
            if (Pending != null) return;
            LastError = null;
            Pending = label;
            try { await action(); }
            catch (Exception e)
            {
                Debug.LogWarning($"[Réseau] Service en ligne : {e.GetType().Name} {e.Message}");
                Fail(RelayConnector.Explain(e));
            }
            finally { Pending = null; }
        }

        // Après l'attente : le jeu a pu être fermé ou une autre session lancée.
        private bool CanStart() => this != null && !_nm.IsListening && !_nm.ShutdownInProgress;

        /// <summary>Héberge en réseau local : les amis se connectent à l'adresse IP et au port.</summary>
        public bool Host(string playerName, ushort port, int durationMinutes, int? fixedSeed)
        {
            LastError = null;
            JoinCode = null;
            _transport.SetConnectionData("0.0.0.0", port, "0.0.0.0"); // Écoute sur toutes les interfaces.
            return StartHost(playerName, durationMinutes, fixedSeed) || Fail("Impossible d'héberger (port déjà utilisé ?).");
        }

        // Démarre l'hôte (serveur + joueur) sur le transport déjà réglé, puis crée la session.
        private bool StartHost(string playerName, int durationMinutes, int? fixedSeed)
        {
            _nm.NetworkConfig.ConnectionData = ConnectionApprovalHandler.EncodePayload(playerName);
            if (!_nm.StartHost()) return false;

            // Seed générée à la création de la partie, sauf si l'hôte en impose une pour rejouer.
            int seed = fixedSeed ?? Environment.TickCount ^ Guid.NewGuid().GetHashCode();
            var session = Instantiate(sessionPrefab);
            session.ServerInit(durationMinutes, seed);
            session.NetworkObject.Spawn(destroyWithScene: false); // Survit au changement de scène.
            return true;
        }

        private bool JoinIp(string playerName, string ip, ushort port)
        {
            LastError = null;
            if (!LocalIpUtility.IsValidIPv4(ip)) return Fail("Adresse IP invalide (ex. 192.168.1.20).");

            _transport.SetConnectionData(ip.Trim(), port);
            _nm.NetworkConfig.ConnectionData = ConnectionApprovalHandler.EncodePayload(playerName);
            return _nm.StartClient() || Fail("Impossible de démarrer le client.");
        }

        /// <summary>Quitte la partie et revient au menu.</summary>
        public void Leave()
        {
            _leavingVoluntarily = true;
            _nm.Shutdown();
        }

        private bool _leavingVoluntarily;

        private void OnTransportFailure() => LastError = "Connexion réseau perdue.";

        // Appelé quand notre client/hôte s'arrête (départ volontaire, hôte parti, refus…).
        private void OnLocalStopped(bool wasHost)
        {
            if (!wasHost && !_leavingVoluntarily)
            {
                // Les raisons techniques de NGO commencent par « [Disconnect Event] » : on les remplace.
                string reason = _nm.DisconnectReason;
                LastError = string.IsNullOrEmpty(reason) || reason.StartsWith("[Disconnect Event]")
                    ? "Déconnecté : l'hôte a fermé la partie ou est introuvable."
                    : reason;
            }
            _leavingVoluntarily = false;
            JoinCode = null;
            Debug.Log($"[Réseau] Session arrêtée (hôte={wasHost}). {LastError}");

            if (SceneManager.GetActiveScene().name != config.network.menuSceneName)
                SceneManager.LoadScene(config.network.menuSceneName);
        }

        private bool Fail(string message)
        {
            LastError = message;
            Debug.LogWarning($"[Réseau] {message}");
            return false;
        }
    }
}
