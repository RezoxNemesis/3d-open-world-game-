#!/bin/bash
# Every New Yorker gets the motion baked onto their OWN skeleton (women's clips for women, men's for men), saved inside
# their own npc_i.glb. A shared library from one body did not fit the others: Blender re-orients bones on import, so
# rotations baked on one imported body twisted (or vanished) every other body. Then the far versions are rebuilt from them.
#   bake_npcs.sh <LumenNYC dir>
H=$1
BL=/snap/blender/7998/blender
BN=$H/ext/bandai/dataset/Bandai-Namco-Research-Motiondataset-1/data/dataset-1
RS=$H/ext/rocketbox/Assets/Animations/all_animations_max_motextr_static
CF="walk=${BN}_walk_feminine_001.bvh!loop,run=${BN}_run_feminine_001.bvh!loop,idle=$RS/f_idle_neutral_01.max.fbx@0-300,idle2=$RS/f_idle_neutral_02.max.fbx@0-300,look=$RS/f_idle_look_around_01.max.fbx,phone=$RS/f_cell_phone_textmessage.max.fbx@0-300,wave=${BN}_byebye_feminine_001.bvh,dash=${BN}_dash_feminine_001.bvh!loop"
CM="walk=${BN}_walk_normal_001.bvh!loop,run=${BN}_run_normal_001.bvh!loop,idle=$RS/m_idle_neutral_01.max.fbx@0-300,idle2=$RS/m_idle_neutral_02.max.fbx@0-300,look=$RS/m_idle_look_around_01.max.fbx,phone=$RS/m_cell_phone_talk_01.max.fbx@0-300,wave=${BN}_byebye_normal_001.bvh,dash=${BN}_dash_normal_001.bvh!loop,punch=${BN}_punch_normal_001.bvh"
mkdir -p $H/work/npc_orig
python3 - "$H" <<'PY' > /tmp/npc_list.txt
import json,sys
for m in json.load(open(sys.argv[1]+'/game_data/npcs/npcs.json')): print(m['file'], m.get('gender','m'))
PY
while read f g; do
  [ -f $H/work/npc_orig/$f ] || cp $H/game_data/npcs/$f $H/work/npc_orig/$f
  CL=$CM; [ "$g" = "f" ] && CL=$CF
  nice -n 10 $BL -b --python $H/repo/tools/chars/bake_pos.py -- --target $H/work/npc_orig/$f --out $H/game_data/npcs/$f --clips "$CL" 2>&1 | grep -E "BAKE|MISSING|Error|Traceback" | head -3
done < /tmp/npc_list.txt
rm -f $H/game_data/npcs/*_lo.glb
nice -n 10 $BL -b --python $H/repo/tools/chars/npc_lod.py -- $H/game_data/npcs 2>&1 | grep -E "LOD DONE|Error"
python3 $H/repo/tools/glb_strip_icc.py $H/game_data/npcs/*.glb | tail -1
echo NPCS DONE
