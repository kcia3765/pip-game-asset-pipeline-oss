#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pin official NVIDIA SimReady metadata, search, fetch verified selected files; stdlib only."""
import argparse, concurrent.futures as cf, hashlib, json, os, pathlib, re, shutil, time, urllib.request, urllib.parse
from security import open_approved,package_path,cache_lock,staged_file
REPO='nvidia/simready-assets'; HOST='https://huggingface.co'; API=f'{HOST}/api/datasets/{REPO}'; LIMIT=128*1024*1024
SYN={'커피':['coffee','mug','cup'],'머그':['mug','cup'],'컵':['cup','mug'],'다이너':['dishware','kitchenware','grocery','fixture'],'식당':['dishware','kitchenware','grocery','fixture'],'카운터':['counter','fixture'],'후추':['pepper','shaker'],'식료품':['grocery','food'],'오이':['cucumber'],'조명':['lighting','lamp'],'의자':['chair','seat'],'상자':['box','crate'],'공구':['tool','wrench','drill'],'도로':['road','street'],'책':['book'],'침대':['bed','bedding'],'주방':['kitchenware','utensil','dishware'],'apartment':['furniture','decor','bedding'],'diner':['dishware','kitchenware','grocery','fixture'],'coffee':['coffee','mug','cup'],'pepper':['pepper','shaker'],'mug':['mug','cup']}
CATEGORIES={'food':'food','grocery':'food','dishware':'kitchen','kitchenware':'kitchen','utensil':'kitchen','fixture':'interior','furniture':'interior','decor':'interior','lighting':'lighting','bedding':'interior','box':'storage','crate':'storage','storage':'storage','handTool':'tools','powerTool':'tools','equipment':'equipment','interiorPart':'vehicle','drivetrain':'vehicle'}
def atomic_json(p,o):
 p.parent.mkdir(parents=True,exist_ok=True)
 with staged_file(p) as t:
  t.write_text(json.dumps(o,ensure_ascii=False,indent=2),encoding='utf8'); t.replace(p)
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()
def request(url,timeout=60):
 return open_approved(url,timeout)
def get_json(url):
 with request(url) as r: return json.load(r),r.headers.get('Link','')
def listing(path='',revision='main',recursive=False):
 u=f'{API}/tree/{revision}'+('/'+urllib.parse.quote(path,safe='/') if path else '')+'?recursive='+str(recursive).lower()+'&expand=false&limit=1000'; seen=set(); out=[]
 while u:
  if u in seen: raise RuntimeError('pagination cycle')
  
  if not u.startswith(f'{API}/tree/{revision}'): raise ValueError('pagination left pinned tree')
  seen.add(u); rows,link=get_json(u); out.extend(rows); m=re.search(r'<([^>]+)>;\s*rel="next"',link); u=m.group(1) if m else None
 return out
