# source this first (Git Bash): keeps everything Vehicle Forge writes inside the project folder
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -W)"
W="${P//\//\\}"
export LOCALAPPDATA="$W\\appdata\\Local" APPDATA="$W\\appdata\\Roaming" CARGO_HOME="$W\\tools\\cargo-home"
export RUSTUP_HOME="${RUSTUP_HOME:-$USERPROFILE\\.rustup}" PYTHONNOUSERSITE=1 PYTHONUTF8=1 PIP_CONFIG_FILE=nul
# cmake and cargo have to be in PATH; add the folder of your Visual Studio's CMake here if they are not
