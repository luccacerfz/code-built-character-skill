#!/bin/sh
# Rebuild the character from nothing: model -> Rigify rig -> animation + VFX -> measurements ->
# web GLB + FBX -> three.js checks.   ./build.sh            (the example character)
set -e
cd "$(dirname "$0")"
# Blender 4.5 LTS (Rigify and the glTF/FBX exporters ship with it). Point BLENDER at it if it is not found.
# Blender 5 changed the Action API (no Action.fcurves), which the animation baking uses: stay on 4.x until that is ported.
if [ -z "$BLENDER" ]; then
  for c in "$HOME"/Applications/Blender*4.5*.app/Contents/MacOS/Blender /Applications/Blender*4.5*.app/Contents/MacOS/Blender; do
    [ -x "$c" ] && BLENDER="$c" && break
  done
fi
BLENDER="${BLENDER:-$(command -v blender || echo /Applications/Blender.app/Contents/MacOS/Blender)}"
[ $# -eq 0 ] && set -- sprout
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
