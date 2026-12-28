#!/usr/bin/env bash
# Rebuilds public/models/house.glb from the sources in this folder.
#   blender/model.sh              model only
#   blender/model.sh living unit  model and those preview renders (see house.py)
# Needs Node, Google Chrome and Blender (Flatpak).
set -euo pipefail
cd "$(dirname "$0")/.."

node blender/logos.mjs
for sheet in tfm tf-jax rust python; do
	google-chrome --headless --hide-scrollbars --window-size=420,594 \
		--screenshot="$PWD/blender/notes/$sheet.png" "file://$PWD/blender/notes/notes.html#$sheet" 2>/dev/null
done
flatpak run org.blender.Blender --background --python-exit-code 1 --python "$PWD/blender/house.py" -- "${@:-none}"
mkdir -p public/models
npx --yes @gltf-transform/cli meshopt blender/build/house.glb public/models/house.glb
