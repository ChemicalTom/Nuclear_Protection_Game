using System.Collections.Generic;
using NuclearProtection.Config;
using NuclearProtection.Core;
using NuclearProtection.Network;
using NuclearProtection.Rooms;
using NuclearProtection.Rooms.Visuals;
using UnityEngine;

namespace NuclearProtection.Player
{
    /// <summary>
    /// Personnage visible (modèle Soldier, sans collision) qui remplace la capsule.
    /// Uniforme aux couleurs de l'équipe, bras et jambes qui se balancent selon la vitesse.
    /// Pour soi-même : seulement l'ombre (vue à la première personne).
    /// </summary>
    public class PlayerAvatar : MonoBehaviour
    {
        private AvatarSettings _s;
        private ulong _ownerId;
        private bool _isOwner, _teamApplied;
        private Material _uniform, _trousers, _patch;
        private readonly List<Material> _owned = new();
        private Transform _leftArm, _rightArm, _leftLeg, _rightLeg;
        private TextMesh _nameTag;
        private Vector3 _lastPos;
        private float _phase, _swing;

        /// <summary>Construit le personnage sous le joueur et cache la capsule.</summary>
        public static void Attach(GameObject player, Renderer capsule, ulong ownerId, bool isOwner, AvatarSettings s)
        {
            MaterialKit.Init(ConnectionManager.Instance.Config);
            var avatar = player.AddComponent<PlayerAvatar>();
            avatar._s = s;
            avatar._ownerId = ownerId;
            avatar._isOwner = isOwner;
            avatar.Build();
            capsule.enabled = false;
        }

        private void Build()
        {
            var root = new GameObject("Personnage").transform;
            root.SetParent(transform, false);

            // Le modèle regarde vers -Z (comme les postes) : demi-tour pour regarder devant le joueur.
            var model = ModelKit.Spawn("Soldier", root, Vector3.zero, 180f);
            _uniform = Own(model, Mat.Uniform, _s.unknownUniform);
            _trousers = Own(model, Mat.Trousers, _s.unknownUniform * _s.trousersDarkening);
            _patch = Own(model, Mat.Patch, _s.unknownUniform);
            Own(model, Mat.Skin, _s.skin);
            Own(model, Mat.Helmet, _s.helmet);
            Own(model, Mat.Boots, _s.boots);
            Own(model, Mat.Belt, _s.belt);

            // Membres articulés à l'épaule et à la hanche.
            _leftArm = ModelKit.Part(model, "LeftArm");
            _rightArm = ModelKit.Part(model, "RightArm");
            _leftLeg = ModelKit.Part(model, "LeftLeg");
            _rightLeg = ModelKit.Part(model, "RightLeg");

            // Soi-même : on ne voit que son ombre.
            if (_isOwner)
                foreach (var r in root.GetComponentsInChildren<Renderer>())
                    r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.ShadowsOnly;

            if (_s.showNameTag && !_isOwner)
            {
                _nameTag = TextLabel.Create(root, "Nom", "", _s.nameTagSize);
                _nameTag.color = _s.nameTagColor;
                _nameTag.transform.localPosition = new Vector3(0, 2.05f, 0);
                _nameTag.gameObject.AddComponent<LabelBillboard>();
            }
            _lastPos = transform.position;
        }

        // Donne à ce personnage sa propre copie d'une matière, partagée par toutes ses pièces.
        private Material Own(Transform model, Mat kind, Color color)
        {
            Material own = null;
            foreach (var r in model.GetComponentsInChildren<Renderer>())
            {
                var mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++)
                {
                    if (MaterialKit.Parse(mats[i].name) != kind) continue;
                    if (own == null) _owned.Add(own = new Material(mats[i]));
                    mats[i] = own;
                }
                r.sharedMaterials = mats;
            }
            SetColor(own, color);
            return own;
        }

        private static void SetColor(Material m, Color c)
        {
            if (m == null) return;
            c.a = 1f;
            m.color = c;
        }

        private void OnDestroy()
        {
            foreach (var m in _owned) Destroy(m);
        }

        private void Update()
        {
            if (!_teamApplied) TryApplyTeam();
            Animate();
        }

        // L'équipe arrive par le réseau (liste des joueurs) : on colore l'uniforme dès qu'elle est connue.
        private void TryApplyTeam()
        {
            var session = MatchSession.Instance;
            if (session == null) return;
            foreach (var p in session.Players)
            {
                if (p.ClientId != _ownerId) continue;
                bool radar = p.Team == TeamId.Radar;
                var uniform = radar ? _s.radarUniform : _s.tirUniform;
                SetColor(_uniform, uniform);
                SetColor(_trousers, uniform * _s.trousersDarkening);
                SetColor(_patch, radar ? _s.radarPatch : _s.tirPatch);
                if (_nameTag != null) _nameTag.text = p.Name.ToString();
                _teamApplied = true;
                return;
            }
        }

        // Balancement d'après le déplacement réel (marche aussi pour les joueurs distants).
        private void Animate()
        {
            Vector3 delta = transform.position - _lastPos;
            _lastPos = transform.position;
            delta.y = 0f;
            float dt = Mathf.Max(Time.deltaTime, 0.0001f);
            float speed = delta.magnitude / dt;

            _phase += delta.magnitude * _s.stepsPerMeter * Mathf.PI;
            float target = Mathf.Clamp01(speed / _s.fullSwingSpeed);
            _swing = Mathf.MoveTowards(_swing, target, dt * 4f); // retour en douceur à l'arrêt
            float a = Mathf.Sin(_phase) * _s.swingAngle * _swing;

            if (_leftLeg == null || _rightLeg == null || _leftArm == null || _rightArm == null) return;
            _leftLeg.localRotation = Quaternion.Euler(a, 0, 0);
            _rightLeg.localRotation = Quaternion.Euler(-a, 0, 0);
            _leftArm.localRotation = Quaternion.Euler(-a * 0.8f, 0, 0);
            _rightArm.localRotation = Quaternion.Euler(a * 0.8f, 0, 0);
        }
    }
}
