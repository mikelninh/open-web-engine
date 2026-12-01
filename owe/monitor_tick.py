"""One bounded monitor sweep for a single operator; invoke with a local scheduler."""
import argparse,json,os
from .sdk import Client

def main():
    p=argparse.ArgumentParser();p.add_argument('--base',default='http://127.0.0.1:8000');args=p.parse_args()
    with Client(args.base,os.getenv('OWE_API_KEY')) as client:
        out=[]
        for row in client.request('GET','/v1/monitors')['monitors']:
            try:out.append(client.check_monitor(row['id']))
            except Exception as e:out.append({'id':row['id'],'status':'error','error':str(e)[:250]})
    print(json.dumps(out,indent=2));return int(any(x['status']=='error' for x in out))
if __name__=='__main__':raise SystemExit(main())
