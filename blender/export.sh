#!/bin/sh
# Exports a .blend's model to a Swift file for the viewer, in Blender without its UI. See blender/export_swift.py.
#   blender/export.sh example/lamp/lamp.blend                       -> viewer/Viewer/Models/<Scene>Model.swift
#   blender/export.sh FILE.blend --scene Lamp --name Lamp --out DIR  (also: --no-ao, --rays N, --ao-distance D)
# Set BLENDER to your Blender binary if it isn't in /Applications.
set -e
[ $# -ge 1 ] || { sed -n '2,5p' "$0"; exit 1; }
BLEND=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
shift
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
exec "$BLENDER" -b --factory-startup "$BLEND" --python "$(dirname "$0")/export_swift.py" -- "$@"
