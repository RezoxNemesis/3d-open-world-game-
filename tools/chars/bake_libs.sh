#!/bin/bash
# Motion libraries for the game, all baked with bake_pos.py (one job at a time, low priority so the PC stays usable).
#   bake_libs.sh <LumenNYC dir> [f|m|hero ...]
H=$1; shift
BL=/snap/blender/7998/blender
BN=$H/ext/bandai/dataset/Bandai-Namco-Research-Motiondataset-1/data/dataset-1
RS=$H/ext/rocketbox/Assets/Animations/all_animations_max_motextr_static
RX=$H/ext/rocketbox/Assets/Animations/all_animations_max_motextr_xy
CM=$H/ext/cmu/data
mkdir -p $H/work/anim
for who in "${@:-f m hero}"; do
case $who in
f) TGT=$H/game_data/npcs/npc_3.glb; OUT=$H/work/anim/anim_f.glb
   CL="walk=${BN}_walk_feminine_001.bvh!loop,run=${BN}_run_feminine_001.bvh!loop,idle=$RS/f_idle_neutral_01.max.fbx,idle2=$RS/f_idle_neutral_02.max.fbx,look=$RS/f_idle_look_around_01.max.fbx,phone=$RS/f_cell_phone_textmessage.max.fbx@0-400,wave=${BN}_byebye_feminine_001.bvh,walk_tired=${BN}_walk_tired_001.bvh!loop,dash=${BN}_dash_feminine_001.bvh!loop" ;;
m) TGT=$H/game_data/npcs/npc_2.glb; OUT=$H/work/anim/anim_m.glb
   CL="walk=${BN}_walk_normal_001.bvh!loop,run=${BN}_run_normal_001.bvh!loop,idle=$RS/m_idle_neutral_01.max.fbx,idle2=$RS/m_idle_neutral_02.max.fbx,look=$RS/m_idle_look_around_01.max.fbx,phone=$RS/m_cell_phone_talk_01.max.fbx@0-450,wave=${BN}_byebye_normal_001.bvh,walk_tired=${BN}_walk_old_001.bvh!loop,dash=${BN}_dash_normal_001.bvh!loop" ;;
hero) TGT=hero; OUT=$H/work/anim/vikas.glb
   CL="idle=$RS/m_idle_breathe_01.max.fbx,walk=$RX/m_walk_neutral_01.max.fbx,run=$RX/m_run_neutral_01.max.fbx,sprint=$RX/m_run_fast_01.max.fbx,jog=$RX/m_run_slow_01.max.fbx,walk_fast=$RX/m_walk_fast_01.max.fbx"
   CL="$CL,look=$RS/m_idle_look_around_01.max.fbx,idle2=$RS/m_idle_neutral_02.max.fbx@0-300,wave=$RS/m_wave_01.max.fbx,phone=$RS/m_cell_phone_talk_01.max.fbx@0-450"
   CL="$CL,strafe_l=${BN}_walk-left_normal_001.bvh!loop,strafe_r=${BN}_walk-right_normal_001.bvh!loop,walk_back=${BN}_walk-back_normal_001.bvh!loop"
   CL="$CL,punch=${BN}_punch_normal_001.bvh,kick=${BN}_kick_normal_001.bvh,jump=$CM/016/16_01.bvh,run_jump=$CM/049/49_04.bvh,fall=$CM/090/90_16.bvh,getup=$CM/139/139_18.bvh"
   CL="$CL,box_idle=$CM/013/13_17.bvh@0-600,crouch_walk=$CM/136/136_09.bvh!loop,climb=$CM/013/13_33.bvh,duck=$CM/139/139_09.bvh,draw=$CM/139/139_05.bvh,landing=$CM/082/82_02.bvh" ;;
esac
if [ "$TGT" = "hero" ]; then
  nice -n 10 $BL -b ~/Games/LumenCity/forge/hero/hero_game.blend --python $H/repo/tools/chars/bake_pos.py -- --target hero --out $OUT --clips "$CL" 2>&1 | grep -E "CLIP|BAKE|MISSING|BAD|Error|Traceback|line [0-9]"
else
  nice -n 10 $BL -b --python $H/repo/tools/chars/bake_pos.py -- --target $TGT --out $OUT --clips "$CL" 2>&1 | grep -E "CLIP|BAKE|MISSING|BAD|Error|Traceback|line [0-9]"
fi
done
echo LIBS DONE
