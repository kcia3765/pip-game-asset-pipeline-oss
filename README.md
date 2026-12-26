# PIP Game Asset Pipeline

**Experimental early release.** Original static-prop workflow for locating, verifying and converting selected NVIDIA SimReady assets into Blender and Godot-compatible game content. The package does not ship assets, catalog data, binaries, sample game code, credentials or downloaded dependencies.

## Overview
- Explicit metadata indexing, English/Korean token search, bounded package selection and content-addressed cache.
- Source revision, Git/LFS and package BOM verification; per-package license checks and attribution.
- Trusted-source static USD mesh conversion to GLB with Blender, optional LOD and isolated Godot QA.
- Outputs are candidates, not automatically integrated game assets.

## Existing dependencies
Python 3.12; optional compatible OpenUSD bindings, Blender 4.x, Godot 4.x. No automatic installation. Read [third-party notices](THIRD_PARTY_NOTICES.md).

## Example
Run from the source root. Index creation is a network action. Select only assets you are authorized to retrieve.
```sh
python scripts/asset_manager.py index
python scripts/validate_skill.py --catalog catalog.json
python scripts/asset_manager.py search "coffee mug" --limit 5
python scripts/run_pipeline.py "coffee mug" --out out/preview
# Deliberate asset acquisition and conversion:
python scripts/run_pipeline.py "coffee mug" --download --out out/mug --max-mib 64
```
Preview is offline when the index exists. Conversion is for reviewed, trusted packages only; it is not an untrusted-file sandbox. See [SECURITY.md](SECURITY.md). Use an isolated non-privileged environment, a fresh output directory and a dedicated cache. Confirm source terms and package-level rights before acquisition. No full dataset download.

Run offline boundary tests with `python -m unittest discover -s tests -v`. See [SKILL.md](SKILL.md), [engine workflow](references/engines.md) and [contributing guidance](CONTRIBUTING.md). The original project source is licensed GPL-3.0-or-later; see LICENSE (GPL version 3 text). Third-party assets and dependencies retain their own terms. This early release is intended for reviewed, trusted static-prop packages only. Community adoption and broad asset compatibility have not yet been established.
