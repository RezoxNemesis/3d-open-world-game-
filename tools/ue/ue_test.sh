#!/bin/bash
# Full standalone play test: closes the editor, plays the game for ~3 minutes with -autotest (scripted real inputs),
# collects log lines, FPS chart, GPU memory, screenshots, then reopens the editor.
# Results: ~/Games/LumenCity/tests/<stamp>/  (summary.txt + shots)
P="$HOME/Documents/Unreal Projects/LumenCityUE"
. "$(dirname "$0")/memcap.sh"
UE="$HOME/UnrealEngine/5.8.4/Engine/Binaries/Linux/UnrealEditor"
STAMP=$(date +%Y%m%d_%H%M)
OUT="$HOME/Games/LumenCity/tests/$STAMP"
mkdir -p "$OUT"
PS=$(pgrep -u "$USER" -x plasmashell | head -1)
if [ -n "$PS" ]; then
  while IFS= read -r -d '' kv; do
    case "$kv" in DISPLAY=*|WAYLAND_DISPLAY=*|XDG_RUNTIME_DIR=*|XDG_SESSION_TYPE=*|DBUS_SESSION_BUS_ADDRESS=*|XAUTHORITY=*) export "$kv";; esac
  done < /proc/$PS/environ
fi
exec > "$OUT/runner.log" 2>&1
for p in $(pgrep -f "Binaries/Linux/UnrealEditor $P"); do kill "$p"; done
for i in $(seq 1 60); do pgrep -f "Binaries/Linux/UnrealEditor $P" >/dev/null || break; sleep 1; done
for p in $(pgrep -f "Binaries/Linux/UnrealEditor $P"); do kill -9 "$p"; done
echo "editor closed $(date +%T)"
rm -rf "$P/Saved/Profiling/FPSChartStats" "$P/Saved/Screenshots/Linux"
date +%s > "$OUT/start"
$MEMCAP "$UE" "$P/LumenCityUE.uproject" -game -ResX=1920 -ResY=1080 -windowed -autotest -ExecCmds="t.MaxFPS 0,r.ScreenPercentage 70,sg.ShadowQuality 2,sg.GlobalIlluminationQuality 2,sg.ReflectionQuality 2,r.Streaming.PoolSize 1500" > "$OUT/game_stdout.log" 2>&1 &
GP=$!
( while kill -0 $GP 2>/dev/null; do echo "$(date +%T) $(nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader)"; sleep 5; done ) > "$OUT/gpu.log" &
for i in $(seq 1 420); do kill -0 $GP 2>/dev/null || break; sleep 1; done
kill $GP 2>/dev/null; sleep 2; kill -9 $GP 2>/dev/null
echo "game done $(date +%T) after $(( $(date +%s) - $(cat $OUT/start) )) s"
L="$P/Saved/Logs/LumenCityUE.log"
cp "$L" "$OUT/game.log"
cp -r "$P/Saved/Profiling/FPSChartStats" "$OUT/" 2>/dev/null
find "$P/Saved/Screenshots" -name "*.png" -newer "$OUT/start" -exec cp {} "$OUT/" \;
{
  echo "== AUTOTEST"; grep "AUTOTEST" "$L" | sed 's/.*AUTOTEST/AUTOTEST/' | awk 'NR%5==1'
  echo "== FPS"; grep -hE "FPS average|GPU frametime|GameThread frametime|RenderThread frametime|syncs missed|Avg. hitch" "$OUT"/FPSChartStats/*/*.log 2>/dev/null
  echo "== GPU"; sort -t, -k2 -n "$OUT/gpu.log" | tail -3
  echo "== ERRORS"; grep -E "Error|Warning: Failed to allocate|Ensure condition|Script Stack|Accessed None" "$L" | grep -v "LogConfig\|DerivedData" | sort | uniq -c | sort -rn | head -25
} > "$OUT/summary.txt"
echo "$OUT" > "$HOME/Games/LumenCity/tests/latest"
"$HOME/Games/LumenNYC/ue_open.sh"
echo "TEST DONE $(date +%T)"
