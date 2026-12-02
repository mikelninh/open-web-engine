# Agency usefulness pilot

## What we have already demonstrated
- Real initial audit of five Brettingham pages, ten viewport observations, 21 findings/review hints. Human verification remains necessary.
- Controlled reproduction: 10 menu-name findings disappear after a minimal correction; deliberately introduced regression triggers a block.
- Matched comparison of axe alone against axe plus an explicit navigation journey, using authored synthetic cases. This tests incremental coverage, not a comparison with Brettingham's unknown current QA stack.

## What Christopher's team needs to demonstrate
Choose an approved staging site and a real release with an existing QA checklist. Ask a developer who did not author Guardian to plant or select defects independently (include clean controls). Keep the answer key hidden until both methods finish. Randomise the order or use two equivalent sets to minimise learning effects. Compare existing QA vs existing QA + Guardian, including setup, review, false-positive triage and ticket handoff.

Track:
- Setup minutes and repeat-run total human minutes.
- Verified actionable defects found / known defects; misses by impact.
- False positives and duplicate tickets.
- Time to confirm repair and detect regression.
- Whether team voluntarily uses the tool again on a second release.

Gate: target >=50% lower repeat human effort without additional missed high-impact defects; no unreviewed deployment decisions. Report initial setup separately. Small pilot uncertainty; no savings or revenue claims before measurement.

No new public scans without owner consent; no credentials or internal reports in public repo. Private CI only for client staging. No fees before value is demonstrated.