def split(n): return re.sub(r'([a-z0-9])([A-Z])',r'\1 \2',n).replace('_',' ').lower().split()
def index(out):
 d,_=get_json(API); rev=d['sha']; rows=listing(revision=rev); result={'repo':REPO,'revision':rev,'dataset_license':d.get('cardData',{}).get('license'),'asset_count':sum(x['type']=='directory' for x in rows),'assets':[{'id':x['path'],'category':CATEGORIES.get(x['path'].split('_')[0],x['path'].split('_')[0]),'terms':split(x['path']),'tree_oid':x.get('oid')} for x in rows if x['type']=='directory'],'retrieved_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}; atomic_json(out,result); return result
def rank(index,query,count):
 query=query.lower(); words=re.findall(r'[a-z0-9]+|[가-힣]+',query); direct=set(x for x in words if x.isascii()); weighted={x:4.0 for x in direct};
 for term,exp in SYN.items():
  if term.lower() in query:
   for i,w in enumerate(exp): weighted[w]=max(weighted.get(w,0),3-i*.3)
 for a in index['assets']:
  terms=set(a['terms']); score=sum(v for k,v in weighted.items() if k in terms); score+=.25 if a['category'] in direct else 0
  if sum(v for k,v in weighted.items() if k in terms)>0: yield_item=(score,a)
  else: continue
  yield yield_item
def search(ix,q,n=8): return [{'score':round(k,2),**x} for k,x in sorted(rank(ix,q,n),key=lambda a:(-a[0],a[1]['id']))[:n]]
def byte_verify(p,row):
 if not p.exists() or p.stat().st_size!=row['size']: return False
 oid=(row.get('lfs')or{}).get('oid')
 if oid: return digest(p)==oid
 if row.get('oid') and len(row['oid'])==40:
  h=hashlib.sha1(b'blob '+str(row['size']).encode()+b'\0');h.update(p.read_bytes()); return h.hexdigest()==row['oid']
 return False
def path_safe(rel):
 p=pathlib.PurePosixPath(rel)
 return not p.is_absolute() and '..' not in p.parts and bool(p.parts) and '\\' not in rel

def fetch(ix,asset,cache,max_bytes=LIMIT,workers=5):
 rev=ix['revision']
 if not re.fullmatch('[0-9a-f]{40}',rev) or asset not in {x['id'] for x in ix['assets']} or not re.fullmatch('[A-Za-z0-9_-]+',asset): raise ValueError('invalid asset or catalog revision')
 if not 1<=max_bytes<=LIMIT: raise ValueError('asset size cap must be 1 byte to 128 MiB')
 with cache_lock(cache): return _fetch(ix,asset,cache,max_bytes,workers)
def _fetch(ix,asset,cache,max_bytes,workers):
 rev=ix['revision']
 if not re.fullmatch('[0-9a-f]{40}',rev) or asset not in {x['id'] for x in ix['assets']} or not re.fullmatch('[A-Za-z0-9_-]+',asset): raise ValueError('invalid asset or catalog revision')
 if not 1<=max_bytes<=LIMIT: raise ValueError('asset size cap must be 1 byte to 128 MiB')
 folder=package_path(cache,rev+'/'+asset); folder.mkdir(parents=True,exist_ok=True); objects=package_path(cache,'objects');objects.mkdir(parents=True,exist_ok=True)
 rows=[x for x in listing(asset,rev,True) if x['type']=='file']; files=[]
 safe_ext={'.usd','.usda','.usdc','.png','.jpg','.jpeg','.exr','.tif','.tiff','.mdl','.json','.txt'}
 for r in rows:
  rel=r['path']
  if not path_safe(rel) or not rel.startswith(asset+'/'): raise ValueError('invalid dataset path')
  p=pathlib.PurePosixPath(rel);
  if '.thumbs' in p.parts or '.simready' in p.parts or 'runnables' in p.parts: continue
  if p.suffix.lower() not in safe_ext: continue
  if (p.name in {'LICENSE.txt','com.nvidia.simready.packaging.json','com.nvidia.simready.packaging.bom.json','com.nvidia.simready.root_usds.json'} or 'simready_usd' in p.parts): files.append(r)
 by_path={r['path']:r for r in files}
 if len(by_path)!=len(files) or any(type(r.get('size')) is not int or r['size']<0 for r in files): raise ValueError('invalid file listing')
 meta_names=[asset+'/com.nvidia.simready.packaging.json',asset+'/.metadata/LICENSE.txt',asset+'/.metadata/com.nvidia.simready.packaging.bom.json',asset+'/.metadata/com.nvidia.simready.root_usds.json']
 if not all(x in by_path for x in meta_names): raise ValueError('missing official package/license/BOM/root metadata')
 unique={((r.get('lfs') or {}).get('oid') or r.get('oid')):r for r in files};total=sum(r['size'] for r in unique.values());
 materialized=sum(r['size'] for r in files)
 if total>max_bytes or materialized>max_bytes: raise ValueError(f'asset exceeds byte limit: {total} unique; {materialized} materialized')
 def get(r):
  rel=r['path']; target=package_path(cache,rev+'/'+rel); target.parent.mkdir(parents=True,exist_ok=True); key=(r.get('lfs')or{}).get('oid') or r['oid']
  if not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})',key): raise ValueError('invalid content id')
  obj=package_path(objects,key)
  if byte_verify(target,r): return (rel,'cached',digest(target))
  if byte_verify(obj,r):
   with staged_file(target) as temp:
    shutil.copyfile(obj,temp)
    if not byte_verify(temp,r): raise ValueError('cache copy mismatch')
    temp.replace(target)
   return (rel,'dedup',digest(target))
  u=f'{HOST}/datasets/{REPO}/resolve/{rev}/'+urllib.parse.quote(rel,safe='/')
  with staged_file(obj) as tmp:
   with request(u,90) as src,tmp.open('wb') as dest:
    written=0
    for block in iter(lambda:src.read(1024*1024),b''):
     written+=len(block)
     if written>r['size']: raise ValueError('oversized response')
     dest.write(block)
   if not byte_verify(tmp,r): raise ValueError('size/hash mismatch: '+rel)
   tmp.replace(obj)
  with staged_file(target) as temp:
   shutil.copyfile(obj,temp)
   if not byte_verify(temp,r): raise ValueError('cache copy mismatch')
   temp.replace(target)
  return (rel,'downloaded',digest(target))
 results=[get(by_path[x]) for x in meta_names]
 manifest=json.loads((cache/rev/meta_names[0]).read_text()); lic=(cache/rev/meta_names[1]).read_text(errors='replace')
 if manifest.get('license','').upper()!='CC-BY-4.0' or 'Attribution 4.0 International' not in lic: raise ValueError('unverified package license')
 bompath=cache/rev/meta_names[2]; expected=next(x['hash']['sha256'] for x in manifest['metadata'] if x['name']==bompath.name);
 if digest(bompath)!=expected: raise ValueError('packaging BOM hash mismatch')
 bom={asset+'/'+x['relative_path']:x for x in json.loads(bompath.read_text())['items']}
 required={rel for rel in bom if not any(part in ('.thumbs','.simready','runnables') for part in pathlib.PurePosixPath(rel).parts)}
 if not required.issubset(by_path): raise ValueError('retained BOM payload missing from tree')
 if any(rel not in bom for rel in by_path if rel not in meta_names): raise ValueError('unlisted payload')
 for rel in by_path: package_path(cache,rev+'/'+rel)
 pending=[r for r in unique.values() if r['path'] not in meta_names]
 with cf.ThreadPoolExecutor(max_workers=workers) as pool: results.extend(pool.map(get,pending))
 done={x[0] for x in results}; results.extend(get(r) for r in files if r['path'] not in done)
 verified_bom=0
 for rel,status,h in results:
  if rel in bom:
   if bom[rel]['hash']['sha256']!=h or bom[rel]['size']!=by_path[rel]['size']: raise ValueError('BOM file mismatch: '+rel)
   verified_bom+=1
 if verified_bom!=len(required): raise ValueError('incomplete retained BOM verification')
 receipt={'asset':asset,'repo':REPO,'revision':rev,'package_license':manifest['license'],'package_id':manifest.get('package_id'),'source_url':f'{HOST}/datasets/{REPO}/tree/{rev}/{asset}','files':[{'path':p,'status':s,'sha256':h,'bytes':by_path[p]['size']} for p,s,h in results],'unique_bytes':total,'bom_verified_files':verified_bom,'downloaded_count':sum(x[1]=='downloaded' for x in results),'cached_or_dedup_count':sum(x[1]!='downloaded' for x in results),'root_metadata':json.loads((cache/rev/meta_names[3]).read_text())}
 atomic_json(folder/'FETCH_RECEIPT.json',receipt); return receipt

