using System.Collections.Generic;
using NuclearProtection.Config;
using UnityEngine;

namespace NuclearProtection.Player
{
    /// <summary>
    /// Squelette d'un personnage et son animation, entièrement calculée : la foulée avance avec la distance
    /// réellement parcourue, donc les pieds posés ne glissent pas, y compris pour les joueurs distants.
    /// Les os portent les noms fixés dans art-source/scripts/np_rig.py ; leur orientation propre n'a pas d'importance,
    /// tout est exprimé en écart à la pose de repos, dans le repère du personnage (Z devant, X à droite).
    /// </summary>
    public class CharacterRig
    {
        private const int Hips = 0, Spine = 1, Chest = 2, Head = 3, Arm = 4, Leg = 7, SideBones = 7; // droite = gauche + SideBones
        private static readonly string[] Side = { "UpperArm", "Forearm", "Hand", "Thigh", "Shin", "Foot", "Toes" };
        private static readonly string[] Names = BuildNames();
        private static readonly int[] Parents = { -1, Hips, Spine, Chest, Chest, 4, 5, Hips, 7, 8, 9, Chest, 11, 12, Hips, 14, 15, 16 };

        private const float Tau = Mathf.PI * 2f;

        public SkinnedMeshRenderer Renderer { get; }

        private readonly CharacterAnimationSettings _s;
        private readonly Transform _player, _root;
        private readonly Transform[] _bones = new Transform[Names.Length];
        private readonly Vector3[] _bindPos = new Vector3[Names.Length];
        private readonly Quaternion[] _bindRot = new Quaternion[Names.Length], _parentInverse = new Quaternion[Names.Length];
        private readonly Quaternion[] _pose = new Quaternion[Names.Length]; // rotation depuis la pose de repos
        private readonly bool _valid;
        private readonly float _armSpread, _seed;

        private Vector3 _lastPos, _velocity, _acceleration, _direction = Vector3.forward;
        private float _phase, _bodyYaw, _hipYaw, _turn, _pitch, _busy, _exertion, _breath, _time;
        private bool _turning;

        private struct Foot { public Vector3 Ankle; public Quaternion Rotation, Toes; }

        public CharacterRig(GameObject prefab, Transform player, float armSpread, CharacterAnimationSettings s)
        {
            _s = s;
            _player = player;
            _armSpread = armSpread;
            _root = new GameObject("Personnage").transform;
            _root.SetParent(player, false);

            var model = Object.Instantiate(prefab, _root, false).transform;
            Renderer = model.GetComponentInChildren<SkinnedMeshRenderer>();
            var box = Renderer.localBounds;
            box.Expand(box.size.magnitude * 0.4f); // bras tendus et grandes foulées restent dans la boîte de visibilité
            Renderer.localBounds = box;

            var found = new Dictionary<string, Transform>();
            foreach (var t in model.GetComponentsInChildren<Transform>()) found[t.name] = t;
            var toRoot = Quaternion.Inverse(_root.rotation);
            _valid = true;
            for (int i = 0; i < Names.Length; i++)
            {
                if (!found.TryGetValue(Names[i], out var bone))
                {
                    Debug.LogError($"Personnage {prefab.name} : os {Names[i]} absent.");
                    _valid = false;
                    return;
                }
                _bones[i] = bone;
                _bindPos[i] = _root.InverseTransformPoint(bone.position);
                _bindRot[i] = toRoot * bone.rotation;
                _parentInverse[i] = Quaternion.Inverse(toRoot * bone.parent.rotation);
            }

            _lastPos = player.position;
            _bodyYaw = player.eulerAngles.y;
            _seed = Mathf.Repeat(player.GetInstanceID() * 0.618f, 100f); // chacun respire à son rythme
            _breath = _time = _seed;
        }

        public void Destroy() => Object.Destroy(_root.gameObject);

