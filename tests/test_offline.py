"""Deterministic engine tests. Fake browser is deliberate; real integration tests are separate."""
import pytest
from owe import engine
from owe.engine import Task, Action, Store, run_task

class FixtureBrowser:
    def __init__(self,url):self.url=url;self.stage=0
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def snapshot(self):return {'url':self.url if self.stage==0 else self.url+'catalog','title':'Catalogue' if self.stage else 'Field Notes'}
    def step(self,a):
        if a.selector=='#catalog' and self.stage==0:self.stage=1
        elif a.selector=='#show' and self.stage==1:self.stage=2
        else:raise ValueError('selector missing')
    def verify(self,c):
        if self.stage!=2 or c.contains!='Available now':raise ValueError('contract not met')
        return {'data':{'name':'Ceramic teapot','price':'24 EUR'},'evidence':{'url':self.url+'catalog','observed':'Available now'}}

@pytest.fixture
def setup(monkeypatch,tmp_path):
    monkeypatch.setattr(engine,'Browser',FixtureBrowser)
    t=Task.model_validate({'url':'https://example.com/','goal':'Find teapot','contract':{'selector':'#proof','contains':'Available now','fields':{'name':'#name','price':'#price'}}})
    return t,Store(tmp_path/'skills.db')

def planner(t,s,trace):return Action(op='click',selector='#catalog' if s['url'].endswith('/') else '#show')

def test_learning(setup):
    t,s=setup;a=run_task(t,s,planner=planner);b=run_task(t,s,planner=lambda *a:pytest.fail('planner called'))
    assert a['status']==b['status']=='succeeded';assert (a['model_calls'],b['model_calls'])==(2,0);assert b['mode']=='replay';assert s.list()[0]['successes']==2
    print('Fixture benchmark: planner calls 2 -> 0; not a live LLM or network benchmark')

def test_repair(setup):
    t,s=setup;s.success(t,[Action(op='click',selector='#obsolete')]);r=run_task(t,s,planner=planner);assert r['status']=='succeeded' and r['mode']=='adaptive';assert any(e['type']=='attempt_failed' for e in r['events']);assert s.list()[0]['failures']==0

def test_no_learn_on_failure(setup):
    t,s=setup;t.contract.contains='Wrong';t.plan=[Action(op='click',selector='#catalog')];assert run_task(t,s)['status']=='failed';assert s.list()==[]

def test_exact_match_contract(setup):
    t,s=setup;run_task(t,s,planner=planner);t.contract.contains='Different';assert s.get(t) is None

def test_async_api(setup,monkeypatch):
    from owe import api
    from fastapi.testclient import TestClient
    t,s=setup;monkeypatch.setattr(api,'store',s);t.plan=[Action(op='click',selector='#catalog'),Action(op='click',selector='#show')]
    with TestClient(api.app) as c:
        assert c.get('/').status_code==200
        r=c.post('/v1/agent/runs',json=t.model_dump(by_alias=True));assert r.status_code==202
        rid=r.json()['id'];assert 'complete' in c.get(f'/v1/agent/runs/{rid}/events').text
        assert c.get(f'/v1/agent/runs/{rid}').json()['status']=='succeeded';assert len(c.get('/v1/skills').json()['skills'])==1
