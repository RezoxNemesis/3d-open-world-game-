# Memory cap for anything heavy (editor, game tests, cooking): the command runs in its own systemd scope and is
# killed if it passes 24 GB RAM (+2 GB swap) - the PC (31 GB) stays responsive instead of freezing.
# usage:  . tools/ue/memcap.sh; $MEMCAP command args...
. "$HOME/Games/LumenNYC/envsess.sh" 2>/dev/null
MEMCAP="systemd-run --user --scope --quiet -p MemoryHigh=21G -p MemoryMax=24G -p MemorySwapMax=2G"
