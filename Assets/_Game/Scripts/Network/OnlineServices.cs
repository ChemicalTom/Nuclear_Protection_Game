using System;
using System.Threading.Tasks;
using Unity.Services.Authentication;
using Unity.Services.Core;

namespace NuclearProtection.Network
{
    /// <summary>
    /// Connexion anonyme aux services Unity, partagée par la partie en ligne (Relay) et la voix (Vivox).
    /// Les appels simultanés attendent la même tâche ; après un échec, l'appel suivant réessaie.
    /// </summary>
    public static class OnlineServices
    {
        private static Task _signIn;

        public static Task EnsureSignedIn()
        {
            bool running = _signIn != null && !_signIn.IsCompleted;
            if (!running && !IsSignedIn) _signIn = SignIn();
            return _signIn ?? Task.CompletedTask;
        }

        private static bool IsSignedIn =>
            UnityServices.State == ServicesInitializationState.Initialized && AuthenticationService.Instance.IsSignedIn;

        private static async Task SignIn()
        {
            if (UnityServices.State != ServicesInitializationState.Initialized)
            {
                // Profil distinct par instance : plusieurs joueurs sur la même machine (tests) ne se confondent pas.
                var options = new InitializationOptions().SetProfile($"np{Guid.NewGuid():N}".Substring(0, 30));
                await UnityServices.InitializeAsync(options);
            }
            if (!AuthenticationService.Instance.IsSignedIn) await AuthenticationService.Instance.SignInAnonymouslyAsync();
        }
    }
}
