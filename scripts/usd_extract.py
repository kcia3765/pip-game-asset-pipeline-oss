#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Extract static USD prop geometry into Blender-independent JSON using OpenUSD.
No executable MDL/effects; reject external dependencies & unsupported geometry.
"""
import argparse,json,pathlib,re,math,hashlib
from pxr import Usd,UsdGeom,UsdShade,Gf,Sdf
from security import package_path

def serial(v):
 if v is None: return None
 if isinstance(v,(str,int,float,bool)):return v
 try:return [serial(x) for x in v]
 except TypeError:return str(v)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('folder');ap.add_argument('output');a=ap.parse_args();folder=package_path(pathlib.Path(a.folder).absolute(),'FETCH_RECEIPT.json').parent
 receipt=json.loads(package_path(folder,'FETCH_RECEIPT.json').read_text())
 if receipt.get('repo')!='nvidia/simready-assets' or receipt.get('package_license')!='CC-BY-4.0' or not re.fullmatch(r'[0-9a-f]{40}',receipt.get('revision','')): raise ValueError('unexpected package receipt')
 entries=receipt['files'];verified=set()
 if any(type(x.get('bytes')) is not int or x['bytes']<0 for x in entries) or sum(x['bytes'] for x in entries)>128*1024*1024: raise ValueError('invalid or excessive source package size')
 for item in entries:
  rel=pathlib.PurePosixPath(item['path'])
  if not rel.parts or rel.parts[0]!=receipt['asset']: raise ValueError('wrong package path')
  path=package_path(folder,'/'.join(rel.parts[1:]))
  if path in verified or not path.is_file() or path.stat().st_size!=item['bytes']: raise ValueError('invalid or duplicate receipt path')
  if hashlib.sha256(path.read_bytes()).hexdigest()!=item['sha256']: raise ValueError('source integrity mismatch')
  verified.add(path)
 root=package_path(folder,receipt['root_metadata']['entries'][0])
 if root not in verified: raise ValueError('unverified root')
 # Audit package BOM and license before loading any USD layers.
 meta=package_path(folder,'com.nvidia.simready.packaging.json');bom_file=package_path(folder,'.metadata/com.nvidia.simready.packaging.bom.json');license_file=package_path(folder,'.metadata/LICENSE.txt')
 if not {meta,bom_file,license_file}.issubset(verified): raise ValueError('missing verified rights metadata')
 manifest=json.loads(meta.read_text());expected=next(x['hash']['sha256'] for x in manifest['metadata'] if x['name']==bom_file.name)
 if hashlib.sha256(bom_file.read_bytes()).hexdigest()!=expected or manifest.get('license','').upper()!='CC-BY-4.0' or 'Attribution 4.0 International' not in license_file.read_text(): raise ValueError('license or BOM mismatch')
 for item in json.loads(bom_file.read_text())['items']:
  if any(x in ('.thumbs','.simready','runnables') for x in pathlib.PurePosixPath(item['relative_path']).parts):continue
  f=package_path(folder,item['relative_path'])
  if f not in verified or f.stat().st_size!=item['size'] or hashlib.sha256(f.read_bytes()).hexdigest()!=item['hash']['sha256']:raise ValueError('unverified BOM payload')
 # Layer metadata preflight: individual layer parsing is not a sandbox.
 # Validate composition dependencies, and ASCII asset references, before Stage.Open.
 def dependency(layer_path, asset, *, composition=False):
  if not isinstance(asset,str) or not asset or ':' in asset or '\\' in asset or asset.startswith('/') or '[' in asset or ']' in asset: raise ValueError('external/unsupported USD dependency')
  path=(layer_path.parent/asset).resolve()
  if not path.is_relative_to(folder.resolve()) or path not in verified: raise ValueError('dependency not in verified package')
  if composition and path.suffix.lower() not in ('.usd','.usda','.usdc'):raise ValueError('unsupported composition dependency')
 layer_count=0
 for path in sorted(verified):
  if path.suffix.lower() not in ('.usd','.usda','.usdc'):continue
  if path.suffix.lower()=='.usda':
   for asset in re.findall(r'@([^@\n]+)@',path.read_text(errors='strict')): dependency(path,asset)
  layer=Sdf.Layer.FindOrOpen(str(path))
  if not layer:raise ValueError('cannot parse USD layer')
  for asset in layer.GetCompositionAssetDependencies():dependency(path,asset,composition=True)
  for asset in layer.GetExternalAssetDependencies():dependency(path,asset)
  layer_count+=1
 if not layer_count:raise ValueError('no verified layers')
 stage=Usd.Stage.Open(str(root))
 if not stage or not stage.GetDefaultPrim():raise ValueError('invalid stage')
 scale=UsdGeom.GetStageMetersPerUnit(stage);axis=UsdGeom.GetStageUpAxis(stage);xf=UsdGeom.XformCache();out=[];phys=[];world=[];mats={}
 for layer in stage.GetUsedLayers():
  if not layer.anonymous and layer.realPath and not pathlib.Path(layer.realPath).resolve().is_relative_to(folder):raise ValueError('external layer')
 for prim in stage.Traverse(Usd.TraverseInstanceProxies()):
  attr={x.GetName():serial(x.Get()) for x in prim.GetAttributes() if x.GetName().startswith('physics:') and x.HasAuthoredValueOpinion()}
  if attr:phys.append({'prim':str(prim.GetPath()),'attributes':attr})
  if not prim.IsA(UsdGeom.Mesh):continue
  m=UsdGeom.Mesh(prim); purpose=str(m.ComputePurpose());
  if purpose in ('guide','proxy') or m.ComputeVisibility()=='invisible':continue
  mat,rel=UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial(); mat_id=str(mat.GetPath()) if mat else 'none'
  if mat_id not in mats:
   info=[]
   if mat:
    for shader in Usd.PrimRange(mat.GetPrim()):
     for att in shader.GetAttributes():
      if att.GetTypeName().type.typeName in ('SdfAssetPath','SdfAssetPathArray'):
       val=att.Get();info.append({'name':att.GetName(),'value':str(val)})
   mats[mat_id]=info
  points=[];matrix=xf.GetLocalToWorldTransform(prim)
  for v in m.GetPointsAttr().Get():
   q=matrix.Transform(Gf.Vec3d(*v));x,y,z=(float(k)*scale for k in q);pos=[x,y,z] if axis=='Z' else [x,-z,y];points.append(pos);world.append(pos)
  counts=list(m.GetFaceVertexCountsAttr().Get());inds=list(m.GetFaceVertexIndicesAttr().Get());assert sum(counts)==len(inds);assert all(0<=i<len(points) for i in inds)
  pv=UsdGeom.PrimvarsAPI(prim).GetPrimvar('st');flat=list(pv.ComputeFlattened()) if pv and pv.HasValue() else [];interp=str(pv.GetInterpolation()) if flat else 'none';faces=[];uv=[];offset=0
  for f,n in enumerate(counts):
   seq=inds[offset:offset+n]; coords=[]
   for j,k in enumerate(seq):
    idx={'faceVarying':offset+j,'vertex':k,'varying':k,'uniform':f,'constant':0}.get(interp,-1);coords.append([float(flat[idx][0]),float(flat[idx][1])] if 0<=idx<len(flat) else [0,0])
   if m.GetOrientationAttr().Get()=='leftHanded':seq.reverse();coords.reverse()
   faces.append(seq);uv.extend(coords);offset+=n
  if not world or not faces:raise ValueError('missing geometry')
  out.append({'path':str(prim.GetPath()),'points':points,'faces':faces,'uv':uv,'uv_interpolation':interp,'material':mat_id,'source_normals_count':len(m.GetNormalsAttr().Get() or []),'source_subdivision':str(m.GetSubdivisionSchemeAttr().Get())})
 if not out: raise ValueError('no visual meshes')
 lo=[min(v[i] for v in world) for i in range(3)];hi=[max(v[i] for v in world) for i in range(3)]
 textures={}
 for f in (folder/'simready_usd'/'Textures').glob('*'):
  if f.resolve() in verified and f.is_file() and not f.is_symlink() and f.suffix.lower() in ('.png','.jpg','.jpeg'):
   suffix=f.stem.rsplit('_',1)[-1];textures.setdefault(suffix,[]).append(str(f.resolve()))
 result={'asset':receipt['asset'],'source_repo':receipt['repo'],'source_url':receipt['source_url'],'revision':receipt['revision'],'license':receipt['package_license'],'usd_version':list(Usd.GetVersion()),'units_m':scale,'up_axis':str(axis),'bounds_min':lo,'bounds_max':hi,'dimensions_m':[b-a for a,b in zip(lo,hi)],'mesh_count':len(out),'meshes':out,'materials':mats,'textures':textures,'physics':phys,'preflight_layers':layer_count,'source_layers':[str(pathlib.Path(x.realPath).relative_to(folder)) for x in stage.GetUsedLayers() if not x.anonymous and x.realPath], 'limitations':['Static props only; no skeletal or animation conversion.','Source subdivision and normals recorded; mesh shading recomputed.','MDL is not executed. Map verified texture channels to Principled material; complex multi-material variants need review.','Physics metadata retained; game collision proxy is separate and must be verified.']}
 pathlib.Path(a.output).write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8');print(json.dumps({k:result[k] for k in ('asset','dimensions_m','mesh_count','textures','physics','source_layers')},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
