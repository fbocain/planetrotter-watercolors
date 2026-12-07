#!/usr/bin/env python3
from __future__ import annotations
import concurrent.futures, hashlib, json, time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

DATA_URL='https://planetrotter.com/data/cities.en.json'
UA='Mozilla/5.0 (compatible; Planetrotter personal gallery archive; permission granted)'
ROOT=Path(__file__).resolve().parent
IMAGES=ROOT/'images'

def get_bytes(url,retries=3):
    for i in range(retries):
        try:
            with urlopen(Request(url,headers={'User-Agent':UA}),timeout=60) as r:return r.read()
        except (HTTPError,URLError,TimeoutError,OSError):
            if i+1==retries: raise
            time.sleep(2*(i+1))

def download(job):
    url,dest=job
    if dest.exists() and dest.stat().st_size>0:return dest.name,True,'existing'
    try:
        data=get_bytes(url)
        if not(data.startswith(b'RIFF') and b'WEBP' in data[:16]):return dest.name,False,'not WebP'
        tmp=dest.with_suffix('.tmp');tmp.write_bytes(data);tmp.replace(dest)
        return dest.name,True,str(len(data))
    except Exception as e:return dest.name,False,str(e)

def make_html(items):
    payload=json.dumps(items,ensure_ascii=False,separators=(',',':'))
    template='''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="Unofficial searchable Planetrotter watercolor gallery, shared with permission."><title>Unofficial Planetrotter Watercolor Gallery</title><style>:root{--bg:#f4f0e8;--card:#fffdf8;--ink:#24332e;--muted:#6d766f;--accent:#a9773a}*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,Segoe UI,sans-serif;background:var(--bg);color:var(--ink)}header{position:sticky;top:0;z-index:2;background:#f4f0e8ee;backdrop-filter:blur(8px);padding:18px max(18px,4vw);border-bottom:1px solid #d9d2c7}h1{margin:0 0 6px;font-family:Georgia,serif;font-size:clamp(24px,4vw,40px)}.intro{margin:0 0 12px;color:var(--muted)}.bar{display:flex;gap:10px;flex-wrap:wrap}input,select{font:inherit;padding:10px 12px;border:1px solid #b9b2a8;border-radius:10px;background:white}input{min-width:min(360px,100%);flex:1}#count{padding:10px;color:var(--muted)}main{padding:22px max(18px,4vw);display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:18px}figure{margin:0;background:var(--card);border:1px solid #ddd5c9;border-radius:14px;overflow:hidden;box-shadow:0 4px 14px #493b2b12}img{width:100%;aspect-ratio:11/6;object-fit:cover;display:block;background:#ddd}figcaption{padding:12px 14px;display:flex;justify-content:space-between;gap:12px}.name{font-weight:700}.cc{color:var(--muted)}a{color:inherit;text-decoration:none}a:hover .name{color:var(--accent)}footer{padding:28px max(18px,4vw);text-align:center;color:var(--muted);border-top:1px solid #d9d2c7;line-height:1.6}footer a{color:var(--accent);text-decoration:underline}</style></head><body><header><h1>Unofficial Planetrotter Watercolor Gallery</h1><p class="intro">Browse __COUNT__ city watercolor illustrations, hosted locally.</p><div class="bar"><input id="q" placeholder="Search city or country code" aria-label="Search"><select id="cc"><option value="">All countries</option></select><span id="count" aria-live="polite"></span></div></header><main id="grid"></main><footer><strong>Unofficial Planetrotter Watercolor Gallery</strong><br>City artwork © Planetrotter. Shared with permission.<br><a href="https://planetrotter.com/" target="_blank" rel="noopener noreferrer">Play Planetrotter</a>.</footer><script>const cities=__DATA__;const q=document.getElementById('q'),cc=document.getElementById('cc'),grid=document.getElementById('grid'),count=document.getElementById('count');[...new Set(cities.map(c=>c.cc))].sort().forEach(x=>cc.add(new Option(x,x)));const esc=s=>s.replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));function render(){const s=q.value.trim().toLowerCase(),k=cc.value,a=cities.filter(c=>(!k||c.cc===k)&&(!s||c.name.toLowerCase().includes(s)||c.cc.toLowerCase().includes(s)||c.id.includes(s)));count.textContent=a.length.toLocaleString()+' images';grid.innerHTML=a.map(c=>`<figure><a href="${c.url}" target="_blank" rel="noopener noreferrer"><img loading="lazy" src="${c.url}" alt="${esc(c.name)}"><figcaption><span class="name">${esc(c.name)}</span><span class="cc">${esc(c.cc)}</span></figcaption></a></figure>`).join('')}q.addEventListener('input',render);cc.addEventListener('change',render);render();</script></body></html>'''
    return template.replace('__DATA__',payload).replace('__COUNT__',f'{len(items):,}')

def main():
    IMAGES.mkdir(exist_ok=True)
    raw=get_bytes(DATA_URL);cities=json.loads(raw.decode('utf-8-sig'));(ROOT/'cities.en.json').write_bytes(raw)
    selected=[c for c in cities if c.get('img_l')]
    jobs=[];items=[]
    for c in selected:
        fn=c['id']+'.webp';jobs.append((f"https://planetrotter.com/city_images/l/{fn}?v={c['img_l']}",IMAGES/fn));items.append({'name':c.get('city_name',{}).get('en',c['id']),'cc':c.get('country_code',''),'id':c['id'],'url':'images/'+fn})
    print(f'{len(jobs)} images; downloading missing files...')
    results=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futures=[]
        for j in jobs:futures.append(ex.submit(download,j));time.sleep(.15)
        for i,f in enumerate(concurrent.futures.as_completed(futures),1):
            r=f.result();results.append(r)
            if i%50==0 or not r[1]:print(i,'/',len(jobs),r)
    failures=[{'file':n,'error':m} for n,ok,m in results if not ok]
    manifest=[]
    for _,p in jobs:
        manifest.append({'file':p.name,'bytes':p.stat().st_size if p.exists() else None,'sha256':hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None})
    (ROOT/'index.html').write_text(make_html(items),encoding='utf-8')
    (ROOT/'image-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    (ROOT/'download-failures.json').write_text(json.dumps(failures,indent=2),encoding='utf-8')
    if failures: raise SystemExit(f'{len(failures)} downloads failed; rerun workflow to retry')
    print(f'Success: {len(jobs)} images available.')
if __name__=='__main__':main()
