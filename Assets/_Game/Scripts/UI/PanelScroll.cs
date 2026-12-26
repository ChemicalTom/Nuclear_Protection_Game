using UnityEngine;

namespace NuclearProtection.UI
{
    /// <summary>
    /// Zone GUILayout défilante pour un petit panneau : la barre n'apparaît que si le contenu dépasse.
    /// Sans dépassement, aucune vue défilante n'est créée, pour laisser la molette à la page derrière.
    /// Ne pas mettre de FlexibleSpace à l'intérieur (la hauteur mesurée ne redescendrait plus).
    /// </summary>
    public sealed class PanelScroll
    {
        private const float BarWidth = 20f, Tolerance = 2f;

        private Vector2 _position;
        private float _contentHeight; // mesurée au dernier affichage
        private bool _overflows;

        /// <summary>Largeur utile du contenu (barre de défilement déduite).</summary>
        public float Width { get; private set; }

        public void Begin(Rect area)
        {
            _overflows = _contentHeight > area.height + Tolerance;
            Width = _overflows ? area.width - BarWidth : area.width;
            var content = new Rect(area.x, area.y, Width, area.height);
            if (_overflows)
            {
                content = new Rect(0, 0, Width, _contentHeight);
                _position = GUI.BeginScrollView(area, _position, content);
            }
            else _position = Vector2.zero;

            GUILayout.BeginArea(content);
            GUILayout.BeginVertical(GUILayout.ExpandHeight(false));
        }

        public void End()
        {
            GUILayout.EndVertical();
            if (Event.current.type == EventType.Repaint) _contentHeight = GUILayoutUtility.GetLastRect().yMax;
            GUILayout.EndArea();
            if (_overflows) GUI.EndScrollView();
        }
    }
}
