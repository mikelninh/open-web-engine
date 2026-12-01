# Live learning evidence — 2026-12-01

## Model-assisted public navigation

Both trials use the imported original engine and real Chromium on GitHub Actions. The model receives only the natural-language target title and numbered observed same-origin titled links. The independent HTTP reference supplies title, price and required detail URL to the contract and evaluator. The engine executes and rechecks the exact result. The model does not receive expected price or the oracle's target URL. A failed initial task is not counted as a replay.

| Metric | Qwen2.5 0.5B | Qwen2.5 1.5B |
|---|---:|---:|
| Original fresh cases | 4/10 | 9/10 |
| Additional untouched cases | Not run | 7/10 |
| All fresh cases | 4/10 | 16/20 |
| Verified exact-task replays | 4/4 | 16/16 |
| Cold model calls | 10 | 20 |
| Warm model calls | 0 | 0 |
| Reference errors | 0 | 0 |

- [0.5B run](https://github.com/mikelninh/open-web-engine/actions/runs/46652884430), commit 56cca34ac3e83504bf1e15a4b91af88797d2444b, model revision 7ae557604adf67be50417f59c2c2f167def9a775.
- [1.5B run](https://github.com/mikelninh/open-web-engine/actions/runs/46653447542), commit f8136895a1b37b4ab2df5817b43637d26ec425ba, model revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306.

Both workflows report failure because the all-cases-pass criterion was deliberately not met. Download the raw result artifacts from the run pages. No paid inference API was used. The repeated cases are exact-task reuse, not generalisation to unseen goals; the additional ten cases test fresh model decisions on the same website, not across domains.

## Source and regression gate

[Network validation run](https://github.com/mikelninh/open-web-engine/actions/runs/46654505373), commit 6ba3f97cbaa056c070958b99df6a436c1d1f32d4:

- All 31 critical runtime, benchmark, test, corpus and build files matched the original release archive Git blob hashes at import.
- 31 regression tests passed (including previously blocked browser navigation tests).
- 6 public fetch checks passed: static and browser extraction, across three sites.
- Frozen Books100 references: 100 ready, 100 agent cases not executed during preflight.
- Controlled Chromium transfer benchmark: 50/50 passed, 45 transfers, 10 deterministic planner calls, three concurrent tasks, 12.469 seconds wall time.
- Docker build failed because Playwright's bundled Node binary requires libatomic.so.1. Fix committed in 3d8f92cdd58000700f19c27acbc6d34b5eed4828; [rerun](https://github.com/mikelninh/open-web-engine/actions/runs/46655010087).

This closes the local browser-navigation environment blocker but does not establish a secure public backend or production parity. Earlier TinyFish Fetch smoke tests returned all three public pages; no matched paid agent run has been completed.

## Next experimental design

1. Compare model decisions with a deterministic exact-title router. Use the model for genuinely ambiguous or multi-step goals, not trivial exact matches.
2. Build the unrestricted natural-language Books100 evaluation with exact price/page evidence (separate from these contract-assisted navigation tests).
3. Extend the task corpus across independent public websites, and validate parameterised workflow reuse on new inputs and changed layouts.
4. Run paired TinyFish agent experiments with identical goals, frozen graders, failure denominators and cost measurements.
5. Keep the public backend closed until isolation, DNS rebinding/redirect egress controls, rate limits, credentials and persistence receive a security review.
