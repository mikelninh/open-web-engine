from owe.products import MonitorStore, MonitorSpec, DatasetSpec, ResearchSpec, research,dataset
from owe import api
from fastapi.testclient import TestClient

def test_monitor_baseline_change_restart(tmp_path):
    s=MonitorStore(tmp_path/'m.db');mid=s.create(MonitorSpec(url='https://example.com',selectors={'price':'p'}))['id']
    def fetch(v):return lambda u,s:{'url':u,'fields':{'price':[v]}}
    assert s.check(mid,fetch('10'))['status']=='baseline'
    assert s.check(mid,fetch('10'))['status']=='unchanged'
    s=MonitorStore(tmp_path/'m.db');r=s.check(mid,fetch('12'));assert r['status']=='changed' and r['previous']=={'price':['10']}
    assert s.list()[0]['checked']

def test_dataset_research_partial_errors():
    def fetch(u,s=None):
        if u.endswith('bad'):raise ValueError('unreachable')
        return {'url':u,'title':'Shop','text':'There is a teapot for 12 EUR.','fields':{'price':['12'],'name':[]}}
    urls=['https://example.com','https://example.com/bad']
    r=research(ResearchSpec(urls=urls,terms=['teapot','missing']),fetch);assert len(r['sources'])==len(r['errors'])==1 and r['sources'][0]['matches'][0]['term']=='teapot'
    r=dataset(DatasetSpec(urls=urls,selectors={'price':'p','name':'h1'}),fetch);assert r['rows'][0]['missing']==['name'] and len(r['errors'])==1

def test_auth_and_history(monkeypatch):
    monkeypatch.setenv('OWE_API_KEY','test-secret')
    with TestClient(api.app) as c:
        assert c.get('/').status_code==200
        assert c.get('/v1/agent/runs').status_code==401
        h={'Authorization':'Bearer test-secret'}
        assert c.get('/v1/agent/runs',headers=h).status_code==200
        assert c.get('/v1/capabilities',headers=h).json()['auth_required']
        assert c.post('/v1/monitors',json={'url':'http://169.254.169.254/'},headers=h).status_code==400
