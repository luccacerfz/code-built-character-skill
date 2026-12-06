#!/bin/sh
# Rebuild the character from nothing: model -> Rigify rig -> animation + VFX -> measurements ->
# web GLB + FBX -> three.js checks.   ./build.sh            (build the Witch Doctor)
set -e
cd "$(dirname "$0")"
# Any Blender from 4.4 on works (Rigify and the glTF/FBX exporters ship with it); tested on 4.5.12 LTS and 5.2.2 LTS.
# Point BLENDER at one to choose. Otherwise: the one on the PATH, then any Blender*.app in /Applications or ~/Applications.
if [ -z "$BLENDER" ]; then
  BLENDER="$(command -v blender || true)"
  for c in /Applications/Blender*.app/Contents/MacOS/Blender "$HOME"/Applications/Blender*.app/Contents/MacOS/Blender; do
    [ -z "$BLENDER" ] && [ -x "$c" ] && BLENDER="$c"
  done
fi
[ -z "$BLENDER" ] && { echo "Blender 4.4 or newer not found: set BLENDER=/path/to/Blender"; exit 1; }
[ $# -eq 0 ] && set -- witchdoctor
Q=""; [ -n "$QUICK" ] && Q="--quick"          # QUICK=1: 256 px textures, coarser probe sampling (a rough pass)
for id in "$@"; do
  mkdir -p "work/$id" web/assets
  echo "== $id"
  "$BLENDER" -b --factory-startup --python-exit-code 1 -P lib/build.py -- "$id" $Q > "work/$id/build.log" 2>&1 || { tail -30 "work/$id/build.log"; exit 1; }
  grep -E "clean|CROSS|round trip|FBX re-imported" "work/$id/build.log"
done
# FAST=1 (or FAST=clip,clip) is the animation pass only: nothing was saved, so there is nothing to verify
[ -n "$FAST" ] && { echo "FAST pass: nothing saved, verifier skipped"; exit 0; }
node tools/verify.mjs "$@"
