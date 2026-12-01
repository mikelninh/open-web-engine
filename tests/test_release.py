import pytest, httpx
from owe.engine import Store, Task, Action, run_task, llm_action
from owe.jobs import JobStore, QueueFull
from benchmarks.transfer_suite import FAMILIES, VariantBrowser, task, planner
from fastapi.testclient import TestClient
from owe import api

def test_transfer_and_repair(tmp_path):
    f=FAMILIES[0];s=Store(tmp_path/'s.db')
    for n,broken,mode,calls in [(0,False,'adaptive',2),(1,False,'transfer',0),(2,True,'adaptive',2)]:
        r=run_task(task(f,n),s,planner=planner,browser_factory=lambda url:VariantBrowser(url,f,n,broken))
        assert (r['status'],r.get('mode'),r['model_calls'])==('succeeded',mode,calls),r
        assert r['data']['value']==str(n*17+3)

def test_job_restart(tmp_path):
    p=tmp_path/'j.db';s=JobStore(p);a=s.create(limit=1)
    with pytest.raises(QueueFull):s.create(limit=1)
    s.start(a);s.event(a,{'type':'action'});s.finish(a,{'status':'succeeded','data':{'value':'a'}})
    b=s.create();s.start(b);s=JobStore(p)
    assert s.get(a)['result']['data']=={'value':'a'} and s.get(a)['events']==[{'type':'action'}]
    assert s.get(b)['status']=='failed'

def test_auth_and_schema(monkeypatch):
    monkeypatch.setenv('OWE_API_KEY','test-only-secret')
    with TestClient(api.app) as c:
        assert c.get('/v1/skills').status_code==401
        headers={'Authorization':'Bearer test-only-secret'}
        assert c.get('/v1/skills',headers=headers).status_code==200
        assert c.get('/v1/skills',headers=headers|{'Origin':'https://evil.invalid'}).status_code==403
        t=task(FAMILIES[0],0).model_dump(by_alias=True);t['contract']['schema']={'$ref':'http://169.254.169.254/'}
        assert c.post('/v1/agent/runs',json=t,headers=headers).status_code==422

def test_llm_protocol(monkeypatch):
    monkeypatch.setenv('OWE_LLM_URL','http://model.invalid/v1');monkeypatch.setenv('OWE_LLM_MODEL','mock')
    def post(url,**kw):
        assert url.endswith('/chat/completions');assert 'expected' not in __import__('json').loads(kw['json']['messages'][1]['content'])['contract'];return httpx.Response(200,json={'choices':[{'message':{'content':'{"op":"click","selector":"#nav0"}'}}]},request=httpx.Request('POST',url))
    monkeypatch.setattr('owe.engine.httpx.post',post)
    assert llm_action(task(FAMILIES[0],0),{'text':'page'},[]).selector=='#nav0'

def test_explore_evidence(tmp_path):
    from owe.explore import ExploreTask, Decision, explore
    f=FAMILIES[0];t=ExploreTask(url='https://fixture.invalid/',goal='What is the available book record?')
    def choose(t,obs,history):
        if len(history)==0:return Decision(action=Action(op='click',selector='#nav0'))
        if len(history)==1:return Decision(action=Action(op='click',selector='#action0'))
        return Decision(answer='books-0: 3',evidence=['books-0','3'])
    r=explore(t,planner=choose,browser_factory=lambda url:VariantBrowser(url,f,0));assert r['status']=='evidence_matched' and r['planner_calls']==3
    r=explore(t,planner=lambda *a:Decision(answer='fake',evidence=['not observed']),browser_factory=lambda url:VariantBrowser(url,f,0));assert r['status']=='failed'
