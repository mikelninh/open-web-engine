"""Minimal synchronous Python client with bounded polling; no automatic paid retries."""
import time,httpx
class Client:
    def __init__(self,base='http://127.0.0.1:8000',key=None,transport=None):
        self.http=httpx.Client(base_url=base,headers={'Authorization':'Bearer '+key} if key else {},timeout=30,transport=transport)
    def __enter__(self):return self
    def __exit__(self,*args):self.http.close()
    def request(self,method,path,**kwargs):
        r=self.http.request(method,path,**kwargs);r.raise_for_status();return r.json()
    def search(self,q):return self.request('GET','/v1/search',params={'q':q})
    def fetch(self,url,selectors=None):return self.request('POST','/v1/fetch/static',json={'url':url,'selectors':selectors or {}})
    def submit(self,task):return self.request('POST','/v1/agent/runs',json=task)['id']
    def wait(self,rid,timeout=120):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            r=self.request('GET','/v1/agent/runs/'+rid)
            if r['status'] in ('succeeded','failed'):return r
            time.sleep(.25)
        raise TimeoutError(rid)
    def run(self,task,timeout=120):return self.wait(self.submit(task),timeout)
    def runs(self):return self.request('GET','/v1/agent/runs')
    def create_monitor(self,url,selectors=None):return self.request('POST','/v1/monitors',json={'url':url,'selectors':selectors or {}})
    def check_monitor(self,id):return self.request('POST','/v1/monitors/'+id+'/check',json={})
    def research(self,urls,terms):return self.request('POST','/v1/research',json={'urls':urls,'terms':terms})
    def dataset(self,urls,selectors):return self.request('POST','/v1/datasets',json={'urls':urls,'selectors':selectors})
