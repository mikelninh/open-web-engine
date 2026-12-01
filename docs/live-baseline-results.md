# Public-web deterministic baseline — 2026-12-01

[GitHub Actions run 46651226667](https://github.com/mikelninh/open-web-engine/actions/runs/46651226667), workflow source commit `cb09090050731f137bc4e6a05ff203eb9417a4fd`.

The workflow completed successfully. Raw JSON is available as the run artifact **books100-live-baseline** (artifact ID 15488364673; GitHub retention applies).

| Metric | Observed |
|---|---:|
| Planned | 100 |
| Executed | 100 |
| Passed | 100 |
| Not executed | 0 |
| Reference errors | 0 |
| Listing extraction cases passed | 50 |
| Detail navigation cases passed | 50 |
| Median timed case | 0.386 s |
| 95th percentile timed case (nearest rank) | 0.467 s |
| Sum of timed case durations | 33.33 s |

Timing statistics were calculated from the 100 per-case seconds values in the job log. They exclude dependency installation, browser startup, reference HTTP retrieval, and the intentional inter-case delay.

## Scope

All tasks use the public Books to Scrape sandbox. The independent HTTP parser constructs contemporaneous references. Chromium then extracts or navigates and extracts the corresponding listing/detail fields. Titles, prices and exact source URLs are checked. The browser baseline has hard-coded selectors and no LLM, learned workflow or autonomous planner. The reference and observed content are drawn from the same website, not independently authoritative real-world prices.

This is evidence that the remote runner and deterministic browser execution work. It is not a score for the full Open Web Engine agent, generalisation across unseen websites, or a head-to-head TinyFish benchmark. No competitive superiority or paid-provider savings are implied.

## Next gate

Import the complete previously tested release source, run all regressions remotely, then run budget-limited autonomous Books100 cold/warm tests using an actual model endpoint and frozen evaluator. Track progress in [issue #1](https://github.com/mikelninh/open-web-engine/issues/1).
