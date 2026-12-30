#!/bin/bash
# tools/kend.sh <folder with <id>/a.glb> id id ... : converts models, three at a time
cd "$(dirname "$0")/.."; src=$1; shift; B="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"; mkdir -p "$src/log"
one(){ "$B" -b --factory-startup -P tools/kend.py -- "$src/$1/a.glb" "tools/kend/$1.json" "$src/log/$1" > "$src/log/$1.log" 2>&1; [ -f "$src/log/$1.bin" ] && mv "$src/log/$1.bin" "kend/$1.bin"; [ -f "$src/log/$1.png" ] && python -c "import sys;from PIL import Image;Image.MAX_IMAGE_PIXELS=None;Image.open(sys.argv[1]).save(sys.argv[2],quality=88,exact=True)" "$src/log/$1.png" "kend/$1.webp" && rm "$src/log/$1.png"; echo "== $1"; grep -hE "^(CULL|REG|OUT|Trace|  File|[A-Za-z]*Error)" "$src/log/$1.log"; }
n=0; for k in "$@"; do one $k & n=$((n+1)); [ $((n%3)) = 0 ] && wait; done; wait
