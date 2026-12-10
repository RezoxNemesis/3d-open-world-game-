#!/bin/bash
# Run the installed (packaged) game for N seconds (default 180) with the autotest route (walk, drive, fight...) and report
# whether it crashed.  Uses the desktop session's display.  Prints SOAK OK / SOAK CRASH and the crash stack head.
. "$HOME/Games/LumenNYC/envsess.sh"
N=${1:-180}
# the editor holds ~4 GB of the 6 GB GPU: with it open the game dies in Vulkan allocation (seen 11 Dec 2026)
if pgrep -x UnrealEditor >/dev/null; then pkill -x UnrealEditor; sleep 8; fi
B="$HOME/Games/LumenCity/Build/Linux"
CR="$B/LumenCityUE/Saved/Crashes"
before=$(ls "$CR" 2>/dev/null | wc -l)
cd "$B"
./LumenCityUE.sh -windowed -ResX=1280 -ResY=720 -autotest > /tmp/soak.log 2>&1 &
for i in $(seq 1 "$N"); do
  sleep 1
  pgrep -x LumenCityUE >/dev/null || break
done
alive=$(pgrep -x LumenCityUE >/dev/null && echo yes || echo no)
pkill -x LumenCityUE
sleep 3
# the game opens a file manager on its FPS chart folder when it quits; close it (they piled up on the desktop)
for p in $(ps -eo pid,args | grep "Profiling/FPSChartStats" | grep -v grep | awk '{print $1}'); do kill $p 2>/dev/null; done
after=$(ls "$CR" 2>/dev/null | wc -l)
if [ "$after" -gt "$before" ]; then
  echo "SOAK CRASH after ${i}s"
  d=$(ls -td "$CR"/*/ | head -1)
  sed -n '/CALLSTACK START/,+8p' "$d/Diagnostics.txt" | cut -c1-160
else
  echo "SOAK OK ran ${i}s alive=$alive"
fi
L="$B/LumenCityUE/Saved/Logs/LumenCityUE.log"
grep -a "Took .* to LoadMap" "$L" | cut -c1-120
grep -aE "FPS|fps" "$L" | tail -2 | cut -c1-160
