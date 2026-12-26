using NuclearProtection.Config;
using NuclearProtection.Core;
using NuclearProtection.Fuse;
using NuclearProtection.Network;
using NuclearProtection.Outcome;
using NuclearProtection.Phone;
using NuclearProtection.Rooms;
using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;

namespace NuclearProtection.Music
{
    /// <summary>
    /// Musique (locale, sur chaque machine) : menu et lobby, fond calme + couche de tension en partie, victoire ou défaite.
    /// La tension ne suit que ce que le joueur perçoit déjà (panne de son bunker, frappe, fin de l'horloge) :
    /// elle ne doit jamais trahir les compteurs cachés ni la panne de l'autre bunker.
    /// Se crée toute seule au lancement et survit aux changements de scène.
    /// </summary>
    public class MusicPlayer : MonoBehaviour
    {
        private const string VolumeKey = "music.volume", MutedKey = "music.muted";

        private static float? _volume;
        private static bool? _muted;

        private AudioSource _menu, _calm, _tension, _end;
        private AudioListener _listener;
        private InputAction _toggle;
        private float _tenseUntil, _duck = 1f;
        private bool _endPlayed;

        private static MusicSettings S => ConnectionManager.Instance.Config.music;

        /// <summary>Volume choisi par le joueur (0 à 1), gardé d'une partie à l'autre.</summary>
        public static float Volume
        {
            get => _volume ??= PlayerPrefs.GetFloat(VolumeKey, S.defaultVolume);
            set
            {
                value = Mathf.Clamp01(value);
                if (Mathf.Approximately(value, Volume)) return;
                PlayerPrefs.SetFloat(VolumeKey, value);
                _volume = value;
            }
        }