        /// <summary>Calcule la pose de cette image. lookPitch = regard (positif vers le bas) ; busy = occupé à un poste.</summary>
        public void Animate(float lookPitch, bool busy, float dt)
        {
            if (!_valid || dt <= 0f) return;
            _time += dt;
            float distance = Track(dt);
            float speed = _velocity.magnitude;
            float moving = Mathf.Clamp01(speed / 0.7f), run = Mathf.Clamp01(speed / _s.runSpeed);
            float gazeYaw = AlignBody(speed > 0.25f, dt, out float turned);

            _pitch = Mathf.Lerp(_pitch, Mathf.Clamp(lookPitch, -_s.maxHeadPitch, _s.maxHeadPitch), Ease(14f, dt));
            _busy = Mathf.MoveTowards(_busy, busy ? 1f : 0f, dt * 3f);
            _exertion = Mathf.MoveTowards(_exertion, run > 0.8f ? 1f : 0f, dt / Mathf.Max(0.1f, run > 0.8f ? _s.exertionTime.x : _s.exertionTime.y));
            _breath += Mix(_s.breathRate, _exertion) * Tau * dt;

            // Foulée : un tour de _phase = deux pas. Tourner sur place fait aussi piétiner.
            float stride = Mix(_s.strideLength, run);
            _phase = Mathf.Repeat(_phase + distance / stride + turned / 110f * (1f - moving), 1f);

            // Direction du déplacement vue du personnage ; le bassin s'oriente à moitié vers elle (pas de côté).
            Vector3 local = Quaternion.Inverse(_root.rotation) * _velocity;
            if (speed > 0.15f) _direction = Vector3.Slerp(_direction, local / speed, Ease(12f, dt)).normalized;
            float heading = Mathf.Atan2(_direction.x, _direction.z) * Mathf.Rad2Deg;
            if (Mathf.Abs(heading) > 100f) heading -= 180f * Mathf.Sign(heading);
            _hipYaw = Mathf.Lerp(_hipYaw, Mathf.Clamp(heading * 0.55f, -50f, 50f) * moving, Ease(10f, dt));
            float forward = _direction.z;

            // Bassin et buste
            float swing = Mathf.Cos(_phase * Tau) * moving; // +1 : jambe gauche devant
            float twist = Mix(_s.hipTwist, run) * swing * forward;
            float idle = (1f - moving) * _s.idleMotion, slowA = Slow(0.41f), slowB = Slow(0.27f);
            Vector3 push = Vector3.ClampMagnitude(Quaternion.Inverse(_root.rotation) * _acceleration * _s.accelerationLean, 9f);
            float lean = Mix(_s.lean, run) * moving * Mathf.Max(forward, -0.35f) + push.z;
            float breath = Mathf.Sin(_breath) * Mix(_s.breathDepth, _exertion);

            _pose[Hips] = Quaternion.Euler(lean * 0.4f, _hipYaw + twist + slowB * 3f * idle, -push.x * 0.5f + slowA * 1.6f * idle);
            var chest = Quaternion.Euler(lean + _pitch * 0.18f + _busy * 7f - breath, gazeYaw * 0.35f - twist * 0.8f, -push.x - slowA * 1.2f * idle);
            _pose[Chest] = chest;
            _pose[Spine] = Quaternion.Slerp(_pose[Hips], chest, 0.5f);
            _pose[Head] = Quaternion.Euler(_pitch * 0.9f + _busy * 8f + lean * 0.15f, gazeYaw + slowB * 4f * idle, -push.x * 0.3f);

            // Jambes : on place les chevilles, puis le bassin assez bas pour les atteindre.
            var left = Step(0, moving, run, stride, forward);
            var right = Step(1, moving, run, stride, forward);
            Vector3 hips = _bindPos[Hips];
            float stanceMid = Mathf.Cos((_phase * 2f - StanceRatio(run, stride)) * Tau); // +1 : un pied d'appui sous le corps
            hips.y += -Mix(_s.crouch, run) - Mix(_s.bob, run) * moving * run * stanceMid + breath * 0.0012f;
            hips.x += slowA * 0.022f * idle - Mathf.Cos((_phase - StanceRatio(run, stride) * 0.5f) * Tau) * 0.022f * moving * (1f - run);
            hips.y = Mathf.Min(hips.y, Mathf.Min(HighestHips(0, hips, left.Ankle), HighestHips(1, hips, right.Ankle)));
            SolveLeg(0, hips, left);
            SolveLeg(1, hips, right);

            Arms(0, chest, -swing * forward, moving, run, breath);
            Arms(1, chest, swing * forward, moving, run, breath);
            Apply(hips);
        }

