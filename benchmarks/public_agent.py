"""Small live public read-only smoke suite; real LLM required. Not a standard leaderboard."""
import argparse,json,os,re
from pathlib import Path
from owe.engine import origin
from owe.explore import ExploreTask, explore
CASES=[{'id':'books-detail','url':'https://books.toscrape.com/','goal':'Open the first book detail page and report its full title and displayed price.','expected':['A Light in the Attic','51.77']},{'id':'quotes-author','url':'https://quotes.toscrape.com/','goal':'Report the author of the first displayed quote.','expected':['Albert Einstein']},{'id':'quotes-second','url':'https://quotes.toscrape.com/','goal':'Report the author of the second displayed quote.','expected':['J.K. Rowling']}]
def run(cases=None):
    cases=CASES if cases is None else cases
    os.environ['OWE_ALLOWED_ORIGINS']=','.join(sorted({origin(c['url']) for c in cases}))
    rows=[]
    for c in cases:
        r=explore(ExploreTask(url=c['url'],goal=c['goal'])); answer=r.get('answer','').casefold()
        rows.append({'id':c['id'],'url':c['url'],'goal':c['goal'],'result':r,'checks_pass':r['status']=='evidence_matched' and all(v.casefold() in answer for v in c['expected'])})
    return rows
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output');p.add_argument('--cases',help='JSON array of independently specified id,url,goal,expected records');p.add_argument('--require-pass',action='store_true');a=p.parse_args();cases=json.loads(Path(a.cases).read_text()) if a.cases else CASES
    if not isinstance(cases,list) or not cases or len(cases)>1000 or len({c['id'] for c in cases})!=len(cases) or any(not c['expected'] or not all(isinstance(v,str) and v.strip() for v in c['expected']) for c in cases):raise ValueError('1–1000 unique cases with non-empty expected strings required')
    rows=run(cases);raw=json.dumps(rows,indent=2);print(raw)
    if a.output:Path(a.output).write_text(raw)
    raise SystemExit(int(a.require_pass and not all(r['checks_pass'] for r in rows)))
