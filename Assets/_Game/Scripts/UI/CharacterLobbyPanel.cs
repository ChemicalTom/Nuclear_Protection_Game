using NuclearProtection.Config;
using NuclearProtection.Core;
using NuclearProtection.Network;
using UnityEngine;

namespace NuclearProtection.UI
{
    /// <summary>Bloc « TON PERSONNAGE » du lobby : une case par personnage, avec son portrait aux couleurs de l'équipe.</summary>
    public static class CharacterLobbyPanel
    {
        private const float PortraitWidth = 96f, PortraitHeight = 108f, Gap = 10f;

        public const float Height = 52f + PortraitHeight + 8f;

        private static AvatarSettings S => ConnectionManager.Instance.Config.avatar;

        public static string LabelFor(byte character) => character < S.characters.Length ? S.characters[character].label : "";

        public static void Draw(Rect r, MatchSession session, LobbyPlayer me)
        {
            var inner = UiTheme.Panel(r, $"TON PERSONNAGE : {LabelFor(me.Character)}");
            var library = ConnectionManager.Instance.Config.visuals.art;
            int count = S.characters.Length;
            float width = (inner.width - Gap * (count - 1)) / count;
            for (int i = 0; i < count; i++)
            {
                var choice = S.characters[i];
                var box = new Rect(inner.x + i * (width + Gap), inner.y, width, PortraitHeight + 8f);
                bool chosen = me.Character == i;
                if (GUI.Toggle(box, chosen, GUIContent.none, GUI.skin.button) && !chosen) CharacterPreference.Choose((byte)i, session);

                var model = library != null ? library.FindModel(choice.model) : null;
                var portrait = model == null ? null : me.Team == TeamId.Radar ? model.portraitRadar : model.portraitTir;
                if (portrait != null) GUI.DrawTexture(new Rect(box.x + 2f, box.y + 4f, PortraitWidth, PortraitHeight), portrait, ScaleMode.ScaleToFit);
                var text = new Rect(box.x + PortraitWidth + 4f, box.y + 8f, box.width - PortraitWidth - 10f, box.height - 16f);
                // Case choisie : fond clair, donc texte blanc.
                GUI.Label(text, chosen ? UiTheme.Paint($"{choice.label}\n{choice.description}", Color.white)
                                       : $"{UiTheme.Ok(choice.label)}\n{UiTheme.Dim(choice.description)}", UiTheme.Small);
            }
        }
    }
}
