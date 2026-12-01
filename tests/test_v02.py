import os, threading, time, socket
import pytest, uvicorn
from fastapi.testclient import TestClient
from owe import api
from owe.demo import app
from owe.engine import Store, run_task, Action
from benchmarks.browser_lab import LabBrowser, CASES, task, rule_planner

@pytest.fixture
def server(monkeypatch):
    s=socket.socket();s.bind(('127.0.0.1',0));port=s.getsockname()[1];s.close()
    u=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='error'))
    th=threading.Thread(target=u.run,daemon=True);th.start()
    for _ in range(100):
        if u.started:break
        time.sleep(.025)
    assert u.started
    url=f'http://127.0.0.1:{port}';monkeypatch.setenv('OWE_ALLOWED_ORIGINS',url);monkeypatch.setenv('OWE_ALLOW_LOOPBACK','1')
    yield url
    u.should_exit=True;th.join(3)

def test_static_http_actual_api(server):
    with TestClient(api.app) as c:
        r=c.post('/v1/fetch/static',json={'url':server+'/','selectors':{'heading':'h1'}})
        assert r.status_code==200,r.text
        x=r.json();assert x['title']=='Field Notes' and x['fields']=={'heading':['Field Notes']} and x['rendered'] is False
        x=c.post('/v1/fetch/static',json={'url':server+'/catalog','selectors':{'price':'#price'}}).json();assert x['fields']=={'price':[]}
        assert c.post('/v1/fetch/static',json={'url':'http://169.254.169.254/'}).status_code==400

def test_real_chromium_exact_assertion(tmp_path):
    case=CASES[0];t=task(case);t.contract.expected={'value':'incorrect'};t.plan=[Action(op='click',selector='#reveal')];s=Store(tmp_path/'s.db')
    r=run_task(t,s,browser_factory=lambda url:LabBrowser(url,case));assert r['status']=='failed' and not s.list()

def test_real_chromium_api_replay(monkeypatch,tmp_path):
    case=CASES[0];t=task(case);t.plan=[Action(op='click',selector='#reveal')];s=Store(tmp_path/'s.db');monkeypatch.setattr(api,'store',s)
    import owe.engine as eng
    monkeypatch.setattr(eng,'Browser',lambda url:LabBrowser(url,case))
    with TestClient(api.app) as c:
        for mode in ('provided','replay'):
            rid=c.post('/v1/agent/runs',json=t.model_dump(by_alias=True)).json()['id'];assert 'complete' in c.get(f'/v1/agent/runs/{rid}/events').text
            r=c.get(f'/v1/agent/runs/{rid}').json()['result'];assert r['status']=='succeeded' and r['mode']==mode and r['data']['value']=='24 EUR'
        assert len(c.get('/v1/skills/history').json()['events'])==2

def test_builtin_lab_public_route(monkeypatch,tmp_path):
    monkeypatch.setenv('OWE_ENABLE_LAB','1');monkeypatch.setattr(api,'store',Store(tmp_path/'lab.db'))
    with TestClient(api.app) as c:
        for changed,mode in [(False,'adaptive'),(False,'replay'),(True,'adaptive'),(True,'replay')]:
            rid=c.post('/v1/lab/runs',params={'changed':changed}).json()['id'];assert 'complete' in c.get(f'/v1/agent/runs/{rid}/events').text
            r=c.get(f'/v1/agent/runs/{rid}').json()['result'];assert r['status']=='succeeded' and r['mode']==mode
        assert any(e['event']=='quarantined' for e in c.get('/v1/skills/history').json()['events'])
        monkeypatch.delenv('OWE_ENABLE_LAB');assert c.post('/v1/lab/runs').status_code==404

def test_product_routes_real_http(server,monkeypatch,tmp_path):
    from owe.products import MonitorStore
    monkeypatch.setattr(api,'monitors',MonitorStore(tmp_path/'monitors.db'))
    with TestClient(api.app) as c:
        url=server+'/'
        x=c.post('/v1/monitors',json={'url':url,'selectors':{'heading':'h1'}});assert x.status_code==201,x.text
        mid=x.json()['id'];p=f'/v1/monitors/{mid}/check'
        assert c.post(p,json={}).json()['status']=='baseline'
        assert c.post(p,json={}).json()['status']=='unchanged'
        x=c.post('/v1/research',json={'urls':[url],'terms':['Field Notes']}).json();assert x['sources'][0]['matches'][0]['term']=='Field Notes' and not x['errors']
        x=c.post('/v1/datasets',json={'urls':[url],'selectors':{'heading':'h1'}}).json();assert x['rows'][0]['fields']=={'heading':['Field Notes']} and not x['errors']
