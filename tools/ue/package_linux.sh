#!/bin/bash
# Build the installed Linux game into ~/Games/LumenCity/Build/Linux (LumenCityUE.sh) - compiles the project game
# target (the project enables non-default runtime plugins, so the generic UnrealGame binary cannot run it), cooks
# iteratively, pak, archive.  The editor must be closed.  ~7 min when little changed.
P="$HOME/Documents/Unreal Projects/LumenCityUE"
OUT="$HOME/Games/LumenCity/Build"
mkdir -p "$OUT"
# an open editor locks the asset registry cache and the cook fails (exit 25, seen 11 Dec 2026)
if pgrep -x UnrealEditor >/dev/null; then pkill -x UnrealEditor; for i in $(seq 1 30); do sleep 2; pgrep -x UnrealEditor >/dev/null || break; done; fi
. "$(dirname "$0")/memcap.sh"
$MEMCAP "$HOME/UnrealEngine/5.8.4/Engine/Build/BatchFiles/RunUAT.sh" BuildCookRun -project="$P/LumenCityUE.uproject" \
  -platform=Linux -clientconfig=Development -build -cook -iterate -stage -pak -archive -archivedirectory="$OUT" \
  -noP4 -utf8output -unattended > "$OUT/package.log" 2>&1
tail -3 "$OUT/package.log"
# (if a run stalls at "Reading oplog from http://[::1]:8558": the zenserver had exited - kill the run and start it
#  again, the cook relaunches zen; seen 11 Dec 2026)
