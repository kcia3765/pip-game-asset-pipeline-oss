# SPDX-License-Identifier: GPL-3.0-or-later
import bpy,pathlib,sys
args=sys.argv[sys.argv.index('--')+1:];assert len(args)==3
blend,lod,out=map(pathlib.Path,args);bpy.ops.wm.open_mainfile(filepath=str(blend.resolve()));original=[o for o in bpy.context.scene.objects if o.type=='MESH' and 'source_asset_id' in o]
assert original
for o in original:bpy.data.objects.remove(o,do_unlink=True)
bpy.ops.import_scene.gltf(filepath=str(lod.resolve()));scene=bpy.context.scene;scene.cycles.use_denoising=False;scene.cycles.samples=16;scene.render.filepath=str(out.resolve());bpy.ops.render.render(write_still=True)
