#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a stand-alone Godot scene with imported GLB, metric placement, and collider test."""
import argparse,json, pathlib,shutil,math
p=argparse.ArgumentParser(); p.add_argument('converted');p.add_argument('project');a=p.parse_args();src=pathlib.Path(a.converted);dest=pathlib.Path(a.project);dest.mkdir(parents=True,exist_ok=True);d=json.loads((src/'CONVERSION_RECEIPT.json').read_text());shutil.copyfile(src/'asset.glb',dest/'asset.glb');x,y,z=d['source_dimensions_m'];
if not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and v>0 for v in (x,y,z)): raise ValueError('invalid source dimensions')
(dest/'project.godot').write_text('''config_version=5
[application]
config/name="SimReady asset QA"
run/main_scene="res://qa.tscn"
[display]
window/size/viewport_width=960
window/size/viewport_height=640
[rendering]
renderer/rendering_method="gl_compatibility"
renderer/rendering_method.mobile="gl_compatibility"
''');(dest/'qa.tscn').write_text('''[gd_scene load_steps=2 format=3]
[ext_resource type="Script" path="res://qa.gd" id="1"]
[node name="SimReadyQA" type="Node3D"]
script = ExtResource("1")
''');
script='''extends Node3D
const Asset = preload("res://asset.glb")
const DIM = Vector3(%s,%s,%s)
const BASE = 0.8
var qa := false
var prop: Node3D
func cube(n: String, pos: Vector3, dim: Vector3, c: Color) -> MeshInstance3D:
 var obj := MeshInstance3D.new()
 obj.name = n
 var mesh := BoxMesh.new()
 mesh.size = dim
 obj.mesh = mesh
 var mat := StandardMaterial3D.new()
 mat.albedo_color = c
 obj.material_override = mat
 add_child(obj)
 obj.position = pos
 return obj
func meshes(node: Node) -> Array[MeshInstance3D]:
 var result: Array[MeshInstance3D] = []
 if node is MeshInstance3D: result.append(node)
 for child in node.get_children(): result.append_array(meshes(child))
 return result
func _ready() -> void:
 qa = "--qa" in OS.get_cmdline_user_args()
 cube("OriginalTabletopFixture",Vector3(0,BASE-0.025,0),Vector3(.42,.05,.36),Color(.26,.12,.06))
 prop = Asset.instantiate()
 prop.name = "SourceAsset"
 add_child(prop)
 prop.position = Vector3(0,BASE,0)
 var collider := StaticBody3D.new()
 collider.name = "QA_AssetCollider"
 add_child(collider)
 collider.position = Vector3(0,BASE+DIM.y/2,0)
 var shape := CollisionShape3D.new()
 var box := BoxShape3D.new()
 box.size = DIM
 shape.shape = box
 collider.add_child(shape)
 var light := OmniLight3D.new()
 light.light_energy = 0.7
 light.omni_range = 2.0
 add_child(light)
 light.position = Vector3(.2,1.2,-.2)
 var directional := DirectionalLight3D.new()
 directional.light_energy = 0.70
 add_child(directional)
 directional.rotation_degrees = Vector3(-45,-30,0)
 var camera := Camera3D.new()
 camera.projection = Camera3D.PROJECTION_ORTHOGONAL
 camera.size = .27
 add_child(camera)
 camera.position = Vector3(.25,1.03,.28)
 camera.look_at(Vector3(0,BASE+DIM.y*.45,0))
 camera.current = true
 if not qa: return
 await get_tree().physics_frame
 await get_tree().physics_frame
 var list := meshes(prop)
 var b := AABB(); var has_aabb := false; var has_texture := false
 for obj in list:
  var mbox: AABB = obj.global_transform * obj.get_aabb()
  b = b.merge(mbox) if has_aabb else mbox
  has_aabb = true
  for t in range(obj.mesh.get_surface_count()):
   var material = obj.mesh.surface_get_material(t)
   if material is StandardMaterial3D and material.albedo_texture != null:
    has_texture = true
 var query = PhysicsRayQueryParameters3D.create(Vector3(0,BASE+DIM.y+.1,0),Vector3(0,BASE-.02,0))
 var hit := get_world_3d().direct_space_state.intersect_ray(query)
 var dims_ok: bool = has_aabb and abs(b.size.x-DIM.x)<.004 and abs(b.size.y-DIM.y)<.004 and abs(b.size.z-DIM.z)<.004
 var placed: bool = has_aabb and abs(b.position.y-BASE)<.004
 var tests := {"actual_mesh_imported":list.size()>0,"metric_bounds_match":dims_ok,"floor_contact":placed,"texture_imported":has_texture,"collider_ray_hit":not hit.is_empty() and hit.get("collider")==collider}
 print("SIMREADY_QA "+JSON.stringify({"tests":tests,"mesh_count":list.size(),"world_aabb_size":[b.size.x,b.size.y,b.size.z],"world_bottom":b.position.y,"collision_size":[DIM.x,DIM.y,DIM.z],"rendered_gpu":false,"godot":Engine.get_version_info().string}))
 var ok := true
 for value in tests.values(): ok = ok and value
 get_tree().quit(0 if ok else 7)
'''%(x,z,y)
(dest/'qa.gd').write_text(script);(dest/'ATTRIBUTION.txt').write_text(f"Source: NVIDIA SimReady Assets / {d['asset']}\n{d['source_url']}\nRevision: {d['revision']}\nCC BY 4.0 https://creativecommons.org/licenses/by/4.0/\nChanges: USD to mesh/GLB conversion, translation-only grounding, material texture resizing and game AABB collision proxy; tabletop and lights are independent test fixtures.\n")
