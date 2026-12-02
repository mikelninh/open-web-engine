from guardian.gate import assess
from guardian.audit import finding

def report(fs,coverage=None,errors=None):
    return {"profile":{"urls":["fixture://test"]},"findings":fs,"coverage":coverage if coverage is not None else ["fixture://test|desktop|axe-button-name"],"errors":errors or []}
def defect(level="critical",evidence="old"):
    return finding("axe-button-name","fixture://test","desktop",level,"Unnamed button",evidence,"Review","Dev")
def test_new_high_blocks():assert assess(report([]),report([defect()]))["decision"]=="block"
def test_fixed_passes():assert assess(report([defect()]),report([]))["decision"]=="pass"
def test_missing_coverage_not_pass():assert assess(report([defect()]),report([],[]))["decision"]=="review_required"
def test_error_not_pass():assert assess(report([]),report([],errors=["timeout"]))["decision"]=="review_required"
def test_existing_not_new():assert assess(report([defect()]),report([defect()]))["decision"]=="pass"
def test_changed_high_blocks():assert assess(report([defect()]),report([defect(evidence="worse")]))["decision"]=="block"
