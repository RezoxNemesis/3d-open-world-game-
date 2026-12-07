# Lumen City NYC: New Yorkers. Generates varied people with MPFB (MakeHuman in Blender): body shape, age, skin, hair, clothes,
# all CC0 MakeHuman assets, on the same "default" rig as the hero so the hero's motion capture plays on every one of them.
#   blender -b --python tools/chars/npc_gen.py -- <out dir> <count>
# Each person is exported as <out>/npc_<i>.glb (rig named like the hero's, so the game reuses the hero's animations).
import bpy, sys, os, random, json
from bl_ext.blender_org.mpfb.services.humanservice import HumanService
argv = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.expanduser(argv[0]); N = int(argv[1]); os.makedirs(OUT, exist_ok=True)
SKINS = {('m', 'young'): ['young_african_male', 'young_asian_male', 'young_caucasian_male', 'young_caucasian_male2'],
         ('f', 'young'): ['young_african_female', 'young_asian_female', 'young_caucasian_female', 'young_caucasian_female2'],
         ('m', 'middleage'): ['middleage_african_male', 'middleage_asian_male', 'middleage_caucasian_male'],
         ('f', 'middleage'): ['middleage_african_female', 'middleage_asian_female', 'middleage_caucasian_female'],
         ('m', 'old'): ['old_african_male', 'old_asian_male', 'old_caucasian_male'], ('f', 'old'): ['old_african_female', 'old_asian_female', 'old_caucasian_female']}
CLOTHES = {'m': ['male_casualsuit01', 'male_casualsuit02', 'male_casualsuit03', 'male_casualsuit04', 'male_casualsuit05', 'male_casualsuit06', 'male_elegantsuit01', 'male_worksuit01'],
           'f': ['female_casualsuit01', 'female_casualsuit02', 'female_elegantsuit01', 'female_sportsuit01']}
HAIR = {'m': ['short01', 'short02', 'short03', 'short04', 'afro01'], 'f': ['bob01', 'bob02', 'braid01', 'long01', 'ponytail01', 'afro01']}
SHOES = ['shoes01', 'shoes02', 'shoes03', 'shoes04', 'shoes05', 'shoes06']
rng = random.Random(77)
meta = []
for i in range(N):
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    g = 'm' if i % 2 == 0 else 'f'
    agek = rng.choice(['young', 'young', 'middleage', 'middleage', 'old'])
    age = {'young': rng.uniform(0.42, 0.52), 'middleage': rng.uniform(0.6, 0.75), 'old': rng.uniform(0.85, 0.95)}[agek]
    skin = rng.choice(SKINS[(g, agek)])
    race = {'african': 0.0, 'asian': 0.0, 'caucasian': 0.0}
    race['african' if 'african' in skin else 'asian' if 'asian' in skin else 'caucasian'] = 0.7
    for k in race:
        if race[k] == 0.0: race[k] = 0.15
    info = {'phenotype': {'age': age, 'gender': 1.0 if g == 'm' else 0.0, 'muscle': rng.uniform(0.35, 0.7), 'weight': rng.uniform(0.35, 0.75), 'height': rng.uniform(0.35, 0.7),
                          'proportions': 0.55, 'cupsize': 0.5, 'firmness': 0.5, 'race': race},
            'rig': 'default', 'eyes': 'high-poly/high-poly.mhclo', 'eyebrows': f'eyebrow00{rng.randint(1, 9)}/eyebrow00{rng.randint(1, 9)}.mhclo'.replace('eyebrow00', 'eyebrow00'),
            'eyelashes': 'eyelashes01/eyelashes01.mhclo', 'teeth': 'teeth_base/teeth_base.mhclo', 'tongue': '', 'proxy': '',
            'hair': '' if (g == 'm' and agek == 'old' and rng.random() < 0.4) else (lambda h: f'{h}/{h}.mhclo')(rng.choice(HAIR[g])),
            'clothes': [(lambda c: f'{c}/{c}.mhclo')(rng.choice(CLOTHES[g])), (lambda s: f'{s}/{s}.mhclo')(rng.choice(SHOES))],
            'skin_mhmat': f'{skin}/{skin}.mhmat', 'skin_material_type': 'GAMEENGINE', 'eyes_material_type': 'GAMEENGINE', 'clothes_material_type': 'GAMEENGINE',
            'skin_material_settings': {}, 'eyes_material_settings': {}, 'targets': [], 'expressions': [], 'makeup': []}
    eb = rng.randint(1, 9); info['eyebrows'] = f'eyebrow00{eb}/eyebrow00{eb}.mhclo'
    st = HumanService.get_default_deserialization_settings(); st['subdiv_levels'] = 0; st['override_clothes_model'] = 'GAMEENGINE'; st['material_instances'] = 'NEVER'
    try:
        body = HumanService.deserialize_from_dict(info, st)
    except Exception as e:
        print('NPC FAIL', i, e); continue
    rig = body.parent if body.parent and body.parent.type == 'ARMATURE' else next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    if rig is None: print('NPC NORIG', i); continue
    rig.name = 'Hero.rig'; rig.data.name = 'Hero.rig'
    # apply masks (skin under clothes), drop subdivision, keep it light
    for o in [x for x in bpy.data.objects if x.type == 'MESH']:
        bpy.context.view_layer.objects.active = o
        for m in list(o.modifiers):
            if m.type == 'MASK':
                with bpy.context.temp_override(object=o, active_object=o): bpy.ops.object.modifier_apply(modifier=m.name)
            elif m.type == 'SUBSURF': o.modifiers.remove(m)
        if o.data.shape_keys:
            with bpy.context.temp_override(object=o, active_object=o): bpy.ops.object.shape_key_remove(all=True, apply_mix=True)
        # helper geometry (the joint cubes and the tights/skirt helpers) is never shown
        if 'helper' in o.name.lower(): bpy.data.objects.remove(o, do_unlink=True)
    for o in bpy.data.objects: o.select_set(o.type in ('MESH', 'ARMATURE'))
    bpy.context.view_layer.objects.active = rig
    f = f'{OUT}/npc_{i}.glb'
    bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', use_selection=True, export_apply=False, export_animations=False, export_skins=True, export_morph=False,
                              export_yup=True, export_image_format='AUTO', export_def_bones=False)
    tris = 0
    for o in bpy.data.objects:
        if o.type == 'MESH': o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles)
    meta.append({'file': os.path.basename(f), 'gender': g, 'age': agek, 'skin': skin, 'tris': tris})
    print('NPC OK', i, g, agek, skin, tris, flush=True)
json.dump(meta, open(f'{OUT}/npcs.json', 'w'), indent=1)
print('NPCS DONE', len(meta))
