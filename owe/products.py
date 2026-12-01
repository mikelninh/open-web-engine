"""Bounded, single-operator read-only product primitives. No automatic external scheduling."""
import hashlib,json,sqlite3,time,uuid
from pathlib import Path
from pydantic import BaseModel,Field
from .static_fetch import fetch_static
class MonitorSpec(BaseModel):
    url:str
    selectors:dict[str,str]=Field(default_factory=dict,max_length=20)
class ResearchSpec(BaseModel):
    urls:list[str]=Field(min_length=1,max_length=8)
    terms:list[str]=Field(min_length=1,max_length=12)
class DatasetSpec(BaseModel):
    urls:list[str]=Field(min_length=1,max_length=8)
    selectors:dict[str,str]=Field(min_length=1,max_length=10)
class MonitorStore:
    def __init__(self,path):
        self.path=str(path);Path(path).parent.mkdir(parents=True,exist_ok=True)
        with self.db() as c:c.execute('CREATE TABLE IF NOT EXISTS monitors(id TEXT PRIMARY KEY, spec TEXT, digest TEXT, observation TEXT, checked REAL)')
    def db(self):return sqlite3.connect(self.path,timeout=10)
    def create(self,spec):
        id=uuid.uuid4().hex
        with self.db() as c:
            if c.execute('SELECT count(*) FROM monitors').fetchone()[0]>=100:raise ValueError('monitor limit reached')
            c.execute('INSERT INTO monitors VALUES(?,?,NULL,NULL,NULL)',(id,spec.model_dump_json()))
        return {'id':id,'status':'created','schedule':'manual or external scheduler'}
    def list(self):
        with self.db() as c:return [{'id':r[0],'spec':json.loads(r[1]),'checked':r[2]} for r in c.execute('SELECT id,spec,checked FROM monitors')]
    def check(self,id,fetcher=fetch_static):
        with self.db() as c:r=c.execute('SELECT spec FROM monitors WHERE id=?',(id,)).fetchone()
        if not r:raise KeyError(id)
        spec=MonitorSpec.model_validate_json(r[0]);f=fetcher(spec.url,spec.selectors)
        obs=f['fields'] if spec.selectors else {'title':f['title'],'text':f['text']}
        raw=json.dumps(obs,sort_keys=True,ensure_ascii=False);digest=hashlib.sha256(raw.encode()).hexdigest()
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT digest,observation FROM monitors WHERE id=?',(id,)).fetchone()
            if not r:raise KeyError(id)
            status='baseline' if r[0] is None else 'unchanged' if r[0]==digest else 'changed'
            c.execute('UPDATE monitors SET digest=?,observation=?,checked=? WHERE id=?',(digest,raw,time.time(),id))
        return {'id':id,'status':status,'digest':digest,'previous':json.loads(r[1]) if r[1] else None,'current':obs,'url':f['url']}
def research(spec,fetcher=fetch_static):
    evidence=[];errors=[]
    for url in spec.urls:
        try:
            f=fetcher(url); body=f['text']; found=[]
            for term in spec.terms:
                i=body.lower().find(term.lower())
                if i>=0:found.append({'term':term,'quote':body[max(0,i-100):i+len(term)+150]})
            evidence.append({'url':f['url'],'title':f['title'],'matches':found})
        except Exception as e:errors.append({'url':url,'error':str(e)[:250]})
    return {'method':'literal term evidence retrieval; not autonomous deep research','sources':evidence,'errors':errors}
def dataset(spec,fetcher=fetch_static):
    rows=[];errors=[]
    for url in spec.urls:
        try:
            f=fetcher(url,spec.selectors);rows.append({'url':f['url'],'fields':f['fields'],'missing':[k for k,v in f['fields'].items() if not v]})
        except Exception as e:errors.append({'url':url,'error':str(e)[:250]})
    return {'method':'one row per explicit URL; CSS extraction, no entity discovery','rows':rows,'errors':errors}
