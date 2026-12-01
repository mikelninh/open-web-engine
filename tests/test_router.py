from owe.router import choose_route
from owe.engine import Task, Store, Action, run_task
import pytest

URL="https://example.com/"
GOAL="Open the link titled 'Field Notes'."
def link(title="Field Notes",href="/notes",visible=True,download=False,**kw):
    return {"tag":"A","title":title,"text":title,"href":href,"visible":visible,"download":download,**kw}
def choose(elements,goal=GOAL,trace=None,url=URL):
    return choose_route(goal,URL,{"url":url,"elements":elements},trace or [])

def test_exact_visible():
    d=choose([link(),link("Other")]);assert d.action.value==URL+"notes"
    assert d.reason=="unique_exact_visible_link"

@pytest.mark.parametrize("elements,reason",[
    ([link(),link()],"ambiguous_exact_link"),
    ([link(visible=False)],"missing_exact_link"),
    ([link("Field Notes extra")],"missing_exact_link"),
    ([link(href="https://other.example/notes")],"cross_origin_or_parameterized_link"),
    ([link(href="/notes?delete=true")],"cross_origin_or_parameterized_link"),
    ([link(href="/account/delete")],"action_like_link"),
    ([link(download=True)],"unsupported_link"),
    ([link(href="/%64elete")],"unsupported_link_encoding"),
    ([link(href="javascript:alert(1)")],"invalid_link"),
    ([link(href="/")],"already_attempted"),
])
def test_abstain(elements,reason):
    d=choose(elements);assert d.action is None and d.reason==reason

def test_full_intent_and_trace():
    assert choose([link()],GOAL+" Then submit a form.").reason=="unsupported_intent"
    assert choose([link()],trace=[{"navigation_url":URL+"notes"}]).reason=="already_attempted"
    assert choose([link()],url="https://other.example/").reason=="unexpected_origin"
    assert choose([link()],goal="Open the link titled __import__('os').").action is None

class Fixture:
    def __init__(self,url):self.url=url
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def snapshot(self):return {"url":self.url,"elements":[link()]}
    def step(self,a):self.url=a.value
    def verify(self,c):
        if self.url!=URL+"notes":raise ValueError("not there")
        return {"data":{"title":"Field Notes"},"evidence":{"url":self.url}}

def task(routing="hybrid"):
    return Task.model_validate({"url":URL,"goal":GOAL,"routing":routing,
        "max_steps":1,"contract":{"selector":"h1","contains":"Field Notes","fields":{"title":"h1"},"expected":{"title":"Field Notes"}}})

def test_memory_before_router_and_counting(tmp_path):
    store=Store(tmp_path/"s.db")
    no_model=lambda *args:pytest.fail("unexpected model call")
    cold=run_task(task(),store,planner=no_model,browser_factory=Fixture)
    warm=run_task(task(),Store(store.path),planner=no_model,browser_factory=Fixture)
    assert (cold["status"],cold["model_calls"],cold["deterministic_actions"],cold["routing_calls"])==("succeeded",0,1,1)
    assert (warm["mode"],warm["model_calls"],warm["deterministic_actions"],warm["routing_calls"])==("replay",0,0,0)

def test_model_only_control(tmp_path):
    r=run_task(task("model_only"),Store(tmp_path/"s.db"),planner=lambda *a:Action(op="goto",value=URL+"notes"),browser_factory=Fixture)
    assert (r["status"],r["model_calls"],r["routing_calls"])==("succeeded",1,0)

def test_ambiguous_intent_fallback(tmp_path):
    class Ambiguous(Fixture):
        def snapshot(self):return {"url":self.url,"elements":[link(),link(href="/other")]}
    r=run_task(task(),Store(tmp_path/"s.db"),planner=lambda *a:Action(op="goto",value=URL+"notes"),browser_factory=Ambiguous)
    assert (r["status"],r["model_calls"],r["deterministic_actions"])==("succeeded",1,0)
    assert any(e.get("reason")=="ambiguous_exact_link" for e in r["events"])

def test_wrong_route_does_not_promote_skill(tmp_path):
    class Wrong(Fixture):
        def snapshot(self):return {"url":self.url,"elements":[link(href="/wrong")]}
    store=Store(tmp_path/"s.db")
    r=run_task(task(),store,planner=lambda *a:pytest.fail("bounded one-step task"),browser_factory=Wrong)
    assert r["status"]=="failed" and store.list()==[]

def test_failed_verification_falls_back_when_budget_remains(tmp_path):
    class Wrong(Fixture):
        def snapshot(self):return {"url":self.url,"elements":[link(href="/wrong")]}
    t=task();t.max_steps=2
    r=run_task(t,Store(tmp_path/"s.db"),planner=lambda *a:Action(op="goto",value=URL+"notes"),browser_factory=Wrong)
    assert (r["status"],r["model_calls"],r["deterministic_actions"])==("succeeded",1,1)