        // Vitesse réelle lissée ; renvoie la distance parcourue depuis l'image précédente.
        private float Track(float dt)
        {
            Vector3 delta = _player.position - _lastPos;
            _lastPos = _player.position;
            delta.y = 0f;
            if (delta.sqrMagnitude > 1f) delta = Vector3.zero; // téléportation
            Vector3 before = _velocity;
            _velocity = Vector3.Lerp(_velocity, delta / dt, Ease(13f, dt));
            _acceleration = Vector3.Lerp(_acceleration, (_velocity - before) / dt, Ease(9f, dt));
            return _velocity.magnitude < 0.05f ? 0f : delta.magnitude;
        }

        // À l'arrêt la tête tourne d'abord, les pieds suivent quand l'angle devient trop grand. Renvoie l'écart du regard.
        private float AlignBody(bool moves, float dt, out float turned)
        {
            float target = _player.eulerAngles.y, gap = Mathf.DeltaAngle(_bodyYaw, target);
            if (moves || _busy > 0f || Mathf.Abs(gap) > _s.turnThreshold) _turning = true;
            float before = _bodyYaw;
            if (_turning)
            {
                float rate = _s.turnSpeed * (moves ? 2.5f : Mathf.Clamp(Mathf.Abs(gap) / 25f, 0.25f, 2f));
                _bodyYaw = Mathf.MoveTowardsAngle(_bodyYaw, target, rate * dt);
            }
            gap = Mathf.DeltaAngle(_bodyYaw, target);
            if (Mathf.Abs(gap) > 80f) _bodyYaw = target - 80f * Mathf.Sign(gap); // demi-tour brusque : le cou ne se dévisse pas
            gap = Mathf.DeltaAngle(_bodyYaw, target);
            if (Mathf.Abs(gap) < 1.5f) _turning = false;
            turned = Mathf.Abs(Mathf.DeltaAngle(before, _bodyYaw));
            _turn = Mathf.Lerp(_turn, Mathf.Clamp01(turned / dt / 70f), Ease(10f, dt));
            _root.rotation = Quaternion.Euler(0f, _bodyYaw, 0f);
            return gap;
        }

        private float StanceRatio(float run, float stride) => Mathf.Min(Mix(_s.stanceRatio, run), Mix(_s.maxReach, run) / stride);

