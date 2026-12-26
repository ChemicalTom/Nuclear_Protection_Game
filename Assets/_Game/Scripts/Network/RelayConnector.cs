using System;
using System.Threading.Tasks;
using Unity.Networking.Transport.Relay;
using Unity.Services.Core;
using Unity.Services.Relay;
using Unity.Services.Relay.Models;

namespace NuclearProtection.Network
{
    /// <summary>
    /// Parties en ligne par code (Unity Relay) : les joueurs passent par un serveur relais,
    /// donc ni VPN, ni port à ouvrir, ni adresse IP à donner.
    /// </summary>
    public static class RelayConnector
    {
        private const string Protocol = "dtls"; // UDP chiffré

        /// <summary>Réserve une place sur un relais proche et renvoie le code à donner aux amis.</summary>
        public static async Task<(RelayServerData data, string code)> Create(int maxGuests)
        {
            await OnlineServices.EnsureSignedIn();
            Allocation allocation = await RelayService.Instance.CreateAllocationAsync(maxGuests);
            string code = await RelayService.Instance.GetJoinCodeAsync(allocation.AllocationId);
            return (allocation.ToRelayServerData(Protocol), code);
        }

        public static async Task<RelayServerData> Join(string code)
        {
            await OnlineServices.EnsureSignedIn();
            JoinAllocation allocation = await RelayService.Instance.JoinAllocationAsync(code);
            return allocation.ToRelayServerData(Protocol);
        }

        /// <summary>Nettoie une saisie : « abc-123 » devient « ABC123 ».</summary>
        public static string NormalizeCode(string text) =>
            (text ?? "").Replace(" ", "").Replace("-", "").Trim().ToUpperInvariant();

        public static bool IsValidCode(string code)
        {
            if (code.Length < 6 || code.Length > 12) return false;
            foreach (char c in code)
                if (!(c >= 'A' && c <= 'Z') && !(c >= '0' && c <= '9')) return false;
            return true;
        }

        /// <summary>Message clair pour le joueur à partir d'une erreur des services.</summary>
        public static string Explain(Exception e) => e switch
        {
            RelayServiceException { Reason: RelayExceptionReason.JoinCodeNotFound or RelayExceptionReason.EntityNotFound
                or RelayExceptionReason.InvalidRequest or RelayExceptionReason.InvalidArgument }
                => "Code inconnu ou expiré : vérifie-le avec l'hôte.",
            RelayServiceException { Reason: RelayExceptionReason.RateLimited } => "Trop d'essais : attends quelques secondes.",
            RelayServiceException or RequestFailedException
                => "Service en ligne indisponible : vérifie Internet, ou joue en réseau local (IP).",
            _ => "Connexion en ligne impossible : vérifie Internet, ou joue en réseau local (IP)."
        };
    }
}
