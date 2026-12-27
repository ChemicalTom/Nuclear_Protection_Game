# Illustration Steam : deux soldats, porte blindée, consoles et bouton rouge. Modes : cover, hero, header.
import sys, os, math
A = sys.argv[sys.argv.index('--') + 1:]; REPO, HERE, out, mode, W, H, spp = A[0], A[1], A[2], A[3], int(A[4]), int(A[5]), int(A[6])
sys.path.insert(0, REPO + '/art-source/scripts'); import np_lib            # limite la charge du PC
import bpy, bmesh, np_rig
from mathutils import Vector, Matrix, Euler
bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; TEX = REPO + '/Assets/_Game/Art/Textures/'
# --- Bouton : même code que l'icône ---
src = open(HERE + '/bouton.py', encoding='utf8').read(); tex = TEX
exec(('import os;tex=TEX\n'+src[src.index('def mat('):src.index('def area(')]).replace("tex = sys.argv[sys.argv.index('--') + 2]", 'tex = TEX'))
for o in S.collection.objects: o['btn'] = 1
root = bpy.data.objects.new('btn', None); S.collection.objects.link(root)
for o in [o for o in S.collection.objects if o.get('btn')]: o.parent = root
# --- Vraies matières du jeu ---
T = {'PaintedMetal': 'PaintedMetal', 'DarkMetal': 'DarkMetal', 'BrushedMetal': 'BrushedMetal', 'Concrete': 'Concrete', 'Wainscot': 'Wainscot', 'Floor': 'Floor', 'Ceiling': 'Ceiling', 'Leather': 'Leather', 'Rubber': 'Rubber', 'Pipe': 'Pipe', 'Paper': 'Paper', 'Hazard': 'Hazard',
     'Uniform': 'Fabric', 'Trousers': 'Fabric', 'Patch': 'Fabric', 'Belt': 'Leather', 'Boots': 'Leather', 'Helmet': 'PaintedMetal', 'RedPaint': 'PaintedMetal'}
TINT = {'PaintedMetal': (.13, .19, .13), 'Uniform': (.20, .25, .13), 'Trousers': (.13, .16, .09), 'Helmet': (.10, .13, .07), 'RedPaint': (.42, .03, .02), 'Boots': (.03, .026, .022), 'Belt': (.12, .085, .05)}
def img(f, data=False):
    for e in ('.jpg', '.png'):
        if os.path.exists(TEX + f + e):
            i = bpy.data.images.load(TEX + f + e, check_existing=True)
            if data: i.colorspace_settings.name = 'Non-Color'
            return i
def surf(m, name, tint=None, uv='UV0', scale=1):
    m.use_nodes = True; t = m.node_tree; b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED'); k = T.get(name)
    if name == 'Skin': b.inputs['Base Color'].default_value = (.45, .24, .15, 1); b.inputs['Subsurface Weight'].default_value = .08; b.inputs['Roughness'].default_value = .5; return
    if not k: return
    u = t.nodes.new('ShaderNodeUVMap'); u.uv_map = uv; mp = t.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (scale,) * 3; t.links.new(u.outputs[0], mp.inputs[0])
    def tx(i): n = t.nodes.new('ShaderNodeTexImage'); n.image = i; t.links.new(mp.outputs[0], n.inputs[0]); return n
    bc, nm, orm = img(f'T_{k}_BaseColor'), img(f'T_{k}_Normal', 1), img(f'T_{k}_ORM', 1); tint = tint or TINT.get(name)
    if bc:
        n = tx(bc)
        if tint:
            g = t.nodes.new('ShaderNodeRGBToBW'); r = t.nodes.new('ShaderNodeMapRange'); r.inputs[1].default_value = .0; r.inputs[2].default_value = .7 if name == 'PaintedMetal' else .35; r.inputs[3].default_value = .45; r.inputs[4].default_value = 1.4
            v = t.nodes.new('ShaderNodeVectorMath'); v.operation = 'SCALE'; v.inputs[0].default_value = tint; t.links.new(n.outputs[0], g.inputs[0]); t.links.new(g.outputs[0], r.inputs[0]); t.links.new(r.outputs[0], v.inputs['Scale']); t.links.new(v.outputs[0], b.inputs['Base Color'])
        else: t.links.new(n.outputs[0], b.inputs['Base Color'])
    if orm and name not in ('RedPaint',): s = t.nodes.new('ShaderNodeSeparateColor'); t.links.new(tx(orm).outputs[0], s.inputs[0]); t.links.new(s.outputs[1], b.inputs['Roughness']); t.links.new(s.outputs[2], b.inputs['Metallic'])
    if nm: n = t.nodes.new('ShaderNodeNormalMap'); n.uv_map = uv; n.inputs[0].default_value = .8; t.links.new(tx(nm).outputs[0], n.inputs[1]); t.links.new(n.outputs[0], b.inputs['Normal'])