        public static bool Muted
        {
            get => _muted ??= PlayerPrefs.GetInt(MutedKey, 0) == 1;
            set { _muted = value; PlayerPrefs.SetInt(MutedKey, value ? 1 : 0); }
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Create()
        {
            _volume = null; // relus à chaque lancement, même si l'éditeur garde les variables statiques
            _muted = null;
            DontDestroyOnLoad(new GameObject("Musique", typeof(MusicPlayer)));
        }

        private void Awake()
        {
            _menu = CreateSource(true);
            _calm = CreateSource(true);
            _tension = CreateSource(true);
            _end = CreateSource(false);
            _listener = gameObject.AddComponent<AudioListener>();
            SceneManager.sceneLoaded += OnSceneLoaded;
        }

        // Les scènes Boot et Menu n'ont pas d'oreille : on prête la nôtre, et on la retire dès qu'une caméra a la sienne.
        private void OnSceneLoaded(Scene scene, LoadSceneMode mode)
        {
            bool other = false;
            foreach (var l in FindObjectsByType<AudioListener>(FindObjectsSortMode.None)) other |= l != _listener && l.enabled;
            _listener.enabled = !other;
        }

        private AudioSource CreateSource(bool loop)
        {
            var src = gameObject.AddComponent<AudioSource>();
            src.playOnAwake = false;
            src.loop = loop;
            src.spatialBlend = 0f;
            src.volume = 0f;
            src.priority = 0; // jamais coupée au profit d'un autre son
            return src;
        }

        private void OnEnable() => MatchOutcome.LocalEnemyImpact += OnImpact;
        private void OnDisable() => MatchOutcome.LocalEnemyImpact -= OnImpact;

        private void OnDestroy()
        {
            SceneManager.sceneLoaded -= OnSceneLoaded;
            _toggle?.Dispose();
        }

        private void OnImpact(int impact) => _tenseUntil = Time.unscaledTime + S.tensionAfterImpact;

        private void Update()
        {
            if (ConnectionManager.Instance == null || ConnectionManager.Instance.Config == null) return; // scène de test sans réseau

            if (_toggle == null)
            {
                _toggle = new InputAction("ToggleMusic", binding: S.toggleMusic);
                _toggle.Enable();
            }
            if (_toggle.WasPressedThisFrame()) Muted = !Muted;

            bool over = MatchOutcome.IsOver;
            bool playing = !over && GameClock.Instance != null && GameClock.Instance.IsActive;
            bool menu = !over && !playing && !MatchStarted;
            if (menu) _tenseUntil = 0f;

            if (menu) StartLoop(_menu, S.menu);
            if (playing) StartMatchLoops();
            if (over && !_endPlayed) StartEnd();
            if (!over) _endPlayed = false;

            _duck = Mathf.MoveTowards(_duck, LocalIsOnPhone() ? S.phoneDucking : 1f, Time.unscaledDeltaTime / S.duckTime);
            Fade(_menu, menu ? S.menuLevel : 0f);
            Fade(_calm, playing ? S.calmLevel : 0f, keepRunning: playing);
            Fade(_tension, playing && IsTense() ? S.tensionLevel : 0f, keepRunning: playing); // tourne en silence pour rester calée sur le fond
            Fade(_end, over ? S.endLevel : 0f, instantIn: true);
        }

        private static bool MatchStarted => MatchSession.Instance != null && MatchSession.Instance.HasStarted.Value;

        // ---------- Départs ----------

        private static void StartLoop(AudioSource src, AudioClip clip)
        {
            if (src.isPlaying || clip == null) return;
            src.clip = clip;
            src.Play();
        }

        // Les deux couches partent au même échantillon, sinon l'ostinato se décale du fond.
        private void StartMatchLoops()
        {
            if (_calm.clip != null && _calm.isPlaying) return;
            if (!Ready(S.calm) | !Ready(S.tension)) return; // « | » : lance le chargement des deux
            double start = AudioSettings.dspTime + 0.2;
            foreach (var (src, clip) in new[] { (_calm, S.calm), (_tension, S.tension) })
            {
                src.Stop();
                src.clip = clip;
                if (clip != null) src.PlayScheduled(start);
            }
        }

        private static bool Ready(AudioClip clip)
        {
            if (clip == null || clip.loadState is AudioDataLoadState.Loaded or AudioDataLoadState.Failed) return true;
            clip.LoadAudioData();
            return false;
        }

        private void StartEnd()
        {
            _endPlayed = true;
            _end.clip = MatchOutcome.Instance.Result.Value == MatchResult.Victoire ? S.victory : S.defeat;
            if (_end.clip != null) _end.Play();
        }

        // ---------- Niveaux ----------

        private void Fade(AudioSource src, float level, bool keepRunning = false, bool instantIn = false)
        {
            // Le fondu se fait sur le niveau hors volume du joueur : le curseur du menu agit tout de suite.
            int i = src == _menu ? 0 : src == _calm ? 1 : src == _tension ? 2 : 3;
            _levels[i] = instantIn && level > 0f ? level : Mathf.MoveTowards(_levels[i], level, Time.unscaledDeltaTime / S.fadeTime);
            src.volume = Muted ? 0f : _levels[i] * _duck * Volume * Volume; // carré : le curseur paraît régulier à l'oreille
            if (_levels[i] <= 0f && !keepRunning && src.isPlaying) src.Stop();
        }

        private readonly float[] _levels = new float[4];

        // ---------- Ce que le joueur perçoit ----------

        private bool IsTense() =>
            Time.unscaledTime < _tenseUntil
            || GameClock.Instance.Remaining <= S.tensionLastSeconds
            || LocalBunkerIsDark();

        private static bool LocalBunkerIsDark()
        {
            var fuses = FuseSystem.Instance;
            var plan = BunkerBuilder.CurrentPlan;
            if (fuses == null || plan == null || !TryGetLocalTeam(out var mine)) return false;
            foreach (var team in new[] { TeamId.Radar, TeamId.Tir })
                if (plan.BunkerOf(team) == plan.BunkerOf(mine) && fuses.IsBlackedOut(team)) return true;
            return false;
        }

        private static bool TryGetLocalTeam(out TeamId team)
        {
            team = default;
            if (MatchSession.Instance == null || NetworkManager.Singleton == null) return false;
            foreach (var p in MatchSession.Instance.Players)
                if (p.ClientId == NetworkManager.Singleton.LocalClientId) { team = p.Team; return true; }
            return false;
        }

        private static bool LocalIsOnPhone() =>
            PhoneSystem.Instance != null && PhoneSystem.Instance.IsSpawned && NetworkManager.Singleton != null
            && PhoneSystem.Instance.TryGetHeldLine(NetworkManager.Singleton.LocalClientId, out _);
    }
}
