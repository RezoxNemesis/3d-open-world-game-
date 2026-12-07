# Watches OREZ Forge's finished Object Mode jobs and installs the wanted ones into Lumen City as they finish.
#   python autoinstall.py name[=target] ...      e.g.  sedan box_truck van bench hotdog_cart officer vendor woman_pedestrian
# A job is installed once (marker file .installed in the job folder). Runs until every wanted name is in, or 8 hours.
import sys, os, json, time, subprocess, glob
F = os.path.expanduser('~/Applications/OrezForge')
HERE = os.path.dirname(os.path.abspath(__file__))
want = {a.split('=')[0]: a.split('=')[-1] for a in sys.argv[1:]}
t0 = time.time()
while want and time.time() - t0 < 8 * 3600:
    for jf in sorted(glob.glob(F + '/assets/*/job.json')):
        d = os.path.dirname(jf)
        try:
            j = json.load(open(jf))
        except Exception:
            continue
        name = j.get('name')
        if name not in want or os.path.exists(d + '/.installed'):
            continue
        if j.get('object', {}).get('status') != 'done' or not os.path.isfile(d + '/object_report.json'):
            continue
        r = subprocess.run([sys.executable, os.path.join(HERE, 'install_to_game.py'), d, want[name]], capture_output=True, text=True)
        print(time.strftime('%H:%M:%S'), name, '->', want[name], (r.stdout + r.stderr).strip()[-300:], flush=True)
        if r.returncode == 0:
            open(d + '/.installed', 'w').write(time.ctime())
            want.pop(name)
    time.sleep(60)
print('autoinstall finished; still waiting for:', list(want), flush=True)
