"""Frozen public-sandbox benchmark. Oracle preflight is independent of the agent.
No purchase, submission or account actions. No paid calls unless --execute is set.
"""
import argparse, json, os, re, time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit
import httpx
from bs4 import BeautifulSoup
from owe.explore import ExploreTask, explore
from owe.engine import origin

CORPUS=Path(__file__).parent/'cases'/'books100.json'
BASE='https://books.toscrape.com'
PRICE=re.compile(r'£\d+\.\d{2}')

def cases():
    data=json.loads(CORPUS.read_text())
    assert len(data)==100 and len({c['id'] for c in data})==100
    return data

def parse_listing(html,url):
    soup=BeautifulSoup(html,'html.parser'); rows=[]
    for article in soup.select('article.product_pod'):
        link=article.select_one('h3 a[href]'); price=article.select_one('.price_color')
        if link is None or price is None: raise ValueError('missing listing fields')
        target=urljoin(url,link['href']); amount=price.get_text(strip=True)
        if origin(target)!=origin(BASE) or not re.fullmatch(r'/catalogue/[^/]+/index\.html',urlsplit(target).path) or not PRICE.fullmatch(amount): raise ValueError('unexpected product URL or price')
        rows.append({'price':amount,'detail_url':target})
    if len(rows)!=20:raise ValueError(f'expected 20 items, got {len(rows)}')
    return rows

def preflight(selected, getter=None):
    # Direct HTTP reference path, independent of browser, LLM and skill store.
    def fetch(url):
        if origin(url)!=origin(BASE):raise ValueError('unexpected oracle origin')
        with httpx.Client(timeout=12,follow_redirects=False,trust_env=False) as client:
            r=client.get(url);r.raise_for_status();return r.text
    getter=getter or fetch; pages={};results=[]
    for c in selected:
        url=c['url']
        if url not in pages:
            try: pages[url]=parse_listing(getter(url),url)
            except Exception as exc:pages[url]=str(exc)[:300]
        observed=pages[url]
        if isinstance(observed,str):results.append({'id':c['id'],'status':'oracle_unavailable','error':observed});continue
        item=observed[c['position']-1]; unique=sum(x['price']==item['price'] for x in observed)==1
        status='ready' if item['price']==c['expected_price'] and unique else 'reference_changed_or_ambiguous'
        results.append({'id':c['id'],'status':status,'observed_price':item['price'],'required_url':item['detail_url'] if c['kind']=='detail' else url})
    return results

def canonical(url):
    p=urlsplit(url);return (origin(url),p.path or '/',p.query)

def score(c,oracle,r):
    if oracle['status']!='ready':return 'not_evaluated'
    if r.get('status')!='evidence_matched':return 'agent_failed'
    if r.get('answer','').strip()!=c['expected_price']:return 'wrong_answer'
    for s in r.get('sources',[]):
        try:
            # Exact price, exact required page, no multi-price evidence.
            if canonical(s['url'])==canonical(oracle['required_url']) and s['quote'].strip()==c['expected_price']:return 'passed'
        except (ValueError,KeyError,TypeError):pass
    return 'wrong_or_missing_evidence'

def main():
    p=argparse.ArgumentParser();p.add_argument('--execute',action='store_true');p.add_argument('--limit',type=int,default=5,choices=range(1,101),metavar='1..100');p.add_argument('--output',default='books100-results.json');p.add_argument('--max-steps',type=int,default=5,choices=range(1,11));p.add_argument('--call-budget',type=int,default=30);p.add_argument('--require-pass',action='store_true');a=p.parse_args()
    if not 1<=a.call_budget<=1100: p.error('call budget must be 1..1100')
    selected=cases()[:a.limit]; oracle=preflight(selected);rows=[];calls=0
    os.environ['OWE_ALLOWED_ORIGINS']=origin(BASE)
    def persist():
        report={'suite':'books100-v1','started_at':started,'model':os.getenv('OWE_LLM_MODEL') if a.execute else None,'requested':len(selected),'oracle_counts':dict(Counter(x['status'] for x in oracle)),'counts':dict(Counter(x['verdict'] for x in rows)),'planner_calls':calls,'oracle':oracle,'results':rows,'limitations':'Single public sandbox, frozen price references, exact answer and page evidence; no generalisation or skill reuse measured.'}
        path=Path(a.output);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n');tmp.replace(path)
        return report
    started=datetime.now(timezone.utc).isoformat();persist()
    configured=bool(os.getenv('OWE_LLM_URL') and os.getenv('OWE_LLM_MODEL'))
    for c,o in zip(selected,oracle):
        if o['status']!='ready':r={};verdict='not_evaluated_oracle'
        elif not a.execute:r={};verdict='not_executed'
        elif not configured:r={};verdict='model_not_configured'
        elif calls+a.max_steps+1>a.call_budget:r={};verdict='not_executed_budget'
        else:
            r=explore(ExploreTask(url=c['url'],goal=c['goal'],max_steps=a.max_steps));calls+=r.get('planner_calls',0);verdict=score(c,o,r);time.sleep(.5)
        rows.append({'id':c['id'],'kind':c['kind'],'verdict':verdict,'result':r});persist()
    report=persist();print(json.dumps({k:v for k,v in report.items() if k not in ('results','oracle')},indent=2))
    if a.require_pass:
        return int(not all(x['status']=='ready' for x in oracle) or (a.execute and not all(x['verdict']=='passed' for x in rows)))
    return 0
if __name__=='__main__':raise SystemExit(main())
