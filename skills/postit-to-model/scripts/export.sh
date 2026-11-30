#!/bin/sh
# Exports the model in a .blend for a game, in Blender without its UI. See export_model.py.
#   export.sh FILE.blend                            -> <Scene>.glb next to FILE.blend (Unity, Godot, Unreal, three.js...)
#   export.sh FILE.blend --format usdz              -> <Scene>.usdz (iOS Quick Look, RealityKit, SceneKit)
#   export.sh FILE.blend --format swift --out DIR   -> DIR/<Name>Model.swift for a Metal renderer
#   options: --scene NAME --name NAME --out DIR; swift only: --no-ao --no-glow --no-animation
# Set BLENDER to your Blender binary if it isn't in /Applications.
set -e
[ $# -ge 1 ] || { sed -n '2,7p' "$0"; exit 1; }
BLEND=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
shift
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
exec "$BLENDER" -b --factory-startup "$BLEND" --python "$(cd "$(dirname "$0")" && pwd)/export_model.py" -- "$@"
