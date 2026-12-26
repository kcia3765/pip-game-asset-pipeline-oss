# Conversion and game entrypoint

Canonical source: https://huggingface.co/datasets/nvidia/simready-assets (CC BY 4.0 dataset tag; verify package individually). License terms https://creativecommons.org/licenses/by/4.0/. Source assets contain OpenUSD dependencies including geometry, materials, texture files and authored physics metadata. Download only selected packages (the dataset was listed at 506 GB, 3,285 assets). Preserve exact directory relationships and original metadata; skip thumbnails and simulator test runtimes, not referenced payloads. Keep an external cache shared across projects; use different derivative output directories for each game style.

## Testable CLI example

One command: `PYTHONPATH=/path/to/approved/isolated/openusd python scripts/run_pipeline.py "다이너 커피 컵" --download --out qa/new-run --max-mib 64`. A configured environment that already imports `pxr` does not need `PYTHONPATH`. The pipeline uses isolated Godot user data and returns an audit receipt.

```sh
python scripts/asset_manager.py --index catalog.json search '다이너 커피 컵' --limit 5
python scripts/asset_manager.py --index catalog.json --cache cache fetch dishware_mug_coffee_a01 --max-mib 64
# Existing OpenUSD binding or approved isolated usd-core 26.11 (Python 3.12); do not install silently.
python scripts/usd_extract.py cache/REVISION/dishware_mug_coffee_a01 qa/mug_geometry.json
blender -b -noaudio --factory-startup -t 4 --python scripts/blender_prop.py -- qa/mug_geometry.json qa/converted 1024
python scripts/godot_scene.py qa/converted qa/godot-prop
# Actually import and execute a fresh Godot scene:
godot --headless --path qa/godot-prop --editor --import --quit
godot --headless --path qa/godot-prop -- --qa
# Actual visual GPU run (when an appropriate display/GPU exists):
godot --path qa/godot-prop
```

Use `PYTHONPATH` to point to an approved isolated OpenUSD installation when not built in. The bridge supports composed static polygon meshes; uses world transforms and metric scale, Z-up conversion, UV interpolation and single-material maps. It rejects unsupported multiple material and texture variants, validates retained BOM and layer composition dependencies before stage opening, and verifies resolved layers afterward. Native parsing is not a sandbox; process only reviewed, trusted packages in an isolated workspace. It records source normals, subdivision and physics; derives simplified game collision separately. Source MDL is not executed. GLB is a common interchange, not a guarantee that Unity/Three.js-imported shaders/collision match. `asset.glb` is the actual prop; `scene-review.blend` is an editable review scene with an original tabletop fixture, lighting and hidden collision guide.

## Engine-specific work
- Blender: open `scene-review.blend`, inspect original vs converted metric dimensions, material, UVs, visual shape; export .glb/.gltf as appropriate. Blender builds without USD import can use the tested OpenUSD bridge.
- Godot: use the generated QA scene or import GLB into a new candidate; configure StaticBody3D or RigidBody3D and suitable collision shapes according to interaction, not a blind import of simulator metadata. Real display/PBR validation still required if tests run headless. The test box is for coarse static prop collision only.
- Three.js: GLTFLoader with existing renderer if the project already uses it; build matching collider in its actual physics system. Import/visual/physics test is separate (not tested by Godot).
- Unity: use the project's existing glTF import pipeline and existing physics types. If importer not available, export FBX through Blender after verifying axis/unit and preserving external material/texture files. Unity is not installed or verified by this skill test. 
- Other engines: inspect the existing GLB loader, texture support and scale, and bind existing collision and interaction contracts. Actual import/render/physics tests are required.

## Rights and audit
Archive the selected package `FETCH_RECEIPT.json`, `com.nvidia.simready.packaging.json`, `.metadata/LICENSE.txt`, BOM and root inspector. Credits example: `NVIDIA SimReady Assets, dishware_mug_coffee_a01, [specific asset pinned URL], CC BY 4.0; converted from USD to GLB, textures resized to 1024px, origin translated, game AABB collision proxy added.` Do not infer source physics density/mass are realistic for gameplay; decide appropriate game values separately and record. Original geometry, textures, material provenance and hash stay available in the source cache. Retain offsets and any derivative differences.

## Optional lower-poly derivative
Run `blender -b --factory-startup --python scripts/blender_lod.py -- qa/converted/asset.glb qa/lod 0.25` and `blender -b --factory-startup --python scripts/blender_review_lod.py -- qa/converted/scene-review.blend qa/lod/asset-lod.glb qa/lod/lod-review.png`. The model is rejected if AABB drifts over 2mm; inspect UVs and identical-camera appearance, rerun game importer/collider test. AABB match alone is not mesh fidelity. Source is preserved.
