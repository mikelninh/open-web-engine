# Hybrid intelligence: memory, rules, model

## Implemented

`Task.routing` defaults to `hybrid`. Existing exact-task replay and eligible semantic transfer are attempted before adaptive planning. The adaptive loop checks the contract, then invokes a conservative router, then the configured model if the router abstains. Explicit provided plans remain supported.

The first router recognizes exactly these two bounded goal grammars:

- `Open the link titled 'Field Notes'.`
- `Open the detail page for the book titled 'A Light in the Attic'.`

It considers only uniquely matching visible anchor elements, uses exact normalized title or text matching, and rejects downloads, cross-origin and parameterized links, encoded URLs, obvious action-like path segments, self-navigation and previously attempted destinations. The book-specific grammar also requires a product detail URL shape. The model receives no hidden answer from the router; the router has no contract parameter. Unknown or ambiguous goals route to the configured planner rather than guessing.

The browser's existing operator allowlist and verification policy still apply. The router is not a security sandbox: arbitrary GET endpoints can have side effects, and the engine's full egress isolation and DNS-rebinding protection need separate hardening before public deployment.

## Measurement

Results expose `model_calls`, `deterministic_actions`, `routing_calls` and route/action events. `model_calls` counts attempted planner invocations, including a failed call, rather than guaranteed successful inference. Replay bypasses adaptive routing. Set `routing: "model_only"` for model comparison; set `use_skill: false` and `learn: false` for no-memory ablations.

- [Corrected router tests + 100-task live exact-route/replay trial](https://github.com/mikelninh/open-web-engine/actions/runs/46690654373). In this trial, fallback requests explicitly fail because no model is installed. No real inference calls.
- [Mixed live trial: exact book links, paraphrased book goals with Qwen2.5-1.5B fallback, next-page links on Quotes to Scrape](https://github.com/mikelninh/open-web-engine/actions/runs/46690933568).
- [Full network regression, reference validation, transfer and container gate](https://github.com/mikelninh/open-web-engine/actions/runs/46690654405).

Both new live suites use separately fetched HTTP references, exact observed fields and final URL verification. They do not measure unrestricted general-purpose planning or matched TinyFish parity. The 100-book trial contains the prior twenty navigation tasks plus eighty additional catalogue positions. The mixed trial deliberately varies goal wording and uses a second public sandbox, but is still narrow. Failures and unavailable references remain in the denominator.

## Next architecture gate

Use structured intent from an actual language parser, with a grammar-based fallback; expand rule coverage without weakening verification; learn parameterized workflows on unseen inputs and sites; evaluate route confidence and resource budgets across diverse domains. Keep matched TinyFish comparison and public service security as separate gates.
