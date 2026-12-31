#!/bin/bash
# startclone.sh: start the test copy (build/main/rehearsal) the way its launcher does. Run in the background; then ready.ps1.
# Two layouts: LMB 0.9 (converted larp.exe in the main folder) and LMB 0.8 (bin/larp.exe). RT=stock: LMB's own runtime instead of ours.
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -W)"; C="$R/build/main/rehearsal"; W=$(cygpath -w "$C")
export LARP_DATA_DIR="$W\\data" MIMALLOC_ALLOW_LARGE_OS_PAGES=1 LARP_SKIP_NV_PROFILE_PROMPT=1 LARP_FRAME_CAP="${LARP_FRAME_CAP:-off}" LARP_NO_SPAWN_SPOT_HOOK=1 LARP_TTAS_SPINFIX=0
if [ -f "$C/larp.exe" ]; then
  cd "$C"; export LARP_CONFIG="$W\\lmb.toml" LARP_CACHE_DIR="$W\\cache" LARP_GAME_DIR="${GAMEDIR:-$W\\build\\main\\game-view}" LARP_PROGRESS_FILE="$W\\logs\\prewarm-progress.json"
  export LARP_STREAMLINE_DIR="$W\\bin\\streamline" LARP_FSR_PATH="$W\\bin\\fsr" LARP_XESS_PATH="$W\\bin\\xess" LARP_DLSS_PATH="$W\\bin\\streamline" LARP_PC_DSTORAGE=1 LARP_SHADER_PACK_ONLY=0
  [ "$RT" = stock ] || export LARP_RUNTIME_DLL="$W\\bin\\car-bodies\\larp_runtime.dll"
  exec ./larp.exe > "$C/logs/play.txt" 2>&1
fi
cd "$C/bin"; export LARP_CACHE_DIR="$(cygpath -w "$R/appdata/Local/VehicleForge/Runners/d910df46d24086cfab5717e4/session/cache")"
exec ./larp.exe run "${RCB_GAME:?set RCB_GAME to your game folder}\\game_scarlett_master.exe" --execute --console series-x --config "$W\\lmb.toml" --progress-file "$W\\logs\\prewarm-progress.json" -- > "$C/logs/play.txt" 2>&1
