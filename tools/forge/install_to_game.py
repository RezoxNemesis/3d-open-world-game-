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
bak = os.path.join(G, 'work', 'forge_backup', time.strftime('%Y%m%d-%H%M%S') + '_' + target)
os.makedirs(bak, exist_ok=True)
for f in os.listdir(dst):
    if f == target + '.json' or f == target + '.glb' or f.startswith(target + '_'):
        shutil.move(os.path.join(dst, f), os.path.join(bak, f))
n = 0
for f in os.listdir(gdir):
    if '.blend' in f: continue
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
