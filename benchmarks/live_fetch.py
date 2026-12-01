"""Matched public-site fetch smoke benchmark. TinyFish optional, free Fetch API only."""
import argparse, json, os, time
import httpx
from owe.engine import origin, Browser
from owe.static_fetch import fetch_static
CASES=[('https://example.com/','Example Domain'),('https://books.toscrape.com/','51.77'),('https://quotes.toscrape.com/','Albert Einstein')]
def check(data,expected):return expected.casefold() in (' '.join(str(data.get(k,'')) for k in ('title','text'))).casefold()
def run(tinyfish=False):
    os.environ['OWE_ALLOWED_ORIGINS']=','.join(origin(u) for u,_ in CASES)
    results=[]
    def rendered(url):
        with Browser(url) as b:return b.snapshot()
    def competitor(url):
        r=httpx.post(os.environ['TINYFISH_FETCH_URL'],headers={'X-API-Key':os.environ['TINYFISH_API_KEY']},json={'urls':[url],'format':'markdown','ttl':0},timeout=30);r.raise_for_status();return r.json()['results'][0]
    for url,expected in CASES:
        for name,fn in [('owe_static',fetch_static),('owe_browser',rendered)]+([('tinyfish_fetch',competitor)] if tinyfish else []):
            start=time.monotonic()
            try:
                data=fn(url);row={'status':'pass' if check(data,expected) else 'assertion_failed','title':data.get('title'),'provider_latency_ms':data.get('latency_ms')}
            except Exception as e:row={'status':'error','error':str(e)[:300]}
            results.append({'url':url,'provider':name,'wall_seconds':round(time.monotonic()-start,3),**row})
    return results
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--tinyfish',action='store_true');p.add_argument('--require-pass',action='store_true');a=p.parse_args();rows=run(a.tinyfish);print(json.dumps(rows,indent=2));raise SystemExit(int(a.require_pass and any(r['status']!='pass' for r in rows)))
