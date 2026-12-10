# Run npc_hide_skin.py on every NPC glb (people 1 from mpfb_native, people 2 from mpfb_people2) into work/npc_hidden.
cd ~/Games/LumenNYC/repo
mkdir -p ../work/npc_hidden
for f in ../work/mpfb_native/*.glb ../work/mpfb_people2/*.glb; do
  n=$(basename $f .glb)
  timeout 300 /snap/bin/blender -b -P tools/blender/npc_hide_skin.py -- $f ../work/npc_hidden/$n.glb 2>&1 | grep -E "^HIDE " | sed "s/^/$n /"
done
echo HIDE_ALL_DONE
