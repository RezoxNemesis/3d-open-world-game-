#!/bin/bash
# Measure the installed game at 1080p on the autotest route (walk, drive, fight; 186 s) with GPU pass timings.
# perf_packaged.sh <label> [extra -ExecCmds list]   e.g. perf_packaged.sh high "sg.ResolutionQuality 67,sg.GlobalIlluminationQuality 2"
# Writes ~/Games/LumenCity/perf/<label>/ (FPS chart log + CSV with per-pass GPU stats).
. "$HOME/Games/LumenNYC/envsess.sh"
LABEL=${1:-run}; EXEC=${2:-}
B="$HOME/Games/LumenCity/Build/Linux"
S="$B/LumenCityUE/Saved"
OUT="$HOME/Games/LumenCity/perf/$LABEL"
mkdir -p "$OUT"
rm -rf "$S/Profiling/CSV" "$S/Profiling/FPSChartStats"
cd "$B"
# PERF_WIN: window mode (default -windowed; -fullscreen = how play_installed.sh runs the game)
ARGS=(${PERF_WIN:--windowed} -ResX=1920 -ResY=1080 -autotest -noshots -nofade -csvGpuStats)
# t.FPSChart.OpenFolderOnDump 0: the FPS chart must not open a file-manager window on the owner's desktop
ARGS+=("-ExecCmds=t.FPSChart.OpenFolderOnDump 0${EXEC:+,$EXEC}")
./LumenCityUE.sh "${ARGS[@]}" > "$OUT/stdout.log" 2>&1
cp -r "$S/Profiling/CSV" "$S/Profiling/FPSChartStats" "$OUT/" 2>/dev/null
cp "$S/Logs/LumenCityUE.log" "$OUT/game.log"
f=$(ls "$OUT"/FPSChartStats/*/*.log 2>/dev/null | head -1)
grep -aE "frames collected|Average (GPU|RenderThread|GameThread)|Target 60|hitch count|hitch time" "$f"
grep -a "Scalability" "$OUT/game.log" | head -3 | cut -c1-200
