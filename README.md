# Open Web Engine

**Learn once. Act again.**

An experimental MIT-licensed, self-hostable web execution engine with verified workflow memory, replay and repair. Target: a credible alternative to TinyFish, measured on reproducible tasks.

## Three scouts: Berlin outcome pilot

[Try the public preview](https://mikelninh.github.io/open-web-scout/) · [Setup and pilot guide](public/scout/README.md) · [10-person outcome tracker](https://github.com/mikelninh/open-web-engine/issues/2).

Free, no payment or telemetry. Home Scout uses a user-triggered capture of one supported landlord site; Job Scout filters Arbeitnow's first public feed page; Change Scout compares explicitly saved snapshots. These are decision-support tools, not guaranteed home/job acquisition.

## Free browser skills pilot

[Try the desktop Chrome/Edge preview](extension/README.md): local page extraction, CSV export, private field replay, manual comparison and optional feedback. No API key, account or backend. [Passing extraction and export tests](https://github.com/mikelninh/open-web-engine/actions/runs/46768066956). Store installation, live user testing, shared skill registry and paid scheduling remain future work.

## Evidence

| Experiment | Fresh success | Verified replay |
|---|---:|---:|
| [Deterministic public browser baseline](https://github.com/mikelninh/open-web-engine/actions/runs/46651226667) | 100/100 | Not measured |
| [Qwen2.5 0.5B link selection](https://github.com/mikelninh/open-web-engine/actions/runs/46652884430) | 4/10 | 4/4, zero model calls |
| [Qwen2.5 1.5B link selection](https://github.com/mikelninh/open-web-engine/actions/runs/46653447542) | 16/20 | 16/16, zero model calls |

The larger model solved 9/10 original cases and 7/10 additional cases. Both model workflows correctly failed their all-cases-pass gates. These are narrow, contract-assisted navigation tests on Books to Scrape, not a general-purpose autonomous-agent benchmark or a matched TinyFish comparison.

[Evidence ledger](docs/live-baseline-results.md) · [Cloud regression run](https://github.com/mikelninh/open-web-engine/actions/runs/46654505373) · [Release gate tracker](https://github.com/mikelninh/open-web-engine/issues/1)

## Hybrid routing (new)

The engine defaults to a memory-first, conservative hybrid planner. Exact-task replay and eligible semantic transfer precede deterministic routing; unsupported or ambiguous intents invoke the configured model. All paths must satisfy the verification contract.

- Example supported goal: `Open the detail page for the book titled 'A Light in the Attic'.`
- Use `routing: "model_only"` for model ablations.
- Inspect `routing_calls`, `deterministic_actions`, `model_calls`, and route reasons in the result.
- [Policy, limitations and live experiments](docs/hybrid-routing.md)

The router's current grammar is intentionally narrow. It is not a general language interpreter or a security boundary.

## Run privately

Python 3.12 recommended.

```bash
git clone https://github.com/mikelninh/open-web-engine.git
cd open-web-engine
pip install -r requirements.txt
playwright install chromium
OWE_ENABLE_LAB=1 uvicorn owe.api:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Select Run offline lab, repeat, then Change lab DOM. The standalone learning lab is also in public/index.html. For Windows PowerShell, set the environment variable with `$env:OWE_ENABLE_LAB="1"` before launching Uvicorn.

For public-web runs, set the explicit origin allowlist (including port), e.g. `OWE_ALLOWED_ORIGINS=https://books.toscrape.com:443`. To enable model-backed planning, configure `OWE_LLM_URL`, `OWE_LLM_MODEL`, and `OWE_LLM_KEY` locally. Never commit credentials. Search requires a configured SearXNG instance.

For Docker, set configuration in an untracked .env file and run `docker compose up --build`; the provided compose file binds the service to localhost. Do not expose it publicly.

## Reproduce

```bash
python -m pytest -q
python -m benchmarks.live_baseline
python -m benchmarks.live_fetch --require-pass
python -m benchmarks.books100 --limit 100 --require-pass
python -m benchmarks.transfer_suite --workers 3 --require-pass
```

The Books100 command above performs reference preflight only; model calls require explicit --execute and a configured model endpoint. The CPU model experiments are separate GitHub Actions workflows; no paid inference API is used by those workflows.

## Status

The runtime, original regression tests, frozen Books100 corpus, container configuration, and standalone playground have been imported from the previous release archive (31 critical files verified byte-for-byte using Git blob IDs). Historical raw fixture artifacts and all prior prose documentation are not yet imported. Security review, broad autonomous benchmarks, multi-tenant isolation, persistent hosted deployment and matched TinyFish agent evaluation are still outstanding.

## Development principles

- Store verified actions, not memorised answers.
- Recheck results on every replay.
- Fail closed on unsafe or ambiguous operations.
- Distinguish deterministic, contract-assisted and general autonomous results.
- Never count a blocked or unexecuted case as successful.

MIT licence. Experimental single-operator software; do not expose an unrestricted browser endpoint publicly.
