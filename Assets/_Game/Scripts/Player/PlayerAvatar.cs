using NuclearProtection.Config;
using NuclearProtection.Core;
using NuclearProtection.Network;
using NuclearProtection.Rooms;
using NuclearProtection.Rooms.Visuals;
using UnityEngine;
using UnityEngine.Rendering;

namespace NuclearProtection.Player
{
    /// <summary>
    /// Personnage visible qui remplace la capsule : modèle choisi dans le lobby, couleurs de l'équipe, nom.
    /// Les mouvements sont calculés par CharacterRig. Pour soi-même : seulement l'ombre (vue à la première personne).
    /// </summary>
    public class PlayerAvatar : MonoBehaviour
    {
        private static readonly int UniformColor = Shader.PropertyToID("_BaseColor"), PatchColor = Shader.PropertyToID("_PatchColor");

        private AvatarSettings _s;
        private PlayerMotor _motor;
        private Material _material;
        private CharacterRig _rig;
        private TextMesh _nameTag;
        private int _character = -1;
        private TeamId _team;

        /// <summary>Ajoute le personnage au joueur et cache la capsule.</summary>
        public static void Attach(PlayerMotor motor, Renderer capsule, AvatarSettings s)
        {
            MaterialKit.Init(ConnectionManager.Instance.Config);
            var avatar = motor.gameObject.AddComponent<PlayerAvatar>();
            avatar._s = s;
            avatar._motor = motor;
            capsule.enabled = false;
            avatar.Refresh();
        }

        private void OnDestroy()
        {
            if (_material != null) Destroy(_material);
        }

        // Après les déplacements et l'interpolation réseau de cette image.
        private void LateUpdate()
        {
            Refresh();
            _rig?.Animate(_motor.LookPitch, _motor.IsBusy, Time.deltaTime);
        }

        // Personnage et équipe arrivent par le réseau (liste des joueurs).
        private void Refresh()
        {
            var session = MatchSession.Instance;
            if (session == null || !session.TryGetPlayer(_motor.OwnerClientId, out var p)) return;
            if (p.Character == _character && p.Team == _team) return;
            if (p.Character != _character) Build(p);
            _team = p.Team;
            if (_material == null) return;
            bool radar = p.Team == TeamId.Radar;
            _material.SetColor(UniformColor, radar ? _s.radarUniform : _s.tirUniform);
            _material.SetColor(PatchColor, radar ? _s.radarPatch : _s.tirPatch);
        }

        private void Build(LobbyPlayer p)
        {
            _character = p.Character;
            _rig?.Destroy();
            _rig = null;

            var choice = _s.characters[Mathf.Min(p.Character, _s.characters.Length - 1)];
            var entry = MaterialKit.Library != null ? MaterialKit.Library.FindModel(choice.model) : null;
            if (entry == null || entry.prefab == null)
            {
                Debug.LogError($"Personnage {choice.model} absent du catalogue Art.");
                return;
            }

            _rig = new CharacterRig(entry.prefab, transform, choice.armSpread, _s.animation);
            if (_material != null) Destroy(_material);
            _material = new Material(_rig.Renderer.sharedMaterial);
            _rig.Renderer.sharedMaterial = _material;
            if (_motor.IsOwner) _rig.Renderer.shadowCastingMode = ShadowCastingMode.ShadowsOnly;
            else if (_s.showNameTag && _nameTag == null) AddNameTag(p.Name.ToString());
        }

        private void AddNameTag(string playerName)
        {
            _nameTag = TextLabel.Create(transform, "Nom", playerName, _s.nameTagSize);
            _nameTag.color = _s.nameTagColor;
            _nameTag.transform.localPosition = new Vector3(0, _s.nameTagHeight, 0);
            _nameTag.gameObject.AddComponent<LabelBillboard>();
        }
    }
}
