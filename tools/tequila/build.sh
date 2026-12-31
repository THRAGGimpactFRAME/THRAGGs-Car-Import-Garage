#!/bin/bash
# build.sh [jobs]: the engine of Tequila 1.1.0 with our car start, from src/tequila-1.1.0 (see SETUP.md, "Tequila"). Result: build/tequila-dll/v110/tequila_native.dll. Needs about 4 GB of free memory and 10 minutes
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; cd "$R/src/tequila-1.1.0/native" || exit 1
export CARGO_TARGET_DIR="$(cygpath -w "$R/build/tequila")" CARGO_PROFILE_RELEASE_LTO=fat CARGO_PROFILE_RELEASE_CODEGEN_UNITS=1 CARGO_INCREMENTAL=0 TEQUILA_BUILD_ID=156812b6f3e6-cars RUSTFLAGS='-C target-cpu=x86-64-v3'
cargo +1.98.1 build --locked --release -p tequila-game --lib --target x86_64-pc-windows-msvc -j "${1:-4}" || exit 1
mkdir -p "$R/build/tequila-dll/v110" && cp "$R/build/tequila/x86_64-pc-windows-msvc/release/tequila_native.dll" "$R/build/tequila-dll/v110/" && echo "built: build/tequila-dll/v110/tequila_native.dll"