def model(f, loc, rot=0, scale=1, patch=None, ind=None, pose={}):
    with bpy.data.libraries.load(f'{REPO}/art-source/blender/{f}.blend') as (a, b): b.objects = a.objects
    e = bpy.data.objects.new(f, None); S.collection.objects.link(e); e.location = loc; e.rotation_euler = (0, 0, math.radians(rot)); e.scale = (scale,) * 3
    for o in b.objects:
        if not o or o.type != 'MESH': continue
        S.collection.objects.link(o); o.parent = e; o.matrix_parent_inverse = Matrix(); o.hide_render = False; key = o.name.split('.')[0]
        if key in pose: o.rotation_mode = 'XYZ'; o.rotation_euler = [math.radians(v) for v in pose[key]]
        for s in o.material_slots:
            n = s.material.name[2:].split('.')[0]; m = s.material
            if n in ('Patch', 'Indicator'): m = m.copy(); s.material = m
            b_ = next((x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED'), None)
            if n == 'Patch' and patch: surf(m, n, patch)
            elif n == 'Indicator' and ind: b_.inputs['Base Color'].default_value = (*ind, 1); b_.inputs['Emission Color'].default_value = (*ind, 1); b_.inputs['Emission Strength'].default_value = 6
            elif n.startswith(('Lamp', 'Screen', 'Neon')):
                b_.inputs['Emission Strength'].default_value = 3 if n != 'Neon' else 9
                if n.startswith('Screen') and not m.get('ok'):
                    m['ok'] = 1; t = m.node_tree; k = b_.inputs['Emission Color'].links[0].from_socket; v = t.nodes.new('ShaderNodeVectorMath'); v.operation = 'MULTIPLY'; v.inputs[1].default_value = (.10, 1, .28) if 'Radar' in n else (1, .50, .08)
                    t.links.new(k, v.inputs[0]); t.links.new(v.outputs[0], b_.inputs['Emission Color']); t.links.new(v.outputs[0], b_.inputs['Base Color'])
            elif not m.get('ok'): surf(m, n); m['ok'] = 1
    return e
def perso(f, loc, rot, equipe, pose):
    """Personnage du jeu : squelette, atlas et couleurs d'équipe de np_rig."""
    with bpy.data.libraries.load(f'{REPO}/art-source/blender/{f}.blend') as (a, b): b.objects = a.objects
    rig = next(o for o in b.objects if o.type == 'ARMATURE'); ob = next(o for o in b.objects if o.type == 'MESH')
    for o in (rig, ob): S.collection.objects.link(o)
    rig.location = loc; rig.rotation_euler = (0, 0, math.radians(rot)); rig.hide_render = True; np_rig.poser(rig, pose)
    if ob.parent is None: ob.parent = rig; ob.matrix_parent_inverse = Matrix()
    m = ob.data.materials[0].copy(); ob.data.materials[0] = m
    for k, c in zip(('Uniforme', 'Ecusson'), equipe): m.node_tree.nodes[k].inputs[7].default_value = (*(2 * np_rig.lin(c)), 1)
def wall(name, corners, uvs):
    me = bpy.data.meshes.new('w'); me.from_pydata(corners, [], [(0, 1, 2, 3)]); l = me.uv_layers.new(name='UV0')
    for i, u in enumerate(uvs): l.data[i].uv = u
    o = bpy.data.objects.new('w', me); S.collection.objects.link(o); m = bpy.data.materials.get('W_' + name) or bpy.data.materials.new('W_' + name)
    if not m.get('ok'): surf(m, name, scale=.5); m['ok'] = 1
    me.materials.append(m)
wide = mode != 'cover'; X = 7.5 if wide else 3.6; Y = 2.2; Z = 4.4 if not wide else 3.9
wall('Floor', [(-X, -7, 0), (X, -7, 0), (X, Y, 0), (-X, Y, 0)], [(-X, -7), (X, -7), (X, Y), (-X, Y)])
wall('Ceiling', [(-X, -7, Z), (-X, Y, Z), (X, Y, Z), (X, -7, Z)], [(-X, -7), (-X, Y), (X, Y), (X, -7)])
for n, a, b in (('Wainscot', 0, 1.15), ('Concrete', 1.15, Z)):
    wall(n, [(-X, Y, a), (X, Y, a), (X, Y, b), (-X, Y, b)], [(-X, a), (X, a), (X, b), (-X, b)])
    for s in (-1, 1): wall(n, [(s * X, -7, a), (s * X, Y, a), (s * X, Y, b), (s * X, -7, b)], [(-7, a), (Y, a), (Y, b), (-7, b)])
model('BlastDoor', (0, Y - .02, 1.98 if not wide else 1.9), 0, 1.55)
blue, redt = (.03, .22, .85), (.75, .04, .03)
sx, sy, sr = {'cover': (.60, -2.15, 30), 'hero': (1.0, -1.5, 34), 'header': (.80, -1.75, 32)}[mode]
bras = lambda c, o: {c + 'UpperArm': (-52, 0, 0), c + 'Forearm': (-14, 0, 0), o + 'UpperArm': (6, 0, 0), o + 'Forearm': (-14, 0, 0), c + 'Thigh': (-5, 0, 0), o + 'Thigh': (6, 0, 0)}
perso('Officer', (-sx, sy, 0), sr, np_rig.BLEU, bras('Left', 'Right'))
perso('Soldier', (sx, sy, 0), -sr, np_rig.OLIVE, bras('Right', 'Left'))
model('EmergencyLight', (-2.35 if not wide else -2.7, Y, 3.1), ind=(1, .03, .01)); model('EmergencyLight', (2.35 if not wide else 2.7, Y, 3.1), ind=(1, .03, .01))
if wide:
    model('RadarConsole', (-3.7, 1.35, 0), 22); model('FireConsole', (3.7, 1.35, 0), -22)
    model('RegistryCabinet', (-5.6, 1.7, 0)); model('FuseBox', (5.7, Y, 0)); model('PipeRun', (-5, Y, 3.6)); model('PipeRun', (5, Y, 3.6))
    for x in (-4.2, 4.2): model('NeonFixture', (x, 0, Z))
# --- Pupitre du bouton ---
pm = bpy.data.materials.new('ped'); pm.use_nodes = True; bb = pm.node_tree.nodes['Principled BSDF']; bb.inputs['Base Color'].default_value = (.035, .05, .035, 1); bb.inputs['Roughness'].default_value = .4; bb.inputs['Metallic'].default_value = .5
bs, py, pz = {'cover': (.29, -3.05, .86), 'hero': (.25, -2.35, 1.0), 'header': (.25, -2.65, .92)}[mode]; tilt = math.radians(52)
prism(rsq(bs * .86, .04), 0, pz - .12, pm, .015).location = (0, py + .08, 0)
root.location = (0, py, pz); root.rotation_euler = (tilt, 0, 0); root.scale = (bs,) * 3
# --- Lumières ---
def light(kind, loc, power, col, sz=.3, tgt=None, ang=60, blend=.6):
    l = bpy.data.lights.new('l', kind); l.energy = power; l.color = col; o = bpy.data.objects.new('l', l); o.location = loc; S.collection.objects.link(o)
    if kind == 'AREA': l.size = sz
    else: l.shadow_soft_size = sz
    if kind == 'SPOT': l.spot_size = math.radians(ang); l.spot_blend = blend
    if tgt: o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
RED, COOL, WARM, BLUE = (1, .045, .015), (.62, .82, 1), (1, .72, .45), (.04, .22, 1)
light('POINT', (0, py - .12, pz + .34), 5, RED, .10)                                    # lueur du bouton
light('SPOT', (0, py + .1, 3.2), 45, WARM, .1, (0, py, pz), 26)                          # le bouton, sujet principal
light('SPOT', (0, .4, Z - .1), 95, COOL, .15, (0, Y, 2.2), 80, .9)                       # porte éclairée d'en haut
light('AREA', (-sx - 1.1, sy + 1.1, 2.7), 130, BLUE, .5, (-sx, sy, 1.4)); light('AREA', (sx + 1.1, sy + 1.1, 2.7), 62, RED, .5, (sx, sy, 1.4))    # contre-jours d'équipe
light('AREA', (-sx - .9, sy - 1.5, 2.3), 12, (.55, .65, 1), .6, (-sx, sy, 1.5)); light('AREA', (sx + .9, sy - 1.5, 2.3), 11, (1, .62, .40), .6, (sx, sy, 1.5))   # visages
light('POINT', (-2.5, Y - .5, 3.0), 14, RED, .1); light('POINT', (2.5, Y - .5, 3.0), 14, RED, .1)
if wide:
    light('SPOT', (-3.7, -.3, Z - .2), 70, (.35, 1, .55), .2, (-3.7, 1.2, .8), 55); light('SPOT', (3.7, -.3, Z - .2), 70, (1, .6, .25), .2, (3.7, 1.2, .8), 55)
w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.004, .006, .009, 1)
cam = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', cam); S.collection.objects.link(o); S.camera = o; cam.sensor_fit = 'VERTICAL' if not wide else 'HORIZONTAL'
P = {'cover': ((0, -5.0, 1.42), (0, 0, 1.60), 34), 'header': ((0, -5.0, 1.42), (0, 0, 1.44), 29), 'hero': ((0, -5.0, 1.40), (0, 0, 1.33), 25.5)}[mode]
if mode == 'header': cam.shift_x = -.20
if mode == 'cover': cam.sensor_height = 36
o.location = P[0]; o.rotation_euler = (Vector(P[1]) - Vector(P[0])).to_track_quat('-Z', 'Y').to_euler(); cam.lens = P[2]
cam.dof.use_dof = True; cam.dof.focus_distance = -sy and 5 + sy - .15; cam.dof.aperture_fstop = 5.6
r = S.render; r.engine = 'CYCLES'; S.cycles.device = 'CPU'; r.threads_mode = 'FIXED'; r.threads = 2; S.cycles.samples = spp; S.cycles.use_denoising = True; S.cycles.max_bounces = 4; S.cycles.sample_clamp_indirect = 4
r.resolution_x, r.resolution_y = int(A[4]), int(A[5]); S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - High Contrast'; r.filepath = out; bpy.ops.render.render(write_still=True)