        // Position et orientation d'un pied : posé (il recule sous le corps) ou en l'air (il revient devant).
        private Foot Step(int side, float moving, float run, float stride, float forward)
        {
            int foot = Leg + 2 + side * SideBones;
            Vector3 rest = _bindPos[foot], ball = _bindPos[foot + 1];
            float phase = Mathf.Repeat(_phase + side * 0.5f, 1f), stance = StanceRatio(run, stride), reach = stance * stride;
            float strike = Mathf.Lerp(-20f, -6f, run), pushOff = Mathf.Lerp(30f, 48f, run);
            float along, lift = 0f, pitch, toes;
            if (phase < stance)
            {
                float t = phase / stance, rise = Mathf.SmoothStep(0f, 1f, (t - 0.55f) / 0.45f);
                along = Mathf.Lerp(0.5f, -0.5f, t) * reach;
                pitch = Mathf.Lerp(strike, 0f, t / 0.22f) + rise * pushOff;
                toes = Mathf.Min(pitch, 0f); // les orteils restent à plat pendant que le talon se lève
            }
            else
            {
                float u = (phase - stance) / (1f - stance);
                along = Mathf.Lerp(-0.5f, 0.5f, Mathf.SmoothStep(0f, 1f, u)) * reach;
                lift = Mathf.Sin(Mathf.Pow(u, 0.75f) * Mathf.PI) * Mix(_s.footLift, run);
                pitch = Mathf.Lerp(pushOff, strike, Mathf.SmoothStep(0f, 1f, u * 1.1f)) + Mathf.Sin(Mathf.Clamp01(u * 1.6f) * Mathf.PI) * 32f * run;
                toes = Mathf.Lerp(0f, pitch, u * 4f);
            }
            along -= reach * 0.12f * run; // en course le pied se pose presque sous le corps et pousse loin derrière

            float amount = moving * Mathf.Lerp(0.35f, 1f, forward * 0.5f + 0.5f); // à reculons : pied plus plat et moins levé
            pitch *= amount;
            toes *= amount;
            lift = lift * amount + Mathf.Max(0f, Mathf.Sin(phase * Tau)) * 0.07f * _turn * (1f - moving);

            var yaw = Quaternion.Euler(0f, _hipYaw, 0f);
            var tilt = Quaternion.Euler(pitch, 0f, 0f);
            Vector3 pivot = pitch > 0f ? ball : new Vector3(rest.x, 0f, rest.z - 0.05f); // pointe ou talon
            pivot.y = 0f;
            Vector3 ankle = pivot + tilt * (rest - pivot);
            ankle.x -= rest.x * (1f - Mathf.Lerp(1f, Mix(_s.footSpread, run), moving));
            return new Foot
            {
                Ankle = yaw * ankle + _direction * (along * moving) + Vector3.up * lift,
                Rotation = yaw * tilt,
                Toes = yaw * Quaternion.Euler(toes, 0f, 0f)
            };
        }

        private Vector3 HipJoint(int side, Vector3 hips) => hips + _pose[Hips] * (_bindPos[Leg + side * SideBones] - _bindPos[Hips]);

        // Hauteur maximale du bassin pour que la jambe atteigne sa cheville sans s'étirer.
        private float HighestHips(int side, Vector3 hips, Vector3 ankle)
        {
            int thigh = Leg + side * SideBones;
            float length = (Vector3.Distance(_bindPos[thigh], _bindPos[thigh + 1]) + Vector3.Distance(_bindPos[thigh + 1], _bindPos[thigh + 2])) * 0.992f;
            Vector3 joint = HipJoint(side, hips), flat = joint - ankle;
            flat.y = 0f;
            float up = Mathf.Sqrt(Mathf.Max(0.05f, length * length - flat.sqrMagnitude));
            return Mathf.Max(ankle.y + up - (joint.y - hips.y), _bindPos[Hips].y - 0.25f);
        }

        // Jambe à deux segments : le genou plie vers l'avant du bassin.
        private void SolveLeg(int side, Vector3 hips, Foot foot)
        {
            int thigh = Leg + side * SideBones;
            Vector3 joint = HipJoint(side, hips), b0 = _bindPos[thigh], b1 = _bindPos[thigh + 1], b2 = _bindPos[thigh + 2];
            float l1 = Vector3.Distance(b0, b1), l2 = Vector3.Distance(b1, b2);
            Vector3 toAnkle = foot.Ankle - joint;
            float d = Mathf.Clamp(toAnkle.magnitude, Mathf.Abs(l1 - l2) + 0.05f, (l1 + l2) * 0.999f);
            Vector3 axis = toAnkle.normalized, bend = Quaternion.Euler(0f, _hipYaw, 0f) * new Vector3(0f, 0.2f, 1f);
            bend = Vector3.ProjectOnPlane(bend, axis).normalized;
            float cos = Mathf.Clamp((l1 * l1 + d * d - l2 * l2) / (2f * l1 * d), -1f, 1f), sin = Mathf.Sqrt(1f - cos * cos);
            Vector3 knee = joint + (axis * cos + bend * sin) * l1, ankle = joint + axis * d;

            Vector3 hinge = Vector3.Cross(axis, bend), bindHinge = Vector3.Cross((b2 - b0).normalized, Vector3.forward);
            _pose[thigh] = Aim(b1 - b0, bindHinge, knee - joint, hinge);
            _pose[thigh + 1] = Aim(b2 - b1, bindHinge, ankle - knee, hinge);
            _pose[thigh + 2] = foot.Rotation;
            _pose[thigh + 3] = foot.Toes;
        }

