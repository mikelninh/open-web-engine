# Scout pilot evidence

Live run [46772016503](https://github.com/mikelninh/open-web-engine/actions/runs/46772016503), 2026-12-01 23:41 UTC (2026-12-02 00:41 CET):
- Three product tests passed, including synthetic capture/shortlist/change-detection, a desktop/mobile-width UI test, and installed Chromium extension workspace session transfer. The browser toolbar's activeTab gesture itself was not automated.
- One public Gewobag listing page: 20 visible offer links, 20 parsed cards, 20 source-link/title/evidence checks passed, zero rejected cards. These checks do not independently establish final rent, eligibility or availability.
- One live Arbeitnow API page: 300 feed records, 33 Berlin candidates rendered. Vacancy status requires checking the employer/provider.
- Zero model inference calls or applications submitted. No payments.

[Public page smoke](https://github.com/mikelninh/open-web-engine/actions/runs/46772239060) passed the hosted HTML and live job API/CORS checks. [Public preview](https://mikelninh.github.io/open-web-scout/) is deployed under a new isolated directory in the existing GitHub Pages repository; no existing portfolio files changed. Use the private extension workspace for durable snapshots.

These are product/data retrieval tests, not evidence that a person obtained housing or employment. The housing adapter covers one provider, desktop extension installation is manual, and Change Scout is user-triggered (synthetic change test passed), not continuous monitoring. No real pilot participants, viewings, interviews, contracts or revenue yet. [Outcome tracker](https://github.com/mikelninh/open-web-engine/issues/2). No user fees until a lawful, demonstrably valuable service has been established.
