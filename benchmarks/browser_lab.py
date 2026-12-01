"""Real Chromium, synthetic HTML, zero network. No policy changes or URL navigation."""
import os, re, tempfile, time, json, statistics
from pathlib import Path
from playwright.sync_api import sync_playwright
from owe.engine import Browser, Task, Store, Action, run_task

CASES=[('catalogue','Open product details','Show product','Product details','Ceramic teapot','24 EUR'),('transit','Reveal departure','Show departure','Departure confirmed','Berlin','08:45'),('library','Show book record','Open record','Book record','The Odyssey','Available'),('museum','Reveal admission','Show admission','Admission details','Museum','12 EUR'),('weather','Show forecast','Reveal forecast','Forecast details','Berlin','5 C')]
class LabBrowser(Browser):
    def __init__(self,url,case,changed=False): self.url=url; self.case=case; self.changed=changed
    def __enter__(self):
        self.p=sync_playwright().start(); self.browser=self.p.chromium.launch(executable_path=os.getenv('OWE_CHROMIUM') or None,headless=True)
        self.ctx=self.browser.new_context(service_workers='block',accept_downloads=False);self.ctx.route('**/*',lambda r:r.abort());self.ctx.route_web_socket('**/*',lambda ws:ws.close())
        self.page=self.ctx.new_page(); self.page.set_default_timeout(600)
        _,_,label,proof,name,value=self.case; button='revised' if self.changed else 'reveal'
        self.page.set_content(f'''<html><title>Lab</title><body><button id="wrong" type="button">Other information</button><button id="{button}" type="button" onclick="document.querySelector('section').hidden=false">{label}</button><section hidden><h2 id="proof">{proof}</h2><p id="name">{name}</p><p id="value">{value}</p></section></body></html>''')
        return self
    def step(self,a):
        # Lab explicitly accepts only non-network UI actions on the bundled fixture.
        if a.op!='click': raise ValueError('lab click only')
        loc=self.page.locator(a.selector).first
        if not loc.evaluate("e=>e.matches('button[type=button]')"): raise ValueError('lab button required')
        loc.click(timeout=600)
    def verify(self,c):
        result=super().verify(c);result['evidence']['fixture']=self.case[0];return result

def rule_planner(t,s,trace):
    # Deliberately non-LLM baseline: rank visible button labels by overlap with goal.
    words=lambda x:set(re.findall(r'[a-z]+',x.lower()))-{'show','open','reveal','the','a'}
    tried={a['selector'] for a in trace}
    options=[e for e in s['elements'] if e['tag']=='BUTTON' and e['id'] and '#'+e['id'] not in tried]
    if not options: raise ValueError('no unused button')
    best=max(options,key=lambda e:len(words(t.goal)&words(e['text'] or '')))
    return Action(op='click',selector='#'+best['id'])

def task(case):
    id,goal,label,proof,name,value=case
    return Task.model_validate({'url':'https://fixture.invalid/'+id,'goal':goal,'contract':{'selector':'#proof','contains':proof,'fields':{'name':'#name','value':'#value'},'expected':{'name':name,'value':value}},'max_steps':4})

def run():
    rows=[]
    with tempfile.TemporaryDirectory() as d:
        for case in CASES:
            t=task(case);store=Store(Path(d)/(case[0]+'.db'))
            for phase,changed in [('cold',False),('replay',False),('repair',True),('repaired_replay',True)]:
                r=run_task(t,store,planner=rule_planner,browser_factory=lambda url:LabBrowser(url,case,changed))
                rows.append({'case':case[0],'phase':phase,'status':r['status'],'mode':r.get('mode'),'seconds':r['seconds'],'planner_calls':r['model_calls'],'data':r.get('data'),'events':r['events']})
            assert any(x['event']=='quarantined' for x in store.history())
    return {'suite':'real Chromium offline fixtures; rule planner, not LLM','rows':rows}
if __name__=='__main__': print(json.dumps(run(),indent=2))
