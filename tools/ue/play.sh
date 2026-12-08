#!/bin/bash
# Play Lumen City on its own (not inside the editor), so the game gets the whole 6 GB graphics card.
P="$HOME/Documents/Unreal Projects/LumenCityUE"
UE="$HOME/UnrealEngine/5.8.4/Engine/Binaries/Linux/UnrealEditor"
if pgrep -f "Binaries/Linux/UnrealEditor $P/LumenCityUE.uproject\$" >/dev/null; then
  kdialog --title "Lumen City" --sorry "Close the Unreal editor first (save your work), then start Lumen City again.\nBoth at once do not fit in the 6 GB graphics card." 2>/dev/null \
    || echo "Close the Unreal editor first, then run this again."
  exit 1
fi
exec "$UE" "$P/LumenCityUE.uproject" -game -ResX=1920 -ResY=1080 -fullscreen
