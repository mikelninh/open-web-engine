"""Guardian: bounded read-only public website QA, with evidence and run-to-run diffs.

No LLM, forms, auth, scanning of hidden endpoints, or automated remediation.
Run only on sites you own or are authorised to audit; the initial public sample
is ordinary page viewing, not a penetration test.
"""
import argparse, csv, hashlib, html, json, re, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
import httpx
from playwright.sync_api import sync_playwright

VERSION="guardian-1.0"
VIEWPORTS={"desktop":{"width":1440,"height":900},"mobile":{"width":390,"height":844}}
UA="OpenWebGuardian/1.0"
RULE_TAGS=["wcag2a","wcag2aa","wcag21a","wcag21aa"]
DOM=r"""() => {
 const visible=e=>e.getClientRects().length>0 && getComputedStyle(e).visibility==='visible' && !e.closest('[hidden],[aria-hidden=true]');
 const clean=s=>(s||'').replace(/\s+/g,' ').trim();
 const content=document.querySelector('main')||document.body;
 const paragraphs=[...content.querySelectorAll('p,li')].filter(visible).map(e=>clean(e.innerText)).filter(s=>s.length<1500);
 return {title:document.title,description:document.querySelector('meta[name=description]')?.content||'',canonical:document.querySelector('link[rel=canonical]')?.href||'',lang:document.documentElement.lang,
 headings:[...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(visible).map(e=>({level:Number(e.tagName[1]),text:clean(e.innerText).slice(0,200)})),
 links:[...document.querySelectorAll('a[href]')].filter(visible).map(a=>a.href).filter(x=>/^https?:/.test(x)).slice(0,300),
 experience:paragraphs.flatMap(s=>[...s.matchAll(/\b(\d{1,2})\s+Jahre[n]?\s+Erfahrung\b/gi)].map(m=>({years:Number(m[1]),quote:s.slice(Math.max(0,m.index-45),m.index+100)}))).slice(0,12),
 viewportWidth:document.documentElement.clientWidth,documentWidth:document.documentElement.scrollWidth};
}"""
def now():return datetime.now(timezone.utc).isoformat()
def origin(url):
    p=urlsplit(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.port not in (443,None):
        raise ValueError("Only ordinary public HTTPS origins")
    return "https://"+p.hostname.lower()
def validate_config(c):
    site=origin(c["origin"])
    urls=c["urls"]
    if not 1<=len(urls)<=12 or len(set(urls))!=len(urls):raise ValueError("1–12 distinct pages")
    for u in urls:
        if origin(u)!=site or urlsplit(u).query or urlsplit(u).fragment:raise ValueError("Same origin, no query or fragment")
        if re.search(r"/(?:logout|delete|checkout|admin|login)(?:/|$)",urlsplit(u).path,re.I):raise ValueError("Unsafe path")
    return site,urls
def finding(rule,url,viewport,level,title,evidence,action,team,targets=None):
    key=hashlib.sha256(json.dumps([rule,url,viewport],ensure_ascii=False).encode()).hexdigest()[:16]
    return {"id":key,"rule":rule,"url":url,"viewport":viewport,"level":level,"title":title,"evidence":evidence,"action":action,"team":team,"targets":targets or []}
def metadata_findings(p):
    u=p["url"];d=p["dom"];out=[]
    for field,title,action in [
        ("title","Seitentitel fehlt","Aussagekräftigen Seitentitel im CMS setzen."),
        ("description","Meta-Description fehlt","Passende Beschreibung im CMS ergänzen."),
        ("lang","Dokumentsprache fehlt","Korrektes lang-Attribut setzen."),
        ("canonical","Canonical fehlt (SEO-Prüfhinweis)","Indexierungsstrategie prüfen; Canonical ist nicht immer erforderlich.")]:
        if not d[field].strip():out.append(finding("metadata-"+field,u,"desktop","review",title,field+" leer oder nicht vorhanden",action,"Content / TYPO3"))
    if not any(x["level"]==1 for x in d["headings"]):
        out.append(finding("visible-h1",u,"desktop","review","Keine sichtbare H1 gefunden","Kein sichtbares h1 im geprüften Zustand","Seitenstruktur und visuelle Überschrift prüfen.","UX / Content"))
    return out
def cross_findings(pages):
    out=[]
    successful=[p for p in pages if p.get("status")=="ok"]
    experiences=[(p["url"],x) for p in successful for x in p["dom"]["experience"]]
    if len({x["years"] for _,x in experiences})>1:
        out.append(finding("experience-consistency","site","desktop","review","Unterschiedliche Erfahrungsangaben",
            " | ".join(f"{u}: {x['years']} Jahre; {x['quote']}" for u,x in experiences),
            "Redaktionell abgleichen; unterschiedliche Bezugsgrössen sind möglich.","Content / TYPO3",
            sorted({u for u,_ in experiences})))
    by_url={p["url"]:p for p in pages}
    for p in successful:
        bad=sorted({u for u in p["dom"]["links"] if u in by_url and by_url[u].get("http_status") in (404,410)})
        if bad:out.append(finding("sampled-broken-link",p["url"],"desktop","confirmed","Verweis auf nicht erreichbare Stichprobenseite",
            " | ".join(u+" HTTP "+str(by_url[u]["http_status"]) for u in bad),
            "Zielseite prüfen und Link oder Weiterleitung korrigieren.","Development",bad))
    return out
def compare(old,new):
    if old["profile"]!=new["profile"]:raise ValueError("Incompatible baseline: scope, version and rules must match")
    a={x["id"]:x for x in old["findings"]};b={x["id"]:x for x in new["findings"]}
    # A missing finding is not fixed if its exact check was not observed on both runs.
    def comparable_coverage(r):
        coverage=set(r["coverage"])
        pages=r.get("pages")
        # A failed or unknown target cannot establish that an old broken link recovered.
        if pages is not None and (len(pages)!=len(r["profile"]["urls"]) or any(p.get("http_status") not in (200,404,410) for p in pages)):
            coverage={x for x in coverage if not x.endswith("|sampled-broken-link")}
        return coverage
    covered=comparable_coverage(new) & comparable_coverage(old)
    observed=lambda x:((x["url"]+"|"+x["viewport"]+"|"+x["rule"]) in covered)
    return {"new":[x for k,x in b.items() if k not in a and observed(x)],
        "changed":[x for k,x in b.items() if k in a and observed(x) and (x["evidence"],x["targets"],x["level"])!=(a[k]["evidence"],a[k]["targets"],a[k]["level"])],
        "not_observed_again":[x for k,x in a.items() if k not in b and observed(x)],
        "uncomparable":[x for k,x in a.items() if k not in b and not observed(x)]+[x for k,x in b.items() if k not in a and not observed(x)],
        "persistent":sum(k in a and (x["evidence"],x["targets"],x["level"])==(a[k]["evidence"],a[k]["targets"],a[k]["level"]) for k,x in b.items())}
def robots(site,urls):
    with httpx.Client(timeout=12,follow_redirects=False,headers={"User-Agent":UA},trust_env=False) as c:
        r=c.get(site+"/robots.txt")
    if r.status_code==404:return {u:True for u in urls},1
    if r.status_code!=200:raise ValueError("Robots policy unavailable; audit stopped")
    p=RobotFileParser();p.parse(r.text.splitlines())
    delay=max(1,p.crawl_delay(UA) or p.crawl_delay("*") or 1)
    if delay>15:raise ValueError("Robots crawl delay exceeds this pilot budget")
    return {u:p.can_fetch(UA,u) for u in urls},delay
def scan(c,axe_path):
    site,urls=validate_config(c)
    report={"schema":VERSION,"started":now(),"profile":{"version":VERSION,"urls":urls,"viewports":VIEWPORTS,"axe_version":"4.10.3","tags":RULE_TAGS,"network":"same-origin HTTPS GET assets; no XHR or third party"},"pages":[],"findings":[],"coverage":[],"errors":[]}
    start=time.monotonic()
    try:allowed,delay=robots(site,urls)
    except Exception as e:
        report["errors"].append(str(e)[:250]);report["finished"]=now();report["seconds"]=round(time.monotonic()-start,2);return report
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for u in urls:
            p={"url":u,"status":"not_checked","viewports":{}}
            report["pages"].append(p)
            if not allowed[u]:p["reason"]="robots_disallowed";continue
            for name,size in VIEWPORTS.items():
                ctx=browser.new_context(viewport=size,user_agent=UA,service_workers="block",accept_downloads=False)
                def route(r):
                    q=r.request
                    try:
                        permitted=origin(q.url)==site and q.method=="GET" and ((q.resource_type=="document" and q.url==u) or q.resource_type in ("stylesheet","script","image","font","media"))
                    except ValueError:permitted=False
                    if permitted:r.continue_()
                    else:r.abort()
                ctx.route("**/*",route);ctx.route_web_socket("**/*",lambda w:w.close())
                page=ctx.new_page()
                try:
                    response=page.goto(u,wait_until="domcontentloaded",timeout=18000)
                    status=response.status if response else None
                    if name=="desktop":p["http_status"]=status
                    if status!=200 or page.url!=u:raise ValueError(f"Unexpected document status {status}")
                    page.wait_for_timeout(500)
                    dom=page.evaluate(DOM)
                    if name=="desktop":p.update(status="ok",dom=dom)
                    p["viewports"][name]={"status":"ok","documentWidth":dom["documentWidth"],"viewportWidth":dom["viewportWidth"]}
                    report["coverage"].append(u+"|"+name+"|horizontal-overflow")
                    if dom["documentWidth"]>dom["viewportWidth"]+4:
                        report["findings"].append(finding("horizontal-overflow",u,name,"review","Horizontaler Überlauf",f"{dom['documentWidth']} px Dokument / {dom['viewportWidth']} px Viewport","Auf realem Gerät prüfen; überbreite Elemente lokalisieren.","UX / Development"))
                    if name=="desktop":
                        for k in ("metadata-title","metadata-description","metadata-lang","metadata-canonical","visible-h1","sampled-broken-link"):report["coverage"].append(u+"|desktop|"+k)
                        report["findings"].extend(metadata_findings(p))
                    page.add_script_tag(path=str(axe_path))
                    ax=page.evaluate("""async tags=>{const r=await axe.run(document,{runOnly:{type:'tag',values:tags}});return {violations:r.violations.map(v=>({id:v.id,impact:v.impact,help:v.help,helpUrl:v.helpUrl,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary||''}))})),passed:r.passes.map(x=>x.id),incomplete:r.incomplete.map(x=>x.id),inapplicable:r.inapplicable.map(x=>x.id)}}""",RULE_TAGS)
                    p["viewports"][name]["axe"]={"passed_rules":len(ax["passed"]),"violation_rules":len(ax["violations"]),"manual_review_rules":ax["incomplete"]}
                    for rule in ax["passed"]+[v["id"] for v in ax["violations"]]:report["coverage"].append(u+"|"+name+"|axe-"+rule)
                    for v in ax["violations"]:
                        # Keep selector evidence and concise failure summaries; never export full DOM.
                        targets=sorted({json.dumps(n["target"],ensure_ascii=False) for n in v["nodes"]})[:30]
                        detail=f"{len(v['nodes'])} Elemente; "+(" | ".join(n["summary"].replace("\n"," ")[:200] for n in v["nodes"][:2]))
                        f=finding("axe-"+v["id"],u,name,v["impact"] or "review",v["help"],detail,"Im Originalzustand reproduzieren; "+v["helpUrl"],"UX / Development",targets)
                        report["findings"].append(f)
                except Exception as e:
                    p["viewports"].setdefault(name,{})["error"]=str(e)[:250]
                    if name=="desktop" and "dom" not in p:p["status"]="failed"
                    report["errors"].append(f"{u} {name}: {str(e)[:200]}")
                finally:ctx.close()
                time.sleep(delay)
        browser.close()
    report["findings"].extend(cross_findings(report["pages"]))
    if all(p["status"]=="ok" for p in report["pages"]):report["coverage"].append("site|desktop|experience-consistency")
    report["finished"]=now();report["seconds"]=round(time.monotonic()-start,2)
    return report
def write_csv(report,path):
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        keys=["id","level","team","title","url","viewport","evidence","action","targets"]
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader()
        for x in report["findings"]:
            r={k:json.dumps(x[k],ensure_ascii=False) if isinstance(x[k],list) else str(x[k]) for k in keys}
            w.writerow({k:("'"+v if re.match(r"^\s*[=+\-@\t\r]",v) else v) for k,v in r.items()})
def write_report(r,path):
    e=lambda x:html.escape(str(x),quote=True)
    findings=sorted(r["findings"],key=lambda x:({"critical":0,"serious":1,"confirmed":2,"moderate":3,"minor":4,"review":5}.get(x["level"],6),x["url"]))
    rows="".join(f'<article data-team="{e(x["team"])}"><div class="tag">{e(x["level"])} · {e(x["team"])} · {e(x["viewport"])}</div><h3>{e(x["title"])}</h3><p class="source">{e(x["url"])}</p><p>{e(x["evidence"])}</p><details><summary>Prüfbeleg / Selektoren</summary><pre>{e(chr(10).join(x["targets"]))}</pre></details><p><b>Nächster Schritt:</b> {e(x["action"])}</p><label><input type="checkbox" data-id="{e(x["id"])}"> Fachlich geprüft</label></article>' for x in findings)
    pages="".join(f'<tr><td>{e(p["url"].replace("https://www.brettingham.de","") or "/")}</td><td>{e(p["status"])}</td><td>{e(p.get("http_status","—"))}</td><td>{e(sum("axe" in v for v in p["viewports"].values()))}/2</td></tr>' for p in r["pages"])
    diff=r.get("diff");delta=("Keine Vergleichsbasis. Erstbefund, keine Aussage über Veränderungen." if diff is None else f'{len(diff["new"])} neu · {len(diff["changed"])} verändert · {len(diff["not_observed_again"])} nicht erneut beobachtet · {len(diff["uncomparable"])} nicht vergleichbar')
    path.write_text(f"""<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Guardian · Prüfbericht</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f6f3ed;color:#242321;font:15px/1.55 system-ui,sans-serif}}main{{max-width:1050px;margin:auto;padding:35px 22px 65px}}header{{display:flex;justify-content:space-between;border-bottom:1px solid #d5cec2;padding:0 0 15px}}h1{{font:clamp(48px,8vw,82px)/.95 Georgia,serif;letter-spacing:-.06em;margin:40px 0 15px}}h2{{font:32px Georgia,serif;margin:35px 0 12px}}h3{{margin:8px 0}}.muted,.source{{color:#6c6661;font-size:13px;overflow-wrap:anywhere}}.metrics{{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:25px 0}}.metrics div{{border-top:1px solid #c9c1b6;padding:10px 0}}strong.num{{font:40px Georgia,serif;display:block}}article{{background:white;border:1px solid #ddd6cc;border-radius:10px;padding:18px;margin:10px 0;overflow-wrap:anywhere}}.tag{{font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:#6b538d}}pre{{white-space:pre-wrap;overflow-wrap:anywhere}}table{{width:100%;border-collapse:collapse;font-size:13px}}td,th{{text-align:left;border-bottom:1px solid #d5cec2;padding:9px;overflow-wrap:anywhere}}button,select{{font:inherit;padding:8px;border:1px solid #c9c1b6;border-radius:6px;background:white}}label{{font-size:13px}}[hidden]{{display:none!important}}@media(max-width:550px){{strong.num{{font-size:28px}}table{{font-size:11px}}}}
</style><main><header><b>◉ GUARDIAN / QUALITY OPERATIONS</b><span>Prüflauf · {e(r["schema"])}</span></header><h1>Qualität, die bleibt.</h1><p class="muted">Tatsächlicher Prüflauf: {e(r["finished"])} · Read-only · 0 Modellaufrufe</p><div class="metrics"><div><strong class="num">{sum(p["status"]=="ok" for p in r["pages"])}/{len(r["profile"]["urls"])}</strong>Seiten geprüft</div><div><strong class="num">{len(findings)}</strong>Prüfhinweise / Befunde</div><div><strong class="num">{e(r["seconds"])} s</strong>Automatischer Lauf</div></div><p>Automatisierte Stichprobe, keine vollständige Barrierefreiheitsprüfung. Drittanbieter und XHR sind bewusst blockiert; Abweichungen zur normalen Nutzung möglich. Kein Nachweis der Rechtskonformität.</p><h2>Review Inbox</h2><p>{e(delta)}</p><label>Team <select id="filter"><option value="">Alle</option><option>Content / TYPO3</option><option>UX / Content</option><option>UX / Development</option><option>Development</option></select></label> <button id="export">Review-Status exportieren</button><p class="muted">Status ist nur für diese Sitzung und wird nicht automatisch übertragen.</p><div id="findings">{rows or '<p>Keine Befunde in den erfolgreich beobachteten Checks.</p>'}</div><h2>Seiteninventar</h2><table><thead><tr><th>Seite</th><th>Status</th><th>HTTP</th><th>axe Viewports</th></tr></thead><tbody>{pages}</tbody></table><h2>Grenzen & nächste Schritte</h2><p>Manuelle Tastatur-, Screenreader-, Nutzerreise- und Performance-Tests stehen aus. Keine Formulare abgesendet, keine Kundensysteme verändert. Laufzeit ist keine gemessene Personaleinsparung.</p><pre>{e(chr(10).join(r["errors"]) or "Keine Ausführungsfehler protokolliert.")}</pre></main><script>
document.querySelector('#filter').onchange=e=>document.querySelectorAll('article[data-team]').forEach(x=>x.hidden=!!e.target.value&&x.dataset.team!==e.target.value);
document.querySelector('#export').onclick=()=>{{const data=[...document.querySelectorAll('input[data-id]')].map(e=>({{id:e.dataset.id,reviewed:e.checked}}));const u=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{{type:'application/json'}}));const a=document.createElement('a');a.href=u;a.download='guardian-review.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}};
</script></html>""",encoding="utf-8")
def main():
    p=argparse.ArgumentParser();p.add_argument("--config",required=True);p.add_argument("--axe",required=True);p.add_argument("--output",default="guardian-output");p.add_argument("--baseline");args=p.parse_args()
    c=json.loads(Path(args.config).read_text());out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    r=scan(c,Path(args.axe))
    if args.baseline:r["diff"]=compare(json.loads(Path(args.baseline).read_text()),r)
    (out/"report.json").write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding="utf-8")
    write_csv(r,out/"tickets.csv");write_report(r,out/"index.html")
    summary={"pages_planned":len(c["urls"]),"pages_observed":sum(p["status"]=="ok" for p in r["pages"]),
             "axe_viewports":sum("axe" in v for p in r["pages"] for v in p["viewports"].values()),
             "findings":len(r["findings"]),"seconds":r["seconds"],"errors":r["errors"],
             "inventory":[{"url":p["url"],"status":p["status"],"http":p.get("http_status"),"viewports":p["viewports"]} for p in r["pages"]],
             "editorial":[x for x in r["findings"] if not x["rule"].startswith("axe-")],
             "axe_summary":[{"url":x["url"],"viewport":x["viewport"],"rule":x["rule"],"level":x["level"],"title":x["title"]} for x in r["findings"] if x["rule"].startswith("axe-")]}
    print("GUARDIAN_SUMMARY "+json.dumps(summary,ensure_ascii=False))
    return int(bool(r["errors"]) or summary["pages_observed"]!=summary["pages_planned"] or summary["axe_viewports"]!=summary["pages_planned"]*2)
if __name__=="__main__":raise SystemExit(main())
