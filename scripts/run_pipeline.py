#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the bounded, authorized static-prop pipeline end-to-end. No global install."""
import argparse,json,os,pathlib,shutil,subprocess,sys,hashlib
from asset_manager import index,search,fetch,atomic_json,digest
p=argparse.ArgumentParser();p.add_argument('query');p.add_argument('--index',default='catalog.json');p.add_argument('--cache',default='cache');p.add_argument('--out',required=True);p.add_argument('--asset');p.add_argument('--download',action='store_true');p.add_argument('--refresh-index',action='store_true');p.add_argument('--max-mib',type=int,default=64);p.add_argument('--texture-size',type=int,default=1024);p.add_argument('--blender',default='blender');p.add_argument('--godot',default='godot');p.add_argument('--no-godot',action='store_true');a=p.parse_args();base=pathlib.Path(__file__).resolve().parent; ix_path=pathlib.Path(a.index).resolve();cache=pathlib.Path(a.cache).resolve();out=pathlib.Path(a.out).resolve();
if out.exists():raise SystemExit('new output directory required; source/cache remains unchanged')
if a.refresh_index: ix=index(ix_path)
elif not ix_path.exists(): raise SystemExit('catalog missing; explicitly run asset_manager.py index or pass --refresh-index')
else: ix=json.loads(ix_path.read_text())
hits=search(ix,a.query,8);asset=a.asset or (hits[0]['id'] if hits else None)
if not asset:raise SystemExit('no relevant asset')
if not a.download:print(json.dumps({'query':a.query,'selected':asset,'candidates':hits,'action':'preview only; explicit --download for asset acquisition'},ensure_ascii=False,indent=2));raise SystemExit(0)
if not (0<a.max_mib<=128): raise SystemExit('asset cap must be 1–128 MiB')
if not (128<=a.texture_size<=2048): raise SystemExit('texture size must be 128–2048')
out.mkdir(parents=True);r=fetch(ix,asset,cache,a.max_mib*1024*1024);src=cache/ix['revision']/asset;atomic_json(out/'fetch_receipt.json',r)
for name in ['com.nvidia.simready.packaging.json','.metadata/LICENSE.txt','.metadata/com.nvidia.simready.packaging.bom.json','.metadata/com.nvidia.simready.root_usds.json']:
 dest=out/'source_evidence'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src/name,dest)
args=[sys.executable,str(base/'usd_extract.py'),str(src),str(out/'geometry.json')]
def run(cmd,log,timeout=240,env=None):
 with (out/log).open('w',encoding='utf8') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout,env=env)
run(args,'extract.log');run([a.blender,'-b','-noaudio','--factory-startup','-t','4','--python-exit-code','1','--python',str(base/'blender_prop.py'),'--',str(out/'geometry.json'),str(out/'converted'),str(a.texture_size)],'blender.log');conv=json.loads((out/'converted/CONVERSION_RECEIPT.json').read_text());
assert (out/'converted/scene-review.png').stat().st_size>1000 and (out/'converted/asset.glb').stat().st_size>1000
credits=f"Source: NVIDIA Corporation / NVIDIA SimReady Assets / {asset}\n{r['source_url']}\nCC BY 4.0 https://creativecommons.org/licenses/by/4.0/\nPackage: {r['package_id']}\nChanges: OpenUSD static mesh extraction, translation-only grounding, PBR map conversion/resizing, GLB export, game AABB proxy. Original SHA-256 per FETCH_RECEIPT. No endorsement.\n";(out/'ATTRIBUTION.txt').write_text(credits,encoding='utf8');shutil.copyfile(out/'ATTRIBUTION.txt',out/'converted/ATTRIBUTION.txt');shutil.copyfile(out/'source_evidence/.metadata/LICENSE.txt',out/'converted/LICENSE.txt')
result={'query':a.query,'asset':asset,'searched_candidates':hits,'catalog_revision':ix['revision'],'source_downloads':r['downloaded_count'],'deduplicated_or_cached':r['cached_or_dedup_count'],'bom_verified':r['bom_verified_files'],'dimensions_m':conv['source_dimensions_m'],'triangles':conv['triangles'],'glb_sha256':digest(out/'converted/asset.glb'),'glb_bytes':(out/'converted/asset.glb').stat().st_size,'render_sha256':digest(out/'converted/scene-review.png'),'blender_render':'PASS','godot_headless':'NOT_RUN','unverified':['actual GPU Godot view','other engine imports','game-specific hand interaction','frame performance','LOD reduction']}
if not a.no_godot:
 project=out/'godot-prop';run([sys.executable,str(base/'godot_scene.py'),str(out/'converted'),str(project)],'godot-generate.log');shutil.copyfile(out/'source_evidence/.metadata/LICENSE.txt',project/'LICENSE.txt');env=os.environ.copy()
 for key,leaf in [('XDG_DATA_HOME','data'),('XDG_CONFIG_HOME','config'),('XDG_CACHE_HOME','cache')]:
  path=out/'xdg'/leaf;path.mkdir(parents=True);env[key]=str(path)
 run([a.godot,'--headless','--path',str(project),'--editor','--import','--quit'],'godot-import.log',60,env);run([a.godot,'--headless','--path',str(project),'--','--qa'],'godot-qa.log',30,env);line=next(x for x in (out/'godot-qa.log').read_text().splitlines() if x.startswith('SIMREADY_QA '));qa=json.loads(line.split(' ',1)[1]);assert all(qa['tests'].values());result['godot_headless']='PASS';result['godot_results']=qa
atomic_json(out/'PIPELINE_RECEIPT.json',result);print(json.dumps(result,ensure_ascii=False,indent=2))
