# SPDX-License-Identifier: GPL-3.0-or-later
import bpy,sys,pathlib,json,math
from mathutils import Vector

a=sys.argv[sys.argv.index('--')+1:];assert len(a)==3,'geometry.json output-directory texture-size'; d=json.loads(pathlib.Path(a[0]).read_text());out=pathlib.Path(a[1]).resolve();out.mkdir(parents=True,exist_ok=True);size=int(a[2]);assert 128<=size<=2048
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1
if len(d['materials'])!=1 or any(len(x)>1 for x in d['textures'].values()):raise RuntimeError('Multi-material/texture variants require material mapping review')
mat=bpy.data.materials.new('CCBY_NVIDIA_'+d['asset']);mat.use_nodes=True;n=mat.node_tree.nodes;links=mat.node_tree.links;bs=n.get('Principled BSDF');bs.inputs['Roughness'].default_value=.5
texture_report=[]
for channel,paths in d['textures'].items():
 if channel not in ('alb','nor','orm','rou','met'): continue
 if channel=='rou' and 'orm' in d['textures']:continue
 if channel=='met' and 'orm' in d['textures']:continue
 img=bpy.data.images.load(paths[0],check_existing=False);orig=list(img.size);img.colorspace_settings.name='sRGB' if channel=='alb' else 'Non-Color';
 if max(orig)>size:
  scale=size/max(orig);img.scale(max(1,round(orig[0]*scale)),max(1,round(orig[1]*scale)))
 texture_report.append({'channel':channel,'source_pixels':orig,'export_pixels':list(img.size)});img.filepath_raw=str(out/(channel+'.png'));img.file_format='PNG';img.save();img.pack()
 tex=n.new('ShaderNodeTexImage');tex.image=img;tex.label=channel;tex.location=(-800,-200*len(texture_report));
 if channel=='alb':links.new(tex.outputs['Color'],bs.inputs['Base Color'])
 elif channel=='nor':
  normal=n.new('ShaderNodeNormalMap');links.new(tex.outputs['Color'],normal.inputs['Color']);links.new(normal.outputs['Normal'],bs.inputs['Normal'])
 elif channel=='orm':
  sep=n.new('ShaderNodeSeparateColor');links.new(tex.outputs['Color'],sep.inputs['Color']);links.new(sep.outputs['Green'],bs.inputs['Roughness']);links.new(sep.outputs['Blue'],bs.inputs['Metallic'])
 elif channel=='rou':links.new(tex.outputs['Color'],bs.inputs['Roughness'])
 elif channel=='met':links.new(tex.outputs['Color'],bs.inputs['Metallic'])
if not {'alb','nor','orm'}.issubset({x['channel'] for x in texture_report}): print('WARN: inspect texture channel mapping')
# Normalize only translation, retain exact metric scale and orientation.
lo=d['bounds_min'];hi=d['bounds_max'];center=[(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,lo[2]];objs=[];triangles_before=0
for i,v in enumerate(d['meshes']):
 mesh=bpy.data.meshes.new(d['asset']+f'_{i}');mesh.from_pydata([[p[j]-center[j] for j in range(3)] for p in v['points']],[],v['faces']);mesh.update();obj=bpy.data.objects.new(mesh.name,mesh);scene.collection.objects.link(obj);objs.append(obj);mesh.materials.append(mat)
 uv=mesh.uv_layers.new(name='UVMap');assert len(uv.data)==len(v['uv']);
 for j,value in enumerate(v['uv']):uv.data[j].uv=value
 for poly in mesh.polygons:poly.use_smooth=True
 mesh.calc_loop_triangles();triangles_before+=len(mesh.loop_triangles)
 obj['source_asset_id']=d['asset'];obj['source_license']=d['license'];obj['source_url']=d['source_url'];obj['source_revision']=d['revision'];obj['source_physics_json']=json.dumps(d['physics'],ensure_ascii=False)
# Export verified geometry at full mesh fidelity. Optional mesh reduction is separate review.
bpy.ops.object.select_all(action='DESELECT')
for obj in objs:obj.select_set(True)
bpy.context.view_layer.objects.active=objs[0]
bpy.ops.export_scene.gltf(filepath=str(out/'asset.glb'),export_format='GLB',use_selection=True,export_extras=True)
# Blender review scene: actual imported source asset, simple original tabletop/stand fixtures.
def cube(name,xyz,dim,color):
 bpy.ops.mesh.primitive_cube_add(size=1,location=xyz);o=bpy.context.object;o.name=name;o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);m=bpy.data.materials.new(name+' material');m.diffuse_color=(*color,1);o.data.materials.append(m);return o
h=d['dimensions_m'][2];table=cube('QA tabletop — original fixture',(0,0,-.025),(.42,.36,.05),(.17,.095,.055));table['source']='original QA fixture, not NVIDIA';
# Blender physical collision proxy: annotated but not rendered; Godot creates its own box.
proxy=cube('COLLISION_PROXY',(0,0,h/2),tuple(d['dimensions_m']),(.0,.0,.0));proxy.display_type='WIRE';proxy.hide_render=True;proxy['collision_kind']='AABB proxy; not USD SDF fidelity';proxy.hide_set(True)
def track(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(.25,-.29,.23));cam=bpy.context.object;track(cam,(0,0,h*.45));cam.data.type='ORTHO';cam.data.ortho_scale=.26;scene.camera=cam
for name,loc,power,col,sz in [('Key',(.12,-.18,.24),18,(1,.82,.65),.2),('Fill',(-.14,.08,.17),12,(.65,.8,1),.15)]:
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=name;o.data.energy=power;o.data.color=col;o.data.shape='DISK';o.data.size=sz;track(o,(0,0,h/2))
world=bpy.data.worlds.new('QA World');scene.world=world;world.use_nodes=True;world.node_tree.nodes['Background'].inputs[0].default_value=(.065,.065,.065,1);world.node_tree.nodes['Background'].inputs[1].default_value=.5
scene.render.engine='CYCLES';scene.cycles.samples=16;scene.cycles.use_denoising=False;scene.render.resolution_x=760;scene.render.resolution_y=560;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.filepath=str(out/'scene-review.png');bpy.ops.wm.save_as_mainfile(filepath=str(out/'scene-review.blend'));bpy.ops.render.render(write_still=True)
ret={'asset':d['asset'],'source_url':d['source_url'],'revision':d['revision'],'license':d['license'],'source_dimensions_m':d['dimensions_m'],'source_mesh_count':len(objs),'triangles':triangles_before,'textures':texture_report,'physics':d['physics'],'collision_proxy':'axis-aligned box, dimensions from source, no SDF parity claim','render':'actual Blender Cycles scene','blender_version':bpy.app.version_string,'limitations':d['limitations']+['No mesh decimation; optional later LOD review.','AO red channel not recreated; preserved texture.','Material color space verified via texture mapping, source MDL not executed.']}
(out/'CONVERSION_RECEIPT.json').write_text(json.dumps(ret,ensure_ascii=False,indent=2),encoding='utf8');print('CONVERTED',json.dumps(ret,ensure_ascii=False))
