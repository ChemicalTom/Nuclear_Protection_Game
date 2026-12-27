using UnityEngine;

namespace NuclearProtection.Network
{
    /// <summary>Personnage préféré du joueur, retenu d'une partie à l'autre.</summary>
    public static class CharacterPreference
    {
        private const string Key = "np.character";
        private static byte? _current;

        public static byte Current
        {
            get
            {
                int count = ConnectionManager.Instance.Config.avatar.characters.Length;
                return _current ??= (byte)Mathf.Clamp(PlayerPrefs.GetInt(Key, 0), 0, Mathf.Max(0, count - 1));
            }
        }

        /// <summary>Choix du joueur : retenu, et annoncé aux autres.</summary>
        public static void Choose(byte character, MatchSession session)
        {
            _current = character;
            PlayerPrefs.SetInt(Key, character);
            session.RequestCharacterRpc(character);
        }

        /// <summary>Outil de test : impose un personnage sans l'enregistrer.</summary>
        public static void Force(byte character) => _current = character;
    }
}
