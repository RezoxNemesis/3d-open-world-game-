#!/bin/bash
# Lumen City (Unreal) speed test: closes the editor, runs the game on its own for ~45 s (BP_DriveManager measures with
# FPSChart when started with -perftest, then quits), records video memory, and opens the editor again.
P="$HOME/Documents/Unreal Projects/LumenCityUE"
UE="$HOME/UnrealEngine/5.8.4/Engine/Binaries/Linux/UnrealEditor"
exec > /tmp/ue_perftest.log 2>&1
sleep 4
for p in $(pgrep -f "Binaries/Linux/UnrealEditor $P"); do kill "$p"; done
for i in $(seq 1 60); do pgrep -f "Binaries/Linux/UnrealEditor $P" >/dev/null || break; sleep 1; done
for p in $(pgrep -f "Binaries/Linux/UnrealEditor $P"); do kill -9 "$p"; done
echo "editor closed $(date +%T)"
rm -rf "$P/Saved/Profiling/FPSChartStats"
"$UE" "$P/LumenCityUE.uproject" -game -ResX=1920 -ResY=1080 -windowed -perftest $EXTRA > /tmp/ue_game.log 2>&1 &
GP=$!
( for i in $(seq 1 30); do sleep 4; echo "$(date +%T) $(nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader)"; done ) > /tmp/ue_gpu.log &
MP=$!
for i in $(seq 1 150); do kill -0 $GP 2>/dev/null || break; sleep 1; done
kill $GP 2>/dev/null; kill $MP 2>/dev/null
echo "game done $(date +%T)"
grep -iE "fps|frametime|frame time|hitch" "$P/Saved/Logs/LumenCityUE.log" | grep -v -i "console" | tail -25
find "$P/Saved/Profiling" -name '*.log' -newer /tmp/ue_game.log -o -name '*.csv' -newer /tmp/ue_perftest.log 2>/dev/null | head
cat /tmp/ue_gpu.log | tail -8
for i in $(seq 1 30); do ss -tan | grep -q ":8000 " || break; sleep 1; done; sleep 3
cd /tmp && env -i HOME="$HOME" USER="$USER" PATH="/usr/bin:/bin" DISPLAY="$DISPLAY" WAYLAND_DISPLAY="$WAYLAND_DISPLAY" XDG_RUNTIME_DIR="$XDG_RUNTIME_DIR" DBUS_SESSION_BUS_ADDRESS="$DBUS_SESSION_BUS_ADDRESS" XDG_SESSION_TYPE="$XDG_SESSION_TYPE" setsid nohup "$UE" "$P/LumenCityUE.uproject" > /tmp/ue_lumen.log 2>&1 < /dev/null &
echo "PERFTEST DONE $(date +%T)"
