import pytest
from owe.engine import Task, Action, Store, run_task
from owe.explore import ExploreTask, Decision, explore

class FixtureBrowser:
    def __init__(self,url):self.url=url;self.stage=0
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def snapshot(self):
        return {'url':self.url if self.stage==0 else self.url+'catalog','title':'Catalogue' if self.stage else 'Field Notes','text':'Available now' if self.stage==2 else 'Discover'}
    def step(self,a):
        if a.selector=='#catalog' and self.stage==0:self.stage=1
        elif a.selector=='#show' and self.stage==1:self.stage=2
        else:raise ValueError('selector missing')
    def verify(self,c):
        if self.stage!=2 or c.contains!='Available now':raise ValueError('contract not met')
        return {'data':{'name':'Ceramic teapot','price':'24 EUR'},'evidence':{'url':self.url+'catalog','observed':'Available now'}}

@pytest.fixture
def setup(tmp_path):
    t=Task.model_validate({'url':'https://example.com/','goal':'Find teapot','contract':{'selector':'#proof','contains':'Available now','fields':{'name':'#name','price':'#price'}}})
    return t,Store(tmp_path/'skills.db')

def planner(t,s,trace):return Action(op='click',selector='#catalog' if s['url'].endswith('/') else '#show')

def test_learning(setup):
    t,s=setup;a=run_task(t,s,planner=planner,browser_factory=FixtureBrowser)
    b=run_task(t,Store(s.path),planner=lambda *a:pytest.fail('planner called'),browser_factory=FixtureBrowser)
    assert a['status']==b['status']=='succeeded'
    assert (a['model_calls'],b['model_calls'])==(2,0)
    assert b['mode']=='replay' and s.list()[0]['successes']==2

def test_repair(setup):
    t,s=setup;s.success(t,[Action(op='click',selector='#obsolete')])
    r=run_task(t,s,planner=planner,browser_factory=FixtureBrowser)
    assert r['status']=='succeeded' and r['mode']=='adaptive'
    assert any(e['type']=='attempt_failed' for e in r['events'])

def test_no_learn_on_failure(setup):
    t,s=setup;t.contract.contains='Wrong';t.plan=[Action(op='click',selector='#catalog')]
    assert run_task(t,s,browser_factory=FixtureBrowser)['status']=='failed'
    assert s.list()==[]

def test_unobserved_evidence_rejected():
    r=explore(ExploreTask(url='https://example.com/',goal='Read page'),planner=lambda *a:Decision(answer='fake',evidence=['not observed']),browser_factory=FixtureBrowser)
    assert r['status']=='failed'
