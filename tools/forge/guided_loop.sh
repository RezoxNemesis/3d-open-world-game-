#!/bin/bash
# one Guided Mode shape round:  guided_loop.sh <round> <asset.blend> <blend 0..1>
# 1 trace the reference side outline on <asset>  2 fit body keys  3 rebuild taxi  4 check all views
set -e
N=$1; A=$2; BL=${3:-1.0}
F=~/Applications/OrezForge; R=~/Games/LumenNYC/repo; W=~/Games/LumenNYC/work/taxi3
PIC=/home/vikas/Games/LumenCity/tests/checks/taxi_ref/exterior_sheet.png
D=$W/round$N; mkdir -p $D/trace $D/check
cat > $D/trace/guided.json <<J
{"name":"taxi","asset":"$A","refs":[{"name":"side","image":"$PIC","crop":[1040,15,1672,265],"view":"side"}]}
J
$F/env/bin/python $F/app/objectmode/guided_job.py $D/trace | grep -E "GUIDED_(DONE|FAIL)"
$F/env/bin/python $R/tools/blender/taxi_profile_fit.py $D/trace/side_profile.json $W/profile_fit.json $BL
blender -b --factory-startup -P $R/tools/blender/taxi_build_run.py -- $W/taxi_r$N.blend 2>&1 | grep -E "BUILD_OK|Error|Traceback" 
cat > $D/check/guided.json <<J
{"name":"taxi","asset":"$W/taxi_r$N.blend","refs":[
 {"name":"front34","image":"$PIC","crop":[0,0,1030,620],"view":"front34_l"},
 {"name":"side","image":"$PIC","crop":[1040,15,1672,265],"view":"side"},
 {"name":"rear","image":"$PIC","crop":[1150,280,1600,600],"view":"rear"}]}
J
$F/env/bin/python $F/app/objectmode/guided_job.py $D/check | grep GUIDED_OK | python3 -c "
import sys,json; s=sys.stdin.read(); d=json.loads(s[s.index('{'):]); print('ROUND $N', ' '.join('%s=%.3f'%(v['name'],v['outline_match']) for v in d['views']))"
