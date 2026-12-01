import os, threading, time, socket
import pytest, uvicorn
from owe.engine import Task, Action, Store, run_task, check_url, search, Browser
from owe.demo import app
from fastapi.testclient import TestClient
from unittest.mock import patch

@pytest.fixture(scope='session')
def site():
    s=socket.socket();s.bind(('127.0.0.1',0));port=s.getsockname()[1];s.close()
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='error'))
    th=threading.Thread(target=server.run,daemon=True);th.start()
    for _ in range(100):
        if server.started:break
        time.sleep(.05)
    yield f'http://127.0.0.1:{port}'
    server.should_exit=True;th.join(5)

@pytest.fixture
def setup(site,tmp_path,monkeypatch):
    monkeypatch.setenv('OWE_ALLOWED_ORIGINS',site);monkeypatch.setenv('OWE_ALLOW_LOOPBACK','1')
    t=Task.model_validate({'url':site+'/', 'goal':'Find available teapot and price','contract':{'selector':'#proof','contains':'Available now','fields':{'name':'#name','price':'#price'},'schema':{'type':'object','required':['price'],'properties':{'price':{'type':'string','pattern':'EUR'}}}}})
    return t,Store(tmp_path/'skills.db')

def planner(t,s,trace):
    return Action(op='click',selector='#catalog' if s['url'].endswith('/') else '#show')

def test_learning_replay(setup):
    t,s=setup
    first=run_task(t,s,planner=planner); assert first['status']=='succeeded',first
    assert first['model_calls']==2 and first['data']['price']=='24 EUR'
    second=run_task(t,s,planner=lambda *x:pytest.fail('no planner calls on replay'))
    assert second['status']=='succeeded' and second['mode']=='replay' and second['model_calls']==0
    assert s.list()[0]['successes']==2
    print('BENCHMARK',first['seconds'],second['seconds'],first['model_calls'],second['model_calls'])

def test_stale_replay_repair(setup):
    t,s=setup;s.success(t,[Action(op='click',selector='#obsolete')]); r=run_task(t,s,planner=planner)
    assert r['status']=='succeeded' and r['mode']=='adaptive' and r['model_calls']==2
    assert any(e['type']=='attempt_failed' and e['mode']=='replay' for e in r['events'])
    assert s.list()[0]['failures']==0

def test_failure_not_learned(setup):
    t,s=setup
    with Browser(t.url) as b: assert b.page.title()=='Field Notes'
    t.contract.contains='not present';t.plan=[Action(op='click',selector='#catalog'),Action(op='click',selector='#show')];r=run_task(t,s)
    assert r['status']=='failed' and not s.list()

def test_hidden_not_verified(setup):
    t,s=setup
    with Browser(t.url) as b: assert b.page.title()=='Field Notes'
    t.plan=[Action(op='click',selector='#catalog')];r=run_task(t,s)
    assert r['status']=='failed' and not s.list()

def test_network_policy(setup,monkeypatch):
    t,s=setup
    with pytest.raises(ValueError):check_url('http://169.254.169.254/')
    with pytest.raises(ValueError):check_url('file:///etc/passwd')
    with pytest.raises(ValueError):check_url('https://example.com/',t.url)
    monkeypatch.delenv('OWE_ALLOW_LOOPBACK')
    with pytest.raises(ValueError):check_url(t.url)

def test_search_adapter(monkeypatch):
    monkeypatch.setenv('OWE_SEARXNG_URL','http://search.test')
    with patch('owe.engine.httpx.get') as g:
        g.return_value.json.return_value={'results':[{'title':'A','url':'https://example.com','content':'B'}]}
        assert search('tea')==[{'title':'A','url':'https://example.com','snippet':'B'}]

def test_api_end_to_end(setup,monkeypatch,tmp_path):
    t,s=setup;monkeypatch.setenv('OWE_DB',str(tmp_path/'api.db'))
    from owe import api
    monkeypatch.setattr(api,'store',s)
    t.plan=[Action(op='click',selector='#catalog'),Action(op='click',selector='#show')]
    with TestClient(api.app) as c:
        assert c.get('/').status_code==200
        assert c.get('/health').json()['status']=='ok'
        assert c.post('/v1/fetch',json={'url':t.url}).json()['title']=='Field Notes'
        assert c.post('/v1/browser/run',json={'url':t.url,'actions':[{'op':'click','selector':'#catalog'}]}).json()['title']=='Catalogue'
        r=c.post('/v1/agent/runs',json=t.model_dump(by_alias=True));assert r.status_code==202
        rid=r.json()['id'];events=c.get(f'/v1/agent/runs/{rid}/events');assert 'complete' in events.text
        assert c.get(f'/v1/agent/runs/{rid}').json()['result']['data']['price']=='24 EUR'
        assert len(c.get('/v1/skills').json()['skills'])==1
