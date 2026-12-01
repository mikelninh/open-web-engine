import json, os, time, secrets
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from pydantic import BaseModel, Field
from .engine import Browser, Task, Store, Action, run_task, search
from .static_fetch import fetch_static

from .jobs import JobStore, QueueFull
app=FastAPI(title='Open Web Engine',version='1.0.0-rc.2')
@app.middleware('http')
async def access(request:Request,call_next):
    key=os.getenv('OWE_API_KEY')
    # Local-only unless explicitly authenticated. Reverse proxy must not be used without key.
    if key and request.url.path not in ('/health','/'):
        if not secrets.compare_digest(request.headers.get('authorization',''),'Bearer '+key):
            return JSONResponse({'detail':'unauthorized'},status_code=401)
    if request.method=='POST' and request.headers.get('content-type','').split(';')[0]!='application/json' and request.url.path!='/v1/lab/runs':
        return JSONResponse({'detail':'JSON required'},status_code=415)
    if request.headers.get('origin') and request.headers['origin']!=str(request.base_url).rstrip('/'):
        return JSONResponse({'detail':'cross-origin request blocked'},status_code=403)
    return await call_next(request)
store=Store(os.getenv('OWE_DB','data/skills.sqlite3'))
workers=ThreadPoolExecutor(max_workers=max(1,min(20,int(os.getenv('OWE_WORKERS','2')))))
jobs=JobStore(os.getenv('OWE_JOBS_DB','data/jobs.sqlite3'))
class Fetch(BaseModel):
    url:str
class StaticFetch(Fetch):
    selectors:dict[str,str]=Field(default_factory=dict,max_length=20)
class BrowserRequest(Fetch):
    actions:list[Action]=Field(default_factory=list,max_length=10)

def fail(e): raise HTTPException(400,str(e)[:500])
@app.get('/health')
def health(): return {'status':'ok','version':'1.0.0-rc.2'}
@app.get('/v1/search')
def api_search(q:str=Query(min_length=1,max_length=300),limit:int=Query(10,ge=1,le=30)):
    try: return {'results':search(q,limit)}
    except Exception as e: fail(e)
@app.post('/v1/fetch')
def fetch(req:Fetch):
    try:
        with Browser(req.url) as b: return b.snapshot()
    except Exception as e: fail(e)
@app.post('/v1/fetch/static')
def static(req:StaticFetch):
    try: return fetch_static(req.url,req.selectors)
    except Exception as e: fail(e)
@app.post('/v1/browser/run')
def browser(req:BrowserRequest):
    try:
        with Browser(req.url) as b:
            for a in req.actions:b.step(a)
            return b.snapshot()
    except Exception as e: fail(e)
@app.post('/v1/agent/runs',status_code=202)
def submit(t:Task):
    return enqueue(t)

def enqueue(t, **options):
    try: rid=jobs.create(limit=max(10,min(40,int(os.getenv('OWE_WORKERS','2')))*2))
    except QueueFull: raise HTTPException(429,'queue full')
    def work():
        jobs.start(rid)
        try: result=run_task(t,store,lambda e:jobs.event(rid,e),**options)
        except Exception as e: result={'status':'failed','error':str(e)[:500]}
        jobs.finish(rid,result)
    workers.submit(work); return {'id':rid,'status':'queued'}
@app.post('/v1/lab/runs',status_code=202)
def lab_run(changed:bool=False):
    if os.getenv('OWE_ENABLE_LAB')!='1': raise HTTPException(404,'lab disabled')
    from benchmarks.browser_lab import LabBrowser, CASES, task, rule_planner
    case=CASES[0]
    return enqueue(task(case),planner=rule_planner,browser_factory=lambda url:LabBrowser(url,case,changed))
@app.get('/v1/agent/runs/{rid}')
def get(rid:str):
    job=jobs.get(rid)
    if job is None: raise HTTPException(404,'run not found')
    return job
@app.get('/v1/agent/runs/{rid}/events')
def stream(rid:str):
    get(rid)
    def events():
        i=0
        while True:
            j=get(rid)
            for e in j['events'][i:]: yield 'data: '+json.dumps(e)+'\n\n'
            i=len(j['events'])
            if j['status'] in ('succeeded','failed'):
                yield 'data: '+json.dumps({'type':'complete','status':j['status']})+'\n\n'; return
            time.sleep(.25)
    return StreamingResponse(events(),media_type='text/event-stream')
@app.get('/v1/skills')
def skills(): return {'skills':store.list()}
@app.get('/v1/skills/history')
def history(): return {'events':store.history()}
@app.get('/',response_class=HTMLResponse)
def home(): return Path(__file__).with_name('dashboard.html').read_text()

from .explore import ExploreTask, explore
@app.post('/v1/explore')
def discover(t:ExploreTask):
    # Evidence matching is not semantic verification. No skill is promoted by this route.
    return explore(t)

from .products import MonitorSpec,MonitorStore,ResearchSpec,DatasetSpec,research,dataset
monitors=MonitorStore(os.getenv('OWE_MONITORS_DB','data/monitors.sqlite3'))
@app.get('/v1/monitors')
def list_monitors():return {'monitors':monitors.list()}
@app.post('/v1/monitors',status_code=201)
def create_monitor(spec:MonitorSpec):
    from .engine import check_url
    try:check_url(spec.url);return monitors.create(spec)
    except Exception as e:fail(e)
@app.post('/v1/monitors/{mid}/check')
def check_monitor(mid:str):
    try:return monitors.check(mid)
    except KeyError:raise HTTPException(404,'monitor not found')
    except Exception as e:fail(e)
@app.post('/v1/research')
def research_api(spec:ResearchSpec):return research(spec)
@app.post('/v1/datasets')
def dataset_api(spec:DatasetSpec):return dataset(spec)
@app.get('/v1/agent/runs')
def list_runs():return {'runs':jobs.list()}
@app.get('/v1/capabilities')
def capabilities():
    return {'version':'1.0.0-rc.2','lab':os.getenv('OWE_ENABLE_LAB')=='1','llm_configured':bool(os.getenv('OWE_LLM_URL') and os.getenv('OWE_LLM_MODEL')),'search_configured':bool(os.getenv('OWE_SEARXNG_URL')),'auth_required':bool(os.getenv('OWE_API_KEY')),'mode':'single-operator preview'}
