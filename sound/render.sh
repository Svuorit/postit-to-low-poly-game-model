#!/bin/sh
# Builds the sound renderer and writes every sound in sound/Sounds.swift to build/sounds/ (see sound/main.swift).
set -e
cd "$(dirname "$0")/.."
mkdir -p build
swiftc -O sound/Synth.swift sound/Sounds.swift sound/main.swift -o build/render-sounds
build/render-sounds "${1:-build/sounds}"