def main():
 p=argparse.ArgumentParser();p.add_argument('--index',default='catalog.json');p.add_argument('--cache',default='cache');sub=p.add_subparsers(dest='cmd',required=True);sub.add_parser('index');s=sub.add_parser('search');s.add_argument('query');s.add_argument('--limit',type=int,default=8);f=sub.add_parser('fetch');f.add_argument('asset');f.add_argument('--max-mib',type=int,default=128);a=sub.add_parser('select');a.add_argument('query');a.add_argument('--limit',type=int,default=1);a.add_argument('--max-mib',type=int,default=128);a.add_argument('--download',action='store_true');args=p.parse_args();path=pathlib.Path(args.index);cache=pathlib.Path(args.cache)
 if hasattr(args,'max_mib') and not 1<=args.max_mib<=128: p.error('--max-mib must be 1–128')
 if hasattr(args,'limit') and not 1<=args.limit<=100: p.error('--limit must be 1–100')
 if args.cmd=='index': d=index(path);print(json.dumps({k:d[k] for k in ('repo','revision','dataset_license','asset_count')}));return
 ix=json.loads(path.read_text());
 if args.cmd=='search': print(json.dumps(search(ix,args.query,args.limit),ensure_ascii=False,indent=2))
 elif args.cmd=='fetch': print(json.dumps(fetch(ix,args.asset,cache,args.max_mib*1024*1024),ensure_ascii=False,indent=2))
 else:
  candidates=search(ix,args.query,args.limit); print(json.dumps(candidates,ensure_ascii=False,indent=2))
  if args.download:
   if not candidates: raise ValueError('no search match')
   if not 1<=args.limit<=4: raise ValueError('limit 1–4 for downloads')
   for item in candidates: print(json.dumps(fetch(ix,item['id'],cache,args.max_mib*1024*1024),ensure_ascii=False,indent=2))
if __name__=='__main__': main()
