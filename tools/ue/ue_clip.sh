#!/bin/bash
# Record a gameplay clip: closes the editor, runs the game with -cliptest on a fixed 30 fps step (every frame of the
# scripted segments is screenshotted), encodes ~/Games/LumenCity/clips/<stamp>/clip.mp4, reopens the editor.
#   ue_clip.sh [label]
P="$HOME/Documents/Unreal Projects/LumenCityUE"
. "$(dirname "$0")/memcap.sh"
UE="$HOME/UnrealEngine/5.8.4/Engine/Binaries/Linux/UnrealEditor"
STAMP=$(date +%Y%m%d_%H%M)${1:+_$1}
OUT="$HOME/Games/LumenCity/clips/$STAMP"
mkdir -p "$OUT"
# disk: keep frames only for the newest clip; older clips that have their video lose their PNG frames (approved 11 Dec 2026)
for c in "$HOME/Games/LumenCity/clips"/*/; do
  c="${c%/}"; [ "$c" = "$OUT" ] && continue
  [ -d "$c/f" ] && ls "$c"/*.mp4 >/dev/null 2>&1 && rm -rf -- "$c/f"
done
. "$HOME/Games/LumenNYC/envsess.sh"
exec > "$OUT/runner.log" 2>&1
for p in $(pgrep -f "Binaries/Linux/UnrealEditor $P"); do kill "$p"; done
for i in $(seq 1 60); do pgrep -f "Binaries/Linux/UnrealEditor $P" >/dev/null || break; sleep 1; done
for p in $(pgrep -f "Binaries/Linux/UnrealEditor $P"); do kill -9 "$p"; done
echo "editor closed $(date +%T)"
rm -rf "$P/Saved/Screenshots/Linux" "$P/Saved/Screenshots/LinuxEditor"
date +%s > "$OUT/start"
$MEMCAP "$UE" "$P/LumenCityUE.uproject" -game -ResX=1280 -ResY=720 -windowed -nofade ${CLIPMODE:--cliptest} -benchmark -fps=30 -ExecCmds="t.MaxFPS 0,r.ScreenPercentage 85,sg.ShadowQuality 2,sg.GlobalIlluminationQuality 2,sg.ReflectionQuality 2,r.Streaming.PoolSize 1500" > "$OUT/game_stdout.log" 2>&1 &
GP=$!
for i in $(seq 1 600); do kill -0 $GP 2>/dev/null || break; sleep 1; done
kill $GP 2>/dev/null; sleep 2; kill -9 $GP 2>/dev/null
echo "game done $(date +%T) after $(( $(date +%s) - $(cat $OUT/start) )) s"
cp "$P/Saved/Logs/LumenCityUE.log" "$OUT/game.log"
mkdir -p "$OUT/f"
find "$P/Saved/Screenshots" -iname "*screenshot*.png" -newer "$OUT/start" | sort > "$OUT/list.txt"
i=0; while IFS= read -r f; do mv "$f" "$OUT/f/$(printf %05d $i).png"; i=$((i+1)); done < "$OUT/list.txt"
echo "frames $i"
ffmpeg -loglevel error -y -framerate 30 -i "$OUT/f/%05d.png" -c:v libx264 -crf 18 -pix_fmt yuv420p "$OUT/clip.mp4"
ls -la "$OUT/clip.mp4"
echo "$OUT" > "$HOME/Games/LumenCity/clips/latest"
"$HOME/Games/LumenNYC/ue_open.sh"
echo "CLIP DONE $(date +%T)"
