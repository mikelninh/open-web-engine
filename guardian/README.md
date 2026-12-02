# Guardian · recurring website quality

A read-only, deterministic website quality service for agency teams. The initial public sample uses five explicit Brettingham URLs. No accounts, submissions, security probing, broad crawling, third-party network requests, or model calls. The browser blocks XHR/fetch and external resources, so normal rendering may differ; manually confirm findings. Check robots policy first, stop on policy errors. Do not schedule recurring third-party checks until the site owner agrees.

Run on authorised sites only, on a private runner for client work. The sample GitHub Actions workflow produces HTML review inbox, JSON evidence, and CSV tickets. No client data or credentials should enter this public repository.

Local:
```bash
pip install httpx playwright pytest
playwright install chromium
npm install --prefix /tmp/guardian-axe --ignore-scripts axe-core@4.10.3
python -m guardian.audit --config guardian/brettingham.json --axe /tmp/guardian-axe/node_modules/axe-core/axe.min.js
```
For a second comparable run, save the first report.json and pass --baseline /path/to/old/report.json. Only checks observed in both runs can be classified as new/changed/not observed again. Absence is not a verified fix. Incomplete axe rules remain manual review. Metadata and editorial consistency are review suggestions, not compliance failures. Automated axe checks are a subset of WCAG, not certification. No performance or time savings claims from runner latency.

Pilot with Christopher: use one approved site and one existing human audit. Freeze identical URLs and scope. Time manual review and Guardian-assisted review (including verification and false-positive correction). Record true findings, misses, precision, review minutes and accepted tickets. Target ≥50% less review time with no increase in missed high-priority defects; measure, don't assume. Once approved, run in private CI before releases and on an agreed schedule. Export CSV to existing ticket tooling; human signs off. Test recurring value only after two comparable real runs. No new hosting or paid inference required.

## Repeat on demand

The public sample has run once. Further public sample workflow runs require explicit owner approval via the `authorised` dispatch input. For a compatible regression report, supply the previous run ID in `baseline_run_id`; the workflow downloads its own retained artifact and compares the two. For private client projects, use a private repository and an owner-approved schedule. A missing target or HTTP 403 is not evidence that a broken link was fixed.

## Release gate

Run `python -m guardian.gate previous.json candidate.json --out gate.json`. Exit 1 blocks new or changed high-impact findings; exit 2 requests human review for incomplete coverage/errors; exit 0 means no observed new high-impact regression, not compliance certification. The controlled `guardian.release_proof` reproduces the observed shared-menu problem with synthetic HTML and verifies the proposed accessible-name correction and a deliberate regression. It never visits the client's site.
