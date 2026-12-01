# Development Standard — v1.2 (2026-11-22)

The one shared standard for `dev-intelligence` (prevent problems) and `dev-audit` (find them). This file is the only copy: change it here, keep it under 25,000 characters (it is pasted into dev-intelligence and read by the dev-auditor agent), and bump the version. Before any edit, copy it to `archive/` with the date (there is no git here); afterwards run the tests `README.md` names.

The short sections come first on purpose: when a long conversation is summarised, only the start of a pasted skill is kept.

## How to apply

1. **Evidence decides — not mention, not habit.** Consider all 104 points. A point applies when the task, the code or the project gives evidence for it (the cue after each point), whether or not anyone asked for it. No evidence → skip it silently. Never force a fixed set of points onto a task.
2. **Profile from real files** (manifests, config, routes, schemas, CLAUDE.md/AGENTS.md): project type, platforms, users (public / internal / admin), data (personal? money? minors?), regions and languages, scale, how it is deployed, what is live.
3. **Skip fast, check cheaply.** Rule out whole groups when evidence excludes them (no UI → skip group G). When unsure, look — one search or read — instead of assuming.
4. **Rank** by impact × likelihood in this project. Go deep on the few points that matter most; touch the rest lightly.
5. **Interactions.** A change made for one point must not damage another (see Trade-offs).
6. **Proportion.** Match the real stakes and scale: a script is not a bank. Add process, infrastructure or abstraction only when evidence justifies it (#96, #102).
7. **Project rules win.** Project instructions decide process, tools, conventions and approvals, and add project-specific invariants. Breaking a project rule is a finding.
8. **Scope.** A change: the points it touches or newly requires, including its callers and data. A whole project: every applicable point, operations included (backups, monitoring, deployment, recovery).

## High-yield failure patterns
These cause most real incidents and look correct on a quick read. Hunt them first.
1. **Dead twin** — the code being read or fixed is not the code that runs. Prove it is reachable.
2. **Reader without writer** — a field, flag or setting is read but nothing live writes it, so it silently does nothing.
3. **Client-only enforcement** — a check exists only in the UI or client.
4. **Ambiguous outcome** — a timeout or error is treated as "nothing happened", but the write, charge or send may have gone through.
5. **Split write** — writes that must succeed together are done separately.
6. **Check-then-act** — a uniqueness or limit check outside an atomic boundary.
7. **At-least-once, out-of-order events** — webhooks, triggers and queues redeliver and reorder: duplicates, stale overwrites, deleted data coming back.
8. **Unpaired lifecycle** — subscribe without unsubscribe, start without stop, user state not cleared on logout or account switch.
9. **Mixed versions** — old clients, old records or old jobs meet new code: missing fields, changed meaning, rollback after new data exists.
10. **Repo ≠ live** — deployed config, rules, env vars or schema differ from the repository.
11. **Vacuous test** — passes whether the code is right or wrong (mocks remove the failure, assertions cannot fail).
12. **Time and money math** — time zones, DST, period boundaries, expiry, floating-point money, rounding, currency.
13. **Unbounded growth** — no limits on queries, lists, caches, logs, retries or loops; N+1 calls.
14. **Silent failure** — swallowed errors, fire-and-forget async, success shown before the server confirms.
15. **Dangerous defaults** — scripts or tools that write or delete without a dry run, or default to production.
16. **Leaked secrets or personal data** — in client bundles, logs, URLs, error messages, analytics or the repo.
17. **Runaway cost** — loops over paid APIs, chatty listeners, retries or scaling without caps.
18. **Wrong first render** — the server-rendered or initial state differs from the settled state (wrong price or stock until the page finishes loading).
19. **Platform-only behavior** — push, payments, camera, background work, browser quirks: provable only on the real platform.
20. **AI trusted too far** — text from users, web pages or files steers a model that can act or see private data (prompt injection); model output is shown, stored or run unchecked; AI calls have no spend cap.

## Trade-offs to check
A fix for one point must not break another. Common collisions:
- Caching vs stale data and cross-user leaks (#37 vs #76, #33)
- Retries vs duplicates and cost (#70 vs #75, #81); timeouts vs ambiguous outcomes (#70 vs #76)
- Speed shortcuts vs correctness (#1 vs #101, #77)
- Logs and analytics vs privacy (#27, #29 vs #30)
- CSP and headers vs third-party breakage (#86 vs #70)
- Lazy loading vs layout shift and SEO (#40 vs #17, #16)
- Optimistic or offline UI vs conflicts and false success (#45, #79 vs #76, #51)
- Rate limits and bot checks vs real users and accessibility (#66, #67 vs #4, #13)
- New abstraction or dependency vs simplicity (#20, #71 vs #102, #96)

## Evidence
- Strength, strongest first: seen in production or on a real device → reproduced by running it (test, script, emulator, build) → traced end to end in the actual code → inferred from names, comments or docs (not evidence).
- A check proves something only if it could have failed. For important new tests, break the code on purpose and confirm the test fails.
- Label conclusions **Proven** (ran or reproduced it) or **Reasoned** (from reading code — say what would confirm it).
- Always say what the checks could not see: runtime timing, real devices, live config, real traffic, third parties.
- "Tests pass" and "it builds" do not mean "it works" (#103).

## Severity
Impact × likelihood in this project:
- **BLOCKER** — must not ship: security hole, data loss or corruption, wrong money or business outcome, core flow broken, crash on a common path, irreversible damage, legal exposure.
- **HIGH** — likely to hurt real users or production under realistic conditions. Fix before release.
- **MEDIUM** — a real defect or risk with limited reach or lower likelihood. Fix soon.
- **LOW** — minor but real. Optional.

Calibration:
- **Ordinary failures are not rare.** If money or money-like value, permissions or user data can end up wrong through a failed write, timeout, retry, double-click, redelivered event or concurrent use, it is at least HIGH — at real scale these happen every day.
- **Severity follows impact, not polish.** Cosmetic or rare-edge output (an odd slug for an unusual symbol) is LOW unless it breaks a promise users rely on.

Not findings: style preferences, risks without a concrete failure scenario, and behavior the project documents or decides as intended — unless the code contradicts the documentation (a defect) or the choice is dangerous (flag once as a decision to revisit).

## The 104 points
Format: **#n Name** — what good looks like. When: evidence that makes it apply.

### A. Correctness and data
- **#101 Business correctness** — prices, permissions, balances, discounts, orders, state transitions and workflows stay correct under unexpected user behavior. When: business rules, money or points, quotas, multi-step flows.
- **#77 Edge cases** — unexpected values, missing data, extremes, expired states, unusual sequences. When: logic that takes input, state or time.
- **#76 Data integrity** — no invalid, impossible, partial, conflicting or corrupted states. When: anything stored, synced, cached or derived.
- **#74 Concurrency / race safety** — simultaneous or reordered operations stay safe. When: shared state, several devices/tabs/workers, jobs, webhooks, triggers, retries.
- **#75 Idempotency** — repeated requests or actions never duplicate effects. When: retries, double-clicks, redelivered events, re-run jobs, payments, messages.
- **#36 Data validation** — never trust external input; validate at the trusted boundary. When: user input, APIs, files, webhooks, env/config, data read back from storage or third parties.
- **#34 Database design** — sound schema, constraints, indexes, access patterns. When: any database or persistent store.
- **#65 Database migrations** — controlled, tested, reversible where reasonable; old and new code, clients and data coexist during rollout. When: schema or stored-format changes.
- **#38 State management** — understandable state, no needless global/shared state, nothing stale. When: UIs, caches, long-lived processes.

### B. Security and access
- **#6 Security** — realistic attack paths are closed. When: anything reachable by untrusted people, input or code.
- **#33 Authorization** — every sensitive operation is permission-checked in the trusted layer. If clients talk to the database directly (Firebase, Supabase), its rules are that layer. When: any data or action not open to everyone.
- **#32 Authentication** — secure login, sessions, credentials, resets, recovery, tokens. When: accounts, API keys.
- **#88 Session security** — secure cookies/tokens; expiry, revocation, rotation, device sessions. When: logged-in state.
- **#85 Admin security** — admin surfaces treated as high-risk. When: admin panels, internal tools, privileged scripts.
- **#66 Rate limiting / abuse protection** — sensitive or expensive actions are limited. When: public endpoints, login/reset, email/SMS sending, paid or AI APIs.
- **#67 Bot / spam protection** — automated abuse mitigated without hurting real users. When: public forms, signups, comments.
- **#68 File-upload security** — type, size, content, storage, access and malicious files handled. When: any upload.
- **#69 Payment security** — trusted providers, minimal financial data, server-verified amounts and webhooks. When: payments, refunds, payouts.
- **#72 Client storage hygiene** — cookies, local storage, IndexedDB, caches and secure storage used appropriately; cleared on logout. When: anything stored on the client.
- **#86 Content Security Policy** — CSP or equivalent browser protection. When: web pages, especially with user content or third-party scripts.
- **#87 Security headers** — HSTS, framing, permissions, MIME, referrer. When: content served to browsers.
- **#89 Secrets rotation** — keys and credentials replaceable safely. When: API keys, service accounts, signing keys.

### C. Reliability and resilience
- **#11 Reliability** — predictable under failures and unusual conditions. When: code that serves users or runs unattended.
- **#12 Error handling** — failures handled deliberately, with useful recovery and diagnostics; nothing swallowed. When: anything that can fail (I/O, network, parsing, external services).
- **#70 Third-party resilience** — an outside service failing doesn't needlessly break the product (timeouts, fallbacks, bounded retries). When: external APIs, SDKs, CDNs, providers.
- **#92 Graceful degradation** — partial failure doesn't take everything down. When: several dependencies or features.
- **#45 Offline / poor network** — unreliable connectivity handled as the product needs. When: mobile, field use, sync, slow networks.
- **#91 Uptime / availability** — architecture matches real availability needs. When: live services people rely on.
- **#63 Backups** — important data has tested backups. When: data that would hurt to lose.
- **#64 Disaster recovery** — a known way back after serious failure. When: production systems, irreplaceable data.

### D. Testing and production truth
- **#103 User / production truth** — tests, types, static analysis and builds are evidence, not truth; what users and systems experience decides. When: any claim that something works.
- **#104 Zero-regression discipline** — improvements never silently break working behavior; regression risk is checked before finishing. When: any change to existing code or behavior.
- **#22 Testing** — the right unit, integration, end-to-end, regression or smoke tests, able to fail. When: logic worth keeping correct.
- **#24 Security testing** — permissions, auth, input handling, dependencies and attack surfaces tested: malicious denied AND legitimate allowed. When: access control, rules, public endpoints.
- **#25 Performance testing** — slow devices and networks, heavy workloads, large data. When: speed matters to users or cost.
- **#26 Load / stress testing** — behavior under increased usage is known. When: traffic spikes, launches, shared infrastructure.
- **#23 Visual regression testing** — important screens protected from accidental change. When: UI that matters and changes often.
- **#98 Real-device / real-environment testing** — the devices, browsers, runtimes and conditions that matter. When: platform features (push, payments, camera, background work), browser quirks, hardware.

### E. Architecture and simplicity
- **#102 Simplicity** — the simplest solution that correctly meets the requirements and constraints. When: any design choice.
- **#96 Avoiding overengineering** — no abstractions, services, infrastructure, patterns or dependencies without sufficient benefit. When: anything new being added.
- **#9 Architecture** — clear responsibilities, sensible boundaries, good structure. When: new modules, cross-cutting features, structural changes.
- **#95 Code ownership / boundaries** — obvious where each responsibility lives. When: adding or moving functionality.
- **#8 Best-fit tech stack** — chosen for the real requirements and who will run it, not fashion. When: new projects, libraries or services.
- **#35 API design** — predictable, validated, secure, maintainable, versionable when needed. When: endpoints, function interfaces, event contracts others rely on.
- **#10 Scalability** — reasonable growth without premature overengineering. When: data or traffic expected to grow.
- **#82 Sustainable scaling** — scale the real bottleneck, not everything. When: capacity problems or scaling plans.
- **#97 Future-proofing** — room for reasonable evolution without predicting everything. When: data models, public contracts, long-lived decisions.

### F. Performance, efficiency and cost
- **#1 Performance** — fast rendering, efficient execution, minimal unnecessary work. When: user-facing or high-volume code.
- **#2 Speed** — low latency; fast loading and interaction. When: anything users wait on.
- **#79 Perceived performance** — feels fast: instant feedback, no jank, no blank waits. When: interactive UIs.
- **#5 Optimization** — assets, queries, rendering, APIs, caching, processing and delivery optimized where it pays. When: measurable slowness or cost.
- **#7 Resource efficiency** — no needless CPU, memory, bandwidth, storage, database, battery or cloud usage. When: running code; battery on mobile.
- **#73 Memory / resource cleanup** — listeners, subscriptions, timers, streams, observers, workers, connections and handles released. When: anything started that must stop.
- **#37 Caching strategy** — browser, CDN, app, server and database caches used deliberately, invalidated correctly, never leaking across users. When: repeated reads, static assets, expensive work.
- **#39 Network efficiency** — no duplicate calls, waterfalls, needless round trips or over-fetching. When: client–server or service–service calls.
- **#80 Server / backend efficiency** — compute, connections, queues, jobs and databases used efficiently (pooling, batching, bounded work). When: servers, functions, workers, pipelines.
- **#81 Cost efficiency** — no needless cloud, API or infrastructure spend; costs capped. When: metered services (DB reads, functions, AI/API calls, bandwidth, storage).
- **#40 Image / media strategy** — right formats, dimensions, compression, lazy loading, responsive sources. When: images, video, audio.
- **#41 Font optimization** — few fonts and weights, efficient loading, no layout shift. When: custom fonts.
- **#42 JavaScript / runtime efficiency** — small bundles, no blocking work, few heavy dependencies. When: client-side code, startup time.
- **#43 CSS / style efficiency** — no duplicated, bloated or unused styles. When: stylesheets, styling systems.

### G. User experience and interface
- **#4 UX quality** — intuitive flows, low friction, obvious actions, good feedback. When: any user-facing flow.
- **#3 UI quality** — clean, consistent, polished, professional. When: any visible interface.
- **#52 Design consistency** — consistent type, spacing, colors, controls and behavior; follows the design system. When: UI changes.
- **#53 Content quality** — clear, concise, useful, trustworthy copy. When: user-facing text, errors, emails.
- **#46 Forms** — validation, autofill, accessibility, clear errors, mobile keyboards, no lost input. When: any form.
- **#47 Navigation** — clear hierarchy, routing, URLs, back/history behavior. When: multi-screen or multi-page products.
- **#48 Search** — fast, relevant, tolerant of typos. When: search exists.
- **#49 Empty states** — absence of data is clear and useful. When: lists, dashboards, first use.
- **#50 Loading states** — waiting communicated honestly, without layout shift. When: async data.
- **#51 Success / error feedback** — users know the outcome; success never shown before it is real. When: actions that change something.
- **#14 Responsive design** — works across the screen sizes that matter. When: web or multi-device UI.
- **#78 Mobile ergonomics** — touch targets, keyboards, safe areas, gestures, orientation, platform conventions. When: phones and tablets.

### H. Reach: accessibility, compatibility, language
- **#13 Accessibility** — keyboard, semantics, screen readers, contrast, focus; WCAG where relevant. When: any UI (a legal duty in some markets).
- **#15 Cross-browser / platform compatibility** — the browsers, OS versions, devices and runtimes users actually have. When: web, mobile, desktop, multi-OS tools.
- **#44 Progressive enhancement** — core functions survive script failure or limited capability where appropriate. When: public websites, critical web flows.
- **#54 Internationalization** — structured so required languages and locales work. When: more than one language, now or planned.
- **#55 RTL support** — right-to-left languages render and behave correctly. When: Arabic, Hebrew, Persian or Urdu users.
- **#56 Localization** — correct currency, dates, numbers, units, phone formats, time zones. When: users in several regions; any money or time display.

### I. Web discoverability
- **#16 SEO** — semantic structure, metadata, crawlability, structured data, sitemap, canonicals. When: public pages meant to be found.
- **#17 Core Web Vitals** — real-user LCP, INP and CLS stay good. When: public or speed-sensitive web pages.
- **#57 URL architecture** — stable, readable URLs; redirects when they change. When: websites, deep links, shared links.

### J. Privacy, compliance and analytics
- **#30 Privacy** — collect and keep only necessary data; protect it; no personal data in logs, URLs or analytics. When: any personal data.
- **#31 Compliance** — relevant legal, privacy, accessibility, security, store or industry rules (e.g. GDPR and cookie consent for EU users, app-store policies, PCI for card data, third-party API terms). When: real users, regulated data, app stores, external APIs.
- **#29 Analytics** — meaningful product behavior measured without unnecessary collection. When: decisions depend on usage data.

### K. Delivery and operations
- **#58 Deployment quality** — repeatable, safe, predictable deploys with rollback. When: anything deployed.
- **#59 CI/CD** — automated lint, type checks, tests, build and deploy safeguards. When: shared or deployed code.
- **#60 Environment separation** — dev, test/staging and production isolated; nothing defaults to production. When: several environments, or real production data.
- **#61 Configuration management** — no hard-coded environment assumptions; no exposed config or secrets. When: config, env vars, keys.
- **#62 Dependency hygiene** — few, necessary, maintained, secure dependencies with an update path. When: adding or auditing dependencies.
- **#71 Third-party minimization** — every SDK, script or service justifies its cost, privacy, security, reliability and speed impact. When: adding outside code or services.
- **#83 Feature flags** — controlled rollout or kill switch where risk justifies it. When: risky launches, gradual rollouts, unattended automation.
- **#27 Observability** — useful logs, metrics, traces, diagnostics. When: production or unattended systems.
- **#28 Error monitoring** — production exceptions visible and actionable. When: live apps and services.
- **#90 Monitoring / alerts** — important failures, degradation, capacity and security events surface quickly. When: production, scheduled jobs, pipelines.
- **#99 Real-user monitoring** — measure what real users experience, when warranted. When: live user-facing products where speed or reliability matter.
- **#84 Audit trails** — important admin, security and business actions traceable. When: money, permissions, admin actions, deletions.
- **#100 Continuous improvement** — production evidence and feedback drive improvement. When: live products.

### L. Code quality and maintainability
- **#18 Clean code** — readable, understandable, purposeful. When: any code written.
- **#19 Maintainability** — future changes are safe and understandable. When: code that will live on.
- **#20 Reusability** — meaningful logic reused without needless abstraction. When: duplicated logic.
- **#21 Type safety** — appropriate compile-time types and runtime validation. When: typed languages; data crossing boundaries.
- **#93 Documentation** — architecture, setup, unusual decisions, APIs, operations and constraints documented. When: non-obvious decisions, setup, operations.
- **#94 Developer experience** — setup, development, debugging, testing and maintenance are straightforward. When: projects someone (including future you) will work on.

## Changelog
- v1.2 (2026-11-22) — failure patterns, trade-offs, evidence and severity moved above the 104 points (they survive summarising); failure pattern 20 (AI trusted too far); archive-before-edit rule.
- v1.1 (2026-10-04) — severity calibration (ordinary failures that hurt money, permissions or data are at least HIGH; cosmetic is LOW); documented intent is not a finding.
- v1.0 (2026-10-04) — first version.
