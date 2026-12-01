# Open Web Engine

**Learn once. Act again.**

An experimental open-source, self-hostable web execution engine with verified workflow memory, replay and repair. Target: a credible alternative to TinyFish, measured on reproducible tasks.

## Repository status

This is the public bootstrap, not the complete release candidate. The existing Books100 release archive and Git bundle remain separate; import the tested source before enabling an engine deployment. No live agent score or production-readiness claim is made here.

## Evidence gates

1. Network-enabled browser and HTTP smoke tests.
2. Import the existing Python engine and run its complete regression suite.
3. Execute Books100 using a real model and independently grade results, including URL evidence.
4. Evaluate on diverse public websites, compare cold and warm runs, and compare with TinyFish on matched tasks.
5. Audit security, resource budgets and browser isolation before public service deployment.

## Development principles

- Store verified actions, not memorised answers.
- Recheck results on every replay.
- Fail closed on unsafe or ambiguous operations.
- Separate controlled fixtures, live deterministic baselines and autonomous agent results.
- Never count a blocked or unexecuted case as successful.

MIT licence. Experimental; do not expose an unrestricted browser endpoint publicly.
