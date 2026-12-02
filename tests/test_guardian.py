from guardian.audit import finding, compare, cross_findings, metadata_findings, validate_config, write_report, write_csv
import pytest

def make(rule="r",url="https://example.com/",evidence="old"):
    return finding(rule,url,"desktop","review","Test",evidence,"Review","Content / TYPO3")
def report(fs,coverage):
    return {"profile":{"urls":["https://example.com/"]},"findings":fs,"coverage":coverage}
def test_comparison():
    old=report([make()],["https://example.com/|desktop|r"])
    assert compare(old,report([],[]))["uncomparable"]==old["findings"]
    assert compare(old,report([],old["coverage"]))["not_observed_again"]==old["findings"]
    assert len(compare(old,report([make(evidence="new")],old["coverage"]))["changed"])==1
    assert compare(old,old)["persistent"]==1
def test_scope():
    validate_config({"origin":"https://example.com","urls":["https://example.com/"]})
    for u in ["http://example.com/","https://other.example/","https://example.com/login/","https://example.com/?x=1"]:
        with pytest.raises(ValueError):validate_config({"origin":"https://example.com","urls":[u]})
def test_editorial_and_link_evidence():
    p={"url":"https://example.com/","status":"ok","dom":{"experience":[{"years":15,"quote":"15 Jahre Erfahrung"}],"links":["https://example.com/broken"]}}
    q={"url":"https://example.com/about/","status":"ok","dom":{"experience":[{"years":19,"quote":"19 Jahre Erfahrung"}],"links":[]}}
    r={"url":"https://example.com/broken","status":"failed","http_status":404}
    f=cross_findings([p,q,r]);assert {x["rule"] for x in f}=={"experience-consistency","sampled-broken-link"}
    assert "15 Jahre" in next(x for x in f if x["rule"]=="experience-consistency")["evidence"]
def test_export(tmp_path):
    f=make(evidence="<script>alert(1)</script>")
    r=report([f],[]);r.update(schema="test",finished="now",seconds=1,pages=[],errors=[])
    write_report(r,tmp_path/"index.html");write_csv(r,tmp_path/"tickets.csv")
    assert "&lt;script&gt;" in (tmp_path/"index.html").read_text()
    assert f["id"] in (tmp_path/"tickets.csv").read_text(encoding="utf-8-sig")

def test_link_recovery_requires_target_observation():
    f=make(rule="sampled-broken-link")
    coverage=["https://example.com/|desktop|sampled-broken-link"]
    old=report([f],coverage);old["pages"]=[{"http_status":404}]
    new=report([],coverage);new["pages"]=[{"http_status":403}]
    assert compare(old,new)["uncomparable"]==[f]
    new["pages"]=[{"http_status":200}]
    assert compare(old,new)["not_observed_again"]==[f]
