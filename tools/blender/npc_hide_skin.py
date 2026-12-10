# Lumen City: remove body skin that is hidden under clothes on a finished NPC glb, so skin never pokes through
# the clothes when the person walks, and the clothes keep no gaps at the shoulders.
#   blender -b -P tools/blender/npc_hide_skin.py -- in.glb out.glb
# A body vertex counts as covered when a ray along its normal meets a garment surface (facing the same way)
# within a few cm. The covered area is then shrunk by two rings of vertices so the edges of garments
# (necklines, sleeves, hems) never show a hole. Only body faces whose every vertex is still covered go.
import bpy, bmesh, sys
from mathutils.bvhtree import BVHTree

a = sys.argv[sys.argv.index('--') + 1:]
SRC, DST = a[0], a[1]
for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.import_scene.gltf(filepath=SRC)
NOT_CLOTH = ('eyelash', 'eyebrow', 'teeth', 'tongue', 'low-poly', 'high-poly', 'eye', 'short0', 'long0', 'bob0', 'braid',
             'ponytail', 'afro', 'hair')
MAXD = {'tight': 0.035, 'loose': 0.03}
total = 0
for o in [x for x in bpy.data.objects if x.type == 'MESH']:
    me = o.data
    slots = [(m.name.lower() if m else '') for m in me.materials]
    body_i = {i for i, s in enumerate(slots) if s.endswith('_body') or s.endswith('body')}
    cloth_i = {i for i, s in enumerate(slots) if i not in body_i and s and not any(k in s for k in NOT_CLOTH)}
    if not body_i or not cloth_i:
        print('SKIP', o.name, slots); continue
    bm = bmesh.new(); bm.from_mesh(me)
    bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
    cl = bmesh.new()
    cverts = {}
    for f in bm.faces:
        if f.material_index in cloth_i:
            vs = []
            for v in f.verts:
                if v.index not in cverts: cverts[v.index] = cl.verts.new(v.co)
                vs.append(cverts[v.index])
            try: cl.faces.new(vs)
            except ValueError: pass
    cl.normal_update()
    tree = BVHTree.FromBMesh(cl)
    bverts = {v for f in bm.faces if f.material_index in body_i for v in f.verts}
    covered = set()
    for v in bverts:
        n = v.normal
        if n.length < 0.5: continue
        hit = tree.ray_cast(v.co - n * 0.002, n, MAXD['tight'])
        if hit[0] is not None and abs(hit[1].dot(n)) > 0.3:
            covered.add(v)
    # shrink twice: a vertex next to uncovered skin is kept
    for _ in range(2):
        edge = {v for v in covered if any(e.other_vert(v) not in covered for e in v.link_edges if e.other_vert(v) in bverts)}
        covered -= edge
    dead = [f for f in bm.faces if f.material_index in body_i and all(v in covered for v in f.verts)]
    print('HIDE', o.name, 'body verts', len(bverts), 'covered', len(covered), 'faces removed', len(dead), flush=True)
    total += len(dead)
    bmesh.ops.delete(bm, geom=dead, context='FACES_ONLY')
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(me); bm.free(); cl.free()
# only the skinned person goes out (stray helper meshes such as an Icosphere stay behind)
for o in bpy.data.objects: o.select_set(o.type == 'ARMATURE' or (o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)))
bpy.ops.export_scene.gltf(filepath=DST, export_format='GLB', use_selection=True, export_apply=False, export_animations=False,
                          export_skins=True, export_morph=False, export_yup=True, export_image_format='AUTO', export_def_bones=False)
print('HIDE_OK', total)
