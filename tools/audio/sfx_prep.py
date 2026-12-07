# Turns the harvested Freesound recordings (ext/sfx) into game sounds (game_data/sfx):
#  - footstep recordings are cut into single steps at their onsets (step_concrete_N.wav, step_run_N.wav)
#  - gunshots, horns, doors etc. are trimmed of leading silence and normalised
#  - ambience, rain and wind loops are kept whole (ogg), normalised to a common loudness
# python3 sfx_prep.py <ext/sfx> <game_data/sfx>     (needs ffmpeg and numpy)
import sys, os, json, subprocess, numpy as np, wave, shutil
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
SR = 44100
def load(f):
    raw = subprocess.run(['ffmpeg', '-v', 'quiet', '-i', f, '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
def save(f, x):
    x = np.clip(x, -1, 1); w = wave.open(f, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((x * 32767).astype(np.int16).tobytes()); w.close()
def env(x, win=441):
    k = np.ones(win) / win; return np.convolve(np.abs(x), k, 'same')
LOOPS = ('amb_', 'rain', 'wind', 'crowd', 'water', 'subway', 'engine_idle')
counts = {}
credits = json.load(open(os.path.join(src, 'credits.json'))) if os.path.exists(os.path.join(src, 'credits.json')) else []
files = sorted(x for x in os.listdir(src) if x.endswith('.ogg'))
for fn in files:
    k = fn[:-4].rsplit('_', 1)[0]; f = os.path.join(src, fn)
    if not os.path.exists(f) or os.path.getsize(f) < 2000: continue
    if k.startswith(LOOPS):
        n = counts.get(k, 0); counts[k] = n + 1
        if n >= 2: continue
        out = os.path.join(dst, '%s_%d.ogg' % (k, n))
        subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-i', f, '-af', 'loudnorm=I=-20:TP=-2', '-ac', '2', '-ar', '44100', '-c:a', 'libvorbis', '-q:a', '6', out])
        continue
    x = load(f)
    if len(x) < SR * 0.05: continue
    x = x / (np.max(np.abs(x)) + 1e-6) * 0.9
    if k.startswith('step'):
        e = env(x); thr = max(0.08, np.percentile(e, 92) * 0.6)
        i = 0; got = 0
        while i < len(x) - int(SR * 0.3) and got < 10:
            if e[i] > thr:
                a = max(0, i - int(SR * 0.01)); seg = x[a:a + int(SR * 0.32)].copy()
                fade = np.linspace(1, 0, int(SR * 0.08)); seg[-len(fade):] *= fade
                n = counts.get(k, 0); counts[k] = n + 1
                save(os.path.join(dst, '%s_%d.wav' % (k, n)), seg / (np.max(np.abs(seg)) + 1e-6) * 0.85); got += 1
                i += int(SR * 0.28)
            else: i += 64
        continue
    # one-shots: cut leading silence, keep up to 4 s (sirens 9 s)
    e = env(x); st = int(np.argmax(e > 0.03)); x = x[max(0, st - 200):]
    x = x[:int(SR * (9 if k == 'siren' else 4))]
    fade = np.linspace(1, 0, min(len(x), int(SR * 0.15))); x[-len(fade):] *= fade
    n = counts.get(k, 0); counts[k] = n + 1
    save(os.path.join(dst, '%s_%d.wav' % (k, n)), x)
json.dump(credits, open(os.path.join(dst, 'credits.json'), 'w'), indent=1)
print('SFX PREP', counts)
