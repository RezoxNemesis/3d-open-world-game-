# Copy an OREZ Forge Object Mode result into Lumen City's game data (old files are backed up first).
#   python install_to_game.py <forge job dir> [game name]      e.g.  .../assets/2026..._police  police
import sys, os, json, shutil, time
job = sys.argv[1]
G = os.path.expanduser('~/Games/LumenNYC')
rep = json.load(open(os.path.join(job, 'object_report.json')))
name = rep['name']; target = sys.argv[2] if len(sys.argv) > 2 else name
gdir = os.path.join(job, 'game')
if rep['category'] == 'character':
    # a Forge person joins the city's pedestrians: the npc file (own skeleton + baked walk/run/idle clips) goes into npcs/
    src = os.path.join(gdir, name + '_npc.glb')
    if not os.path.isfile(src): sys.exit('no ' + src + ' (motion bake missing)')
    nd = os.path.join(G, 'game_data', 'npcs'); fn = 'forge_' + target + '.glb'
    meta_p = os.path.join(nd, 'npcs.json'); meta = json.load(open(meta_p)) if os.path.isfile(meta_p) else []
    bak = os.path.join(G, 'work', 'forge_backup', time.strftime('%Y%m%d-%H%M%S') + '_' + target); os.makedirs(bak, exist_ok=True)
    if os.path.isfile(meta_p): shutil.copy2(meta_p, bak)
    if os.path.isfile(os.path.join(nd, fn)): shutil.move(os.path.join(nd, fn), os.path.join(bak, fn))
    shutil.copy2(src, os.path.join(nd, fn))
    cj = src.replace('.glb', '_clips.json')
    if os.path.isfile(cj): shutil.copy2(cj, os.path.join(nd, fn.replace('.glb', '_clips.json')))
    meta = [m for m in meta if m.get('file') != fn] + [{'file': fn, 'gender': rep.get('gender', 'm'), 'source': 'forge'}]
    json.dump(meta, open(meta_p, 'w'), indent=1)
    print('installed', fn, 'as a pedestrian in', nd, '(', len(meta), 'people; backup', bak, ')'); sys.exit(0)
dst = os.path.join(G, 'game_data', 'vehicles' if rep['category'] == 'car' else 'props')
if target in ('fire_escape',):          # facade kit pieces live with the facade kit
    dst = os.path.join(G, 'game_data', 'facade')
# street furniture is drawn thousands of times: each kind gets a face budget (the far copy of a car does the same job)
BUDGET = {'lamp': 4000, 'traffic_light': 2200, 'litter_bin': 900, 'news_box': 900, 'hydrant': 1500, 'mailbox': 1200,
          'meter': 800, 'bench': 1500, 'hvac': 900, 'steam_stack': 700, 'bus_shelter': 3000, 'water_tower': 3000,
          'tree': 4500, 'fire_escape': 4000, 'park_elm': 6000, 'subway_entrance': 3000, 'tugboat': 15000, 'ferry': 30000,
          'empire_state': 60000, 'chrysler': 50000, 'one_wtc': 40000, 'statue_of_liberty': 50000, 'flatiron': 30000, 'bridge_tower': 25000}
if rep['category'] != 'car':
    bud = next((v for k, v in BUDGET.items() if target.startswith(k)), None)
    src_glb = os.path.join(gdir, name + '.glb')
    full_glb = src_glb.replace('.glb', '_full.glb')        # the Forge original is kept, every install decimates from it
    if bud and os.path.isfile(src_glb) and not os.path.isfile(full_glb): shutil.copy2(src_glb, full_glb)
    if bud and os.path.isfile(full_glb):
        import subprocess, shutil as _sh
        code = ("import bpy,sys;a=sys.argv[sys.argv.index('--')+1:];bpy.ops.wm.read_factory_settings(use_empty=True);"
                "bpy.ops.import_scene.gltf(filepath=a[0]);ms=[o for o in bpy.data.objects if o.type=='MESH'];"
                "tot=sum(len(o.data.polygons) for o in ms);r=min(1.0,float(a[2])/max(1,tot))\n"
                "for o in ms:\n"
                "  bpy.context.view_layer.objects.active=o\n"
                "  if r<1.0:\n"
                "    m=o.modifiers.new('d','DECIMATE');m.ratio=r;bpy.ops.object.modifier_apply(modifier='d')\n"
                "bpy.ops.export_scene.gltf(filepath=a[1],export_format='GLB',export_yup=True)\n"
                "print('BUDGET',tot,'->',sum(len(o.data.polygons) for o in ms))")
        out_glb = src_glb.replace('.glb', '_game.glb')
        r_ = subprocess.run([_sh.which('blender') or '/usr/bin/blender', '-b', '--factory-startup', '--python-expr', code, '--', full_glb, out_glb, str(bud)],
                            capture_output=True, text=True, timeout=900)
        line = [l for l in r_.stdout.splitlines() if l.startswith('BUDGET')]
        if os.path.isfile(out_glb):
            os.replace(out_glb, src_glb); print('game budget', target, line[0] if line else '')
bak = os.path.join(G, 'work', 'forge_backup', time.strftime('%Y%m%d-%H%M%S') + '_' + target)
os.makedirs(bak, exist_ok=True)
for f in os.listdir(dst):
    if f == target + '.json' or f == target + '.glb' or f.startswith(target + '_'):
        shutil.move(os.path.join(dst, f), os.path.join(bak, f))
n = 0
for f in os.listdir(gdir):
    if '.blend' in f or f.endswith('_full.glb'): continue
    out = f.replace(name, target, 1) if f.startswith(name) else f
    if out.endswith('.json'):
        info = json.load(open(os.path.join(gdir, f))); info['name'] = target
        for p in info.get('parts', {}).values():
            if 'file' in p: p['file'] = p['file'].replace(name, target, 1)
        json.dump(info, open(os.path.join(dst, out), 'w'), indent=1)
    else:
        shutil.copy2(os.path.join(gdir, f), os.path.join(dst, out))
    n += 1
print('installed', n, 'files as', target, 'into', dst, '(backup', bak + ')')
# textures inside the installed files: at most 1024 px (2048 for the hero), so the 6 GB card keeps its headroom
try:
    import subprocess as _sp
    _sp.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'shrink_tex.py')], timeout=600)
except Exception as e:
    print('texture shrink skipped', e)
