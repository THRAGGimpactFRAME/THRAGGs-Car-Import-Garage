#!/bin/bash
# Builds LMB 0.9.1's larp_runtime.dll with the car start (own source copy in build/main091).
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; source tools/env.sh; cd "$P/build/main091/source"
B="$W\\build\\main091"
export VISE_STARTUP_SOURCE="$W\\build\\r1\\vise-source" CARGO_TARGET_DIR="$B\\target" CARGO_BUILD_JOBS=${JOBS:-20}
export LARP_SOURCE_COMMIT=8e9044a022072158ce0f7ff0b7ecd2151727cf10
U=$'\x1f'
export CARGO_ENCODED_RUSTFLAGS="-Ctarget-cpu=x86-64-v3${U}--remap-path-prefix=$B=/build${U}--remap-path-prefix=$USERPROFILE=/build"
cargo build --profile ${PROFILE:-dist} --target x86_64-pc-windows-msvc -p larp --lib ${FEAT:+--features $FEAT} 2>&1
echo "exit $?"
