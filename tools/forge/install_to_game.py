# Copy an OREZ Forge Object Mode result into Lumen City's game data (old files are backed up first).
#   python install_to_game.py <forge job dir> [game name]      e.g.  .../assets/2026..._police  police
import sys, os, json, shutil, time
job = sys.argv[1]
G = os.path.expanduser('~/Games/LumenNYC')
rep = json.load(open(os.path.join(job, 'object_report.json')))
name = rep['name']; target = sys.argv[2] if len(sys.argv) > 2 else name
gdir = os.path.join(job, 'game')
dst = os.path.join(G, 'game_data', 'vehicles' if rep['category'] == 'car' else 'props')
bak = os.path.join(G, 'work', 'forge_backup', time.strftime('%Y%m%d-%H%M%S') + '_' + target)
os.makedirs(bak, exist_ok=True)
for f in os.listdir(dst):
    if f == target + '.json' or f == target + '.glb' or f.startswith(target + '_'):
        shutil.move(os.path.join(dst, f), os.path.join(bak, f))
n = 0
for f in os.listdir(gdir):
    if f.endswith('.blend'): continue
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
