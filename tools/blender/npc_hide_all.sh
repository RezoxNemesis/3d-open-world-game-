# Final NPC glbs: people 1 (work/mpfb_native) and rebuilt people 2 (work/people2b), skin under clothes removed,
# into work/npc_final. Editor closed.
cd ~/Games/LumenNYC/repo
mkdir -p ../work/npc_final
for f in ../work/mpfb_native/*.glb $(ls ../work/people2b/*.glb | grep -v _h.glb); do
  n=$(basename $f .glb)
  timeout 300 /snap/bin/blender -b -P tools/blender/npc_hide_skin.py -- $f ../work/npc_final/$n.glb 2>&1 | grep -E "^HIDE " | sed "s/^/$n /"
done
echo HIDE_ALL_DONE
