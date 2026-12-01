from benchmarks.books100 import cases, parse_listing, preflight, score

def test_corpus_and_independent_oracle():
    rows=cases(); assert len(rows)==100 and sum(c['kind']=='detail' for c in rows)==50
    subset=rows[:20]; url=subset[0]['url']
    def fixture(changed=False):
        return ''.join(f'<article class="product_pod"><h3><a href="/catalogue/book-{i}/index.html">Book {i}</a></h3><p class="price_color">{("£99.99" if i==1 and changed else c["expected_price"])}</p></article>' for i,c in enumerate(subset,1))
    assert len(parse_listing(fixture(),url))==20
    result=preflight(subset,lambda _:fixture());assert all(o['status']=='ready' for o in result)
    c,o=subset[1],result[1]
    r={'status':'evidence_matched','answer':c['expected_price'],'sources':[{'url':o['required_url'],'quote':c['expected_price']}]}
    assert score(c,o,r)=='passed'
    r['sources'][0]['url']=url;assert score(c,o,r)=='wrong_or_missing_evidence'
    r['sources'][0]['url']=o['required_url'];r['answer']='£0.00';assert score(c,o,r)=='wrong_answer'
    assert preflight(subset,lambda _:fixture(True))[0]['status']=='reference_changed_or_ambiguous'
    def fail(_):raise RuntimeError('no network')
    assert all(o['status']=='oracle_unavailable' for o in preflight(subset,fail))
