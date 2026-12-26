# Icône 3D : gros bouton rouge de lancement sur plaque rayée jaune et noire.
import sys, os, math
sys.path.insert(0, sys.argv[sys.argv.index('--') + 1]); import np_lib            # limite la charge du PC (2 cœurs, priorité basse)
import bpy, bmesh
from mathutils import Vector
out, size, spp = sys.argv[-3], int(sys.argv[-2]), int(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene
def mat(n, col, rough=.4, metal=0, emit=None, coat=0, img=None, scale=1):
    m = bpy.data.materials.new(n); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal; b.inputs['Coat Weight'].default_value = coat
    if emit: b.inputs['Emission Color'].default_value = (*emit[0], 1); b.inputs['Emission Strength'].default_value = emit[1]
    if img:
        i = t.nodes.new('ShaderNodeTexImage'); i.image = bpy.data.images.load(img); c = t.nodes.new('ShaderNodeTexCoord'); p = t.nodes.new('ShaderNodeMapping'); p.inputs['Scale'].default_value = (scale,) * 3
        t.links.new(c.outputs['Object'], p.inputs[0]); t.links.new(p.outputs[0], i.inputs[0]); t.links.new(i.outputs[0], b.inputs['Base Color'])
    return m
def done(o, m, bevel=0, seg=4):
    o.data.materials.append(m)
    if bevel: k = o.modifiers.new('b', 'BEVEL'); k.width = bevel; k.segments = seg; k.limit_method = 'ANGLE'
    for p in o.data.polygons: p.use_smooth = True
    k = o.modifiers.new('n', 'WEIGHTED_NORMAL'); return o
def prism(pts, z0, z1, m, bevel=0, seg=4):
    me = bpy.data.meshes.new('p'); bm = bmesh.new(); f = bm.faces.new([bm.verts.new((x, y, z0)) for x, y in pts]); r = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in r['geom']:
        if isinstance(v, bmesh.types.BMVert): v.co.z = z1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); o = bpy.data.objects.new('p', me); S.collection.objects.link(o); return done(o, m, bevel, seg)
def rsq(h, r, n=14): return [(sx * (h - r) + r * math.cos(a), sy * (h - r) + r * math.sin(a)) for sx, sy, q in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)) for a in [(q + i / n) * math.pi / 2 for i in range(n + 1)]]
def lathe(prof, m, n=128):
    me = bpy.data.meshes.new('l'); vs = [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for r, z in prof for i in range(n)]
    fs = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(prof) - 1) for i in range(n)]
    me.from_pydata(vs, [], fs); me.update(); o = bpy.data.objects.new('l', me); S.collection.objects.link(o); o.data.materials.append(m)
    for p in me.polygons: p.use_smooth = True
    return o
tex = sys.argv[sys.argv.index('--') + 2]
green = mat('g', (.07, .11, .06), .45, .1, coat=.3); haz = mat('h', (1, .6, 0), .5, img=os.path.join(tex, 'T_Hazard_BaseColor.jpg'), scale=.42)
dark = mat('d', (.03, .032, .035), .35, .8); steel = mat('s', (.55, .56, .55), .25, 1)
red = mat('r', (.62, .006, .004), .2, 0, ((1, .01, .004), .10), 1); white = mat('w', (1, .86, .45), .35, 0, ((1, .7, .2), .12)); glow = mat('e', (1, .1, .03), .4, 0, ((1, .03, .008), 2.2))
prism(rsq(1.0, .26), -.34, 0, green, .06, 6); prism(rsq(.89, .19), 0, .035, haz, .012)
for x in (-1, 1):
    for y in (-1, 1):
        o = prism([(x * .74 + .07 * math.cos(i * math.pi / 3), y * .74 + .07 * math.sin(i * math.pi / 3)) for i in range(6)], .035, .10, steel, .014)
lathe([(.72, .03), (.72, .10), (.70, .13), (.66, .15), (.62, .15), (.60, .13), (.585, .05)], steel); lathe([(.60, .06), (.50, .06)], glow); lathe([(.60, .055), (.001, .055)], dark)
# Bouton bombé
R, H = .535, .34; lathe([(R, .05), (R, H - .06)] + [(R - .06 + .06 * math.cos(a), H - .06 + .06 * math.sin(a)) for a in [i * math.pi / 16 for i in range(1, 8)]] + [((R - .06) * (1 - t), H + .05 * (1 - (1 - t) ** 2)) for t in [i / 16 for i in range(1, 16)]] + [(.0005, H + .05)], red)
arc = lambda r, a0, a1, n=24: [(r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
for c in (90, 210, 330): prism(arc(.40, c - 30, c + 30) + arc(.125, c + 30, c - 30), .30, .412, white, .010)
prism(arc(.082, 0, 360, 48)[:-1], .30, .418, white, .010)
def area(loc, power, sz, col):
    l = bpy.data.lights.new('a', 'AREA'); l.energy = power; l.size = sz; l.color = col; o = bpy.data.objects.new('a', l); o.location = loc; o.rotation_euler = (-Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); S.collection.objects.link(o)
area((-2.2, 2.0, 3.2), 190, 1.4, (1, .95, .86)); area((2.8, -.6, 1.6), 45, 1.2, (.55, .75, 1)); area((0, -3, 2.2), 38, 2, (1, .9, .8))
w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.10, .12, .13, 1)
cam = bpy.data.cameras.new('c'); cam.lens = 70; o = bpy.data.objects.new('c', cam); S.collection.objects.link(o); S.camera = o; t = math.radians(20); D = 4.42; tgt = Vector((0, -.045, -.05)); o.location = tgt + Vector((0, -math.sin(t) * D, math.cos(t) * D)); o.rotation_euler = (tgt - o.location).to_track_quat('-Z', 'Y').to_euler()
r = S.render; r.engine = 'CYCLES'; S.cycles.device = 'CPU'; r.threads_mode = 'FIXED'; r.threads = 2; S.cycles.samples = spp; S.cycles.use_denoising = True; S.cycles.max_bounces = 5; r.film_transparent = True; r.resolution_x = r.resolution_y = size; r.image_settings.color_mode = 'RGBA'; S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - High Contrast'; S.view_settings.exposure = -.45
r.filepath = out; bpy.ops.render.render(write_still=True)
