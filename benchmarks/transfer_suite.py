"""50 real Chromium synthetic variants: 5 seeds, 45 held-out DOMs; no network or LLM."""
import argparse, concurrent.futures, json, os, tempfile, time, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from owe.engine import Browser, Task, Store, Action, run_task
FAMILIES=[('books','Browse books','Show availability'),('train','Browse departures','Show platform'),('museum','Browse tickets','Show admission'),('weather','Browse cities','Show forecast'),('library','Browse records','Show location')]
class VariantBrowser(Browser):
    def __init__(self,url,family,n,broken=False):self.url=url;self.family=family;self.n=n;self.broken=broken
    def __enter__(self):
        self.p=sync_playwright().start()
        try:
            self.browser=self.p.chromium.launch(executable_path=os.getenv('OWE_CHROMIUM') or None,headless=True)
            self.ctx=self.browser.new_context(service_workers='block',accept_downloads=False);self.ctx.route('**/*',lambda r:r.abort());self.ctx.route_web_socket('**/*',lambda w:w.close())
            self.page=self.ctx.new_page();self.page.set_default_timeout(1200)
            name,a,b=self.family; n=self.n; a=a+' revised' if self.broken else a
            self.page.set_content(f'''<html><title>{name} {n}</title><body><button type="button" id="d{n}">Other</button><button type="button" id="nav{n}" onclick="document.querySelector('#stage').hidden=false;this.hidden=true">{a}</button><div id="stage" hidden><button type="button" id="action{n}" onclick="document.querySelector('article').hidden=false">{b}</button></div><article hidden><h2 id="proof{n}">Result verified</h2><p id="item{n}">{name}-{n}</p><p id="value{n}">{n*17+3}</p></article></body></html>''')
            return self
        except BaseException:self.p.stop();raise
    def step(self,a):
        if a.op=='semantic_click':self.semantic_locator(a.value).click(timeout=1200)
        elif a.op=='click':
            loc=self.page.locator(a.selector).first
            if not loc.evaluate("e=>e.matches('button[type=button]')"):raise ValueError('unsafe button')
            loc.click(timeout=1200)
        else:raise ValueError('offline button-only fixture')
    def snapshot(self):
        s=super().snapshot();s['elements']=self.page.locator('button:visible').evaluate_all("els=>els.map(e=>({tag:e.tagName,id:e.id,text:e.innerText}))");return s

def task(f,n):
    name,a,b=f
    return Task.model_validate({'url':f'https://{name}-{n}.invalid/','goal':a+' then '+b,'transfer_family':name,'contract':{'selector':f'#proof{n}','contains':'Result verified','fields':{'item':f'#item{n}','value':f'#value{n}'},'expected':{'item':f'{name}-{n}','value':str(n*17+3)}},'max_steps':4})
def planner(t,s,trace):
    options=[e for e in s['elements'] if e['text'] and e['text']!='Other' and '#'+e['id'] not in {a['selector'] for a in trace}]
    if not options:raise ValueError('no eligible control')
    return Action(op='click',selector='#'+options[0]['id'])

def run(workers=2,baseline=False):
    lock=threading.Lock();active=0;peak=0
    def family(f,path):
        nonlocal active,peak
        s=Store(path);rows=[]
        for n in range(10):
            with lock:active+=1;peak=max(peak,active)
            try:
                t=task(f,n)
                if baseline:t.use_skill=False;t.learn=False
                r=run_task(t,s,planner=planner,browser_factory=lambda url:VariantBrowser(url,f,n))
            finally:
                with lock:active-=1
            rows.append({'family':f[0],'variant':n,'status':r['status'],'mode':r.get('mode'),'planner_calls':r['model_calls'],'seconds':r['seconds'],'result':r.get('data'),'events':r['events']})
        return rows
    start=time.monotonic()
    with tempfile.TemporaryDirectory() as d,concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures=[pool.submit(family,f,Path(d)/(f[0]+'.db')) for f in FAMILIES];rows=[r for future in futures for r in future.result()]
    return {'suite':'50 real Chromium synthetic variants; 5 seed cases, 45 held-out variants; deterministic planner; not public web or LLM','baseline':baseline,'workers':workers,'peak_overlapping_tasks':peak,'wall_seconds':round(time.monotonic()-start,3),'rows':rows}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--workers',type=int,default=2);p.add_argument('--output');p.add_argument('--baseline',action='store_true');p.add_argument('--require-pass',action='store_true');a=p.parse_args();result=run(a.workers,a.baseline);raw=json.dumps(result,indent=2)
    if a.output:Path(a.output).write_text(raw)
    print(json.dumps({k:v for k,v in result.items() if k!='rows'}|{'passed':sum(r['status']=='succeeded' for r in result['rows']),'transfer':sum(r['mode']=='transfer' for r in result['rows']),'planner_calls':sum(r['planner_calls'] for r in result['rows'])}))

    if a.require_pass and not all(r['status']=='succeeded' for r in result['rows']):raise SystemExit(1)
