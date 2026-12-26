#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate the source-only package with an explicitly supplied local catalog."""
import argparse,json,pathlib,re
p=argparse.ArgumentParser();p.add_argument("--catalog",required=True);a=p.parse_args()
root=pathlib.Path(__file__).resolve().parents[1]
ix=json.loads(pathlib.Path(a.catalog).read_text(encoding="utf8"))
if ix["asset_count"]!=len(ix["assets"]) or len(ix["assets"])!=len(set(x["id"] for x in ix["assets"])): raise SystemExit("inconsistent catalog")
if not re.fullmatch("[0-9a-f]{40}",ix["revision"]): raise SystemExit("invalid revision")
for name in ["SKILL.md","references/engines.md","scripts/asset_manager.py","scripts/usd_extract.py","scripts/blender_prop.py","scripts/godot_scene.py"]:
 if not (root/name).is_file(): raise SystemExit("missing source file: "+name)
print("catalog and package validation PASS",ix["asset_count"],ix["revision"])