        // Rotation qui amène un segment (et l'axe de son articulation) de la pose de repos à la nouvelle.
        private static Quaternion Aim(Vector3 from, Vector3 fromHinge, Vector3 to, Vector3 toHinge) =>
            Quaternion.LookRotation(to, Vector3.Cross(toHinge, to)) * Quaternion.Inverse(Quaternion.LookRotation(from, Vector3.Cross(fromHinge, from)));

        // forwardSwing : +1 = bras devant (à l'opposé de la jambe du même côté).
        private void Arms(int side, Quaternion chest, float forwardSwing, float moving, float run, float breath)
        {
            int arm = Arm + side * SideBones;
            float sign = side == 0 ? -1f : 1f;
            Vector3 bind = _bindPos[arm + 1] - _bindPos[arm];
            float spread = Mathf.Atan2(Mathf.Abs(bind.x), -bind.y) * Mathf.Rad2Deg - _armSpread - run * 3f;

            float typing = (Mathf.PerlinNoise(_time * 2.6f, _seed + side * 9f) - 0.5f) * _busy;
            float raise = -forwardSwing * Mix(_s.armSwing, run) + run * 10f * moving;
            float elbow = Mathf.Lerp(_s.elbowBend.x, Mix(_s.elbowBend, run * run), moving) + Mathf.Max(0f, forwardSwing) * Mathf.Lerp(6f, 22f, run);
            raise = Mathf.Lerp(raise, -34f + typing * 14f, _busy);
            elbow = Mathf.Lerp(elbow, 58f + typing * 26f, _busy);
            float inward = Mathf.Lerp(run * 20f * moving, 16f, _busy);

            _pose[arm] = chest * Quaternion.Euler(raise + breath * 0.5f, 0f, 0f) * Quaternion.Euler(0f, 0f, -sign * (spread - breath * 0.25f));
            _pose[arm + 1] = _pose[arm] * Quaternion.Euler(0f, -sign * inward, 0f) * Quaternion.Euler(-elbow, 0f, 0f);
            _pose[arm + 2] = _pose[arm + 1] * Quaternion.Euler(-forwardSwing * 6f * moving + typing * 20f + _busy * 14f, 0f, 0f);
        }

        private void Apply(Vector3 hips)
        {
            _bones[Hips].position = _root.TransformPoint(hips);
            for (int i = 0; i < _bones.Length; i++)
            {
                var parent = Parents[i] < 0 ? Quaternion.identity : Quaternion.Inverse(_pose[Parents[i]]);
                _bones[i].localRotation = _parentInverse[i] * parent * _pose[i] * _bindRot[i];
            }
        }

        private float Slow(float frequency) => (Mathf.Sin(_time * frequency * 2f) + 0.6f * Mathf.Sin(_time * frequency * 3.7f + 1.3f)) / 1.6f;
        private static float Mix(Vector2 slowToRun, float t) => Mathf.Lerp(slowToRun.x, slowToRun.y, t);
        private static float Ease(float rate, float dt) => 1f - Mathf.Exp(-rate * dt);

        private static string[] BuildNames()
        {
            var names = new List<string> { "Hips", "Spine", "Chest", "Head" };
            foreach (string side in new[] { "Left", "Right" })
                foreach (string bone in Side) names.Add(side + bone);
            return names.ToArray();
        }
    }
}
