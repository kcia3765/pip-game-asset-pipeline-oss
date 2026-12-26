# SPDX-License-Identifier: GPL-3.0-or-later
import bpy,json,sys,pathlib
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:];assert len(args)==3,'asset.glb output-directory ratio';src=pathlib.Path(args[0]).resolve();out=pathlib.Path(args[1]).resolve();out.mkdir(parents=True,exist_ok=True);ratio=float(args[2]);assert .05<=ratio<=1
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(src));objs=[x for x in bpy.context.scene.objects if x.type=='MESH'];assert objs
for obj in objs:obj.data.calc_loop_triangles()
before=sum(len(x.data.loop_triangles) for x in objs)
def bounds():
 coords=[obj.matrix_world@Vector(v) for obj in objs for v in obj.bound_box];return [[min(v[i] for v in coords) for i in range(3)],[max(v[i] for v in coords) for i in range(3)]]
original=bounds();bpy.ops.object.select_all(action='DESELECT')
for obj in objs:
 bpy.context.view_layer.objects.active=obj;obj.select_set(True);mod=obj.modifiers.new('candidate LOD','DECIMATE');mod.ratio=ratio;mod.use_collapse_triangulate=True;bpy.ops.object.modifier_apply(modifier=mod.name);obj.data.calc_loop_triangles();assert obj.data.uv_layers;obj.select_set(False)
after=sum(len(x.data.loop_triangles) for x in objs);new=bounds();drift=max(abs(a-b) for x,y in zip(original,new) for a,b in zip(x,y));
if drift>.002: raise RuntimeError(f'LOD bounds deviation {drift}m, reject')
for obj in objs:obj.select_set(True)
bpy.context.view_layer.objects.active=objs[0];bpy.ops.export_scene.gltf(filepath=str(out/'asset-lod.glb'),export_format='GLB',use_selection=True,export_extras=True)
receipt={'source':str(src.name),'source_triangles':before,'candidate_triangles':after,'max_world_bounds_drift_m':drift,'uv_layers_preserved':all(bool(o.data.uv_layers) for o in objs),'ratio':ratio,'visual_acceptance':'HOLD pending same-camera and in-game contact review'};(out/'LOD_RECEIPT.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))
