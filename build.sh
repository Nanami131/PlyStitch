#!/usr/bin/env bash
# Pass a local git clone with main and pull/3090/head fetched.
set -euo pipefail
repo=$(realpath "$1")
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for target in original koiter;do
  rev=583a11aa0c5ccdb2b9bc2a772b2a6bb52c100519
  flags=""
  if [ "$target" = koiter ]; then
    rev=2182494f6ac5222f10158f51f6797e8ea2388b5a
    flags="-DKOITER"
  fi
  mkdir -p "$tmp/vc/core/util"
  f=volume-cartographer/core
  git -C "$repo" show "$rev:$f/src/InpaintSurface.cpp" > "$tmp/src.cpp"
  git -C "$repo" show "$rev:$f/include/vc/core/util/InpaintSurface.hpp" > "$tmp/vc/core/util/InpaintSurface.hpp"
  g++ -I"$tmp" $flags -O3 -fPIC -std=c++17 -shared ${CXXFLAGS:--I/usr/include/opencv4 -I/usr/include/eigen3} bridge.cpp "$tmp/src.cpp" ${LDFLAGS:--lceres -lglog -lopencv_core -lopencv_imgproc} -o "$target.so"
done
