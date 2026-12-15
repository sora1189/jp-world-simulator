## 2026-12-15 — B-01 Nublar park-opening permit and management state (pending Windows)
Added conservative world-scoped administrative opening review, explicit player approval/closure via CommandGateway, prereqs from infrastructure, planned powered loads and recent self-reported enclosure inspections. Opened/closed state stored in SQLite and audited; opening blocks initial 1985 demo. Local read-only /api/park/opening, live summaries in both UIs, v0.2 events-tab opening review and draft buttons. No customers, ticket income, physical safety certification or automatic world mutation. Added 38 tests and verify_b01.py (total target 1576); actual Windows acceptance pending. Public release HOLD and main untouched.

## 2026-12-15 — UI v0.2 full 1538-case Windows acceptance and HTTPError cleanup
After the Windows-specific foreign-Origin test change, test_phase11_browser_contract.py passed 36/36 in 1.143s, and verify_ui_v02.py passed full 1538 tests (1536 successful, 2 skips, 0 failures/errors, 42.606s). Explicitly close HTTPError objects in the test HTTP helper to avoid ResourceWarning on Python 3.14/Windows; that warning cleanup remains unverified on Windows. Backend security and production state unchanged. Manual browser UI is still pending; goals A–D still not complete, public release HOLD.

## 2026-12-15 — Isolate Windows WinError 10053 from wrong-Origin HTTP assertions (pending recheck)
Windows Python 3.14 verify_ui_v02.py ran 1538 cases with 0 assertion failures, 1 transport error and 2 skips. The only error was a ConnectionAbortedError (WinError 10053) during the foreign-Origin POST rejection test, before the client could read HTTP 403. Updated that focused security test to send a zero-byte POST (avoids possible unread-body reset on Windows) and assert 403 JSON, no new backup, and continued server life. Backend origin policy remains unchanged; separate malformed-origin test with JSON body remains. Still requires Windows re-run; no claim of full acceptance and no main merge.

## 2026-12-15 — Show executive day-advance as narrative briefing (UI v0.2)
Replaced direct JSON in optional /ui-v02 with explanatory Japanese InGen executive reports grounded in actual CommandGateway response and before/after /api/overview. The story feed receives a dated daily briefing and scrolls to the latest entry; time advancement shortfalls (funding/materials/project completion) are differentiated. Existing explicit confirm/reject gate stays unchanged; technical JSON is still available in an optional collapsed details element. Added eight narrative layout contract tests: expected full offline count 1538, Windows execution pending. Existing / UI unchanged, and no main merge.

## 2026-12-15 — Optional reference-layout UI v0.2 preview (not yet Windows accepted)
Adapted user-supplied standalone HTML prototype as a layout reference: Nublar map on left, world/management tabs in center, real-contact chat on right, top live metrics and bottom navigation, with optional world/save drawer. New independent /ui-v02 endpoint leaves / unchanged. All data comes from existing authoritative local APIs; no fictitious $3000 per day, fake dinosaurs, fictional hires, auto-actions or Gemini unless explicitly configured. 16 candidate paddock points are opt-in and explicitly non-operational. Added 26 tests, total expected 1530; Windows acceptance and visual review pending. Only feature/autonomous-world; public release remains HOLD.

## 2026-12-15 — A–D goal scope pulled and full offline regression rerun on Windows
After pulling commit 0aa5497, Windows full discover via old verify_phase10_02.py executed all 1504 tests: 1502 succeeded, 2 symlink-permission skips, 0 failures/errors, 44.692 seconds, PASS. Second disposable-world 30-iteration performance smoke passed; p95 (ms): overview 3.97, contacts 0.99, save catalog 1.01, Nublar reference map 3.19, internal diagnostics 9.35; single SQLite backup 8.97. This is NOT Chrome manual UI acceptance (23 items pending), nor completion of milestones B–D. No main merge.

## 2026-12-15 — Final project scope confirmed as milestones A–D
User set A (manual browser QA), B (playable park opening and visitors/economy), C (power/fence/safety incidents and autonomous response), D (full operational UI and AI integration) as the project's completion target. E (Site B expanded gameplay, Jurassic World progression, competitors/governments, generalized world engine) excluded from current release scope, retained as future options. Added docs/goal_scope_ad.md and README pointer. Existing automated Phase 11 acceptance remains true but game is not complete; public release remains HOLD. No main merge or production mutation.

## 2026-12-15 — Phase 11-04 Windows acceptance complete; public release remains HOLD
On Windows, the dedicated verify_phase11_04.py runner passed all 1504 discovered tests (1502 successful, two permission-dependent skips; zero failures/errors; 42.798 seconds). The separate qa_release_decision.py smoke ran successfully against a disposable world: 11/11 internal diagnostics passed, seven release gates remain unresolved, and public_release_decision=HOLD, public_release_ready=false. This closes the Phase 11 automated acceptance scope, NOT the 23-item real browser manual QA, real-save migration, multi-hour stability, live Gemini, unfinished simulation or permission to publish/merge. feature/autonomous-world only; main unchanged.

## 2026-12-15 — Phase 11-04 explicit release HOLD, scope inventory, acceptance tests (pending)
Phase 11-03 Windows full discovery passed 1484 tests, 2 skips, 0 failures/errors, 43.013 seconds. Disposable DB performance was measured and recorded. Added release assessment separating internal SQLite health from product/public readiness; public_release_decision always HOLD and network/publication not authorized. Added qa_release_decision.py (temporary SQLite only), 20 tests (expected full 1504), and a release-blocker/scope/handoff document. Manual browser 23 items, real-save migration, multi-hour load, Gemini live and unfinished park operations remain unverified/unfinished. No merge to main.

## 2026-12-15 — Phase 11-03 Windows accepted and disposable-world latency measured
After pulling c46660a, old verify_phase10_02.py runner discovered ALL 1484 tests including 47 new 11-03 cases: 0 failures/errors, 2 permission-dependent skips, 43.013 s, PASS. Dedicated 11-03 script was not separately executed. Windows performance smoke with 30 iterations: p95 overview 4.28ms, contacts 1.27ms, catalog 1.16ms, reference map 3.56ms, internal diagnostics 9.33ms, one full backup 8.54ms. Does not measure multi-hour endurance, large saves, UI rendering or Gemini. Manual browser checklist 23/23 still pending; main remains unchanged.

## 2026-12-15 — Phase 11-03 bounded stability and compatibility QA implementation (pending Windows)
11-02 Windows full discover passed 1437 tests in 41.288s (2 skips, 0 failures/errors); manual 23-item browser journey still outstanding. Added 47 offline tests for repeated read-only projections, approved world-day advances, file-backed save reopen, legacy base schema, future schema detection, WAL snapshot, independent restore/fork and many malformed/same-origin HTTP requests. Total expected 1484. Added optional disposable-db latency sampler qa_performance_smoke.py for min/median/p95/max and one backup. This is not a multi-hour endurance certification or performance SLA. No production saves or live Gemini, and no main merge.

## 2026-12-15 — Phase 11-02 automatic regression accepted (manual browser QA still pending)
Windows log after pulling d7ce8ca: 1437 tests discovered by older verify_phase10_03.py runner, 0 failures/errors, 2 permission-dependent skips, 41.288 seconds, PASS. This includes Phase 11-02's 36 HTML/HTTP tests. Do not interpret it as 23-item manual Chrome/Edge validation. Next: Phase 11-03 long-running stability, compatibility, performance and malformed-input QA; no main merge.

## 2026-12-15 — 11-01 accepted via full discovery; 11-02 browser QA implementation pending
Windows full discover run via verify_phase10_03.py executed all 1401 tests (37.938s, 0 failures/errors, 2 skips), including 27 new Phase 11-01 diagnostics tests. The runner label was older but all tests were included; accepted 11-01 offline automation only. Added accessible focus, native button toggle state, Enter/Space SVG keyboard input, stale async view protection and correct new-file restore guidance. Added 36 browser markup/localhost HTTP contract tests, total 1437 expected. Created a separate 23-step real Chrome/Edge manual QA checklist (not yet verified). Not public release-ready; no main merge.

## 2026-12-15 — Phase 11-01 internal release readiness diagnostics (pending Windows)
Added read-only world diagnostic projection covering 11 SQLite/world/UI invariants and seven explicit release gates. Exposed localhost GET /api/qa/diagnostics and a manual "現在の世界を診断" control in the Nublar console. It never grants public release: manual UI, live Gemini, full opening, visitor economy, incident chain, Sorna remote functions and geo-authentic paddocks remain outstanding or unimplemented. Added 27 offline integration tests, total expected 1401. Phase 10-04 accepted at 1374 tests, two skips; main remains unchanged.

## 2026-12-15 — Phase 10-04 accepted; automated Phase 10 complete
Windows laptop: verify_phase10_04.py ran 1374 tests in 37.437s; zero failures/errors, two symlink-permission skips. Marked Phase 10 automated scope accepted. Manual browser workflow, live Gemini, real-save migration and unimplemented park-opening simulation are NOT verified. Begin Phase 11 release QA without merging to main.

## 2026-12-15 — 10-03 accepted; Phase 10-04 save journey integration pending
10-03 Windows offline acceptance: 1341/1341 tests in 35.199s, 0 failures/errors, 2 symlink-permission skips. Added 33 new integration tests covering independent worlds, approved research/spending, full backup then separate historical restore, independent forks with scoped memory/events, post-branch time/cash isolation, token expiry and actual loopback HTTP endpoints. Total expected 1374; Windows execution and manual browser walkthrough pending. No new production mutation routes, no main merge.

## 2026-12-15 — Phase 10-02 accepted; 10-03 non-destructive restore and branch (pending)
Windows 10-02 acceptance: 1296/1296 PASS (80.203s; 1 permission-gated skip). Added guarded backup restore to *new independent DB file*, separate selected-world branch file (does not modify current DB or delete other worlds in the source), 10-minute preview/confirm tokens, original backup hash verification, full SQLite integrity/FK checks, no overwrite hardlink publication and safe local HTTP/UI. New tests: 45; expected all: 1341. No in-place restore, no active save overwrite, no cross-file UI selection, no live Gemini tests. Windows acceptance pending.

## 2026-12-15 — Phase 10-02 Windows test cleanup and UI assertion fixes (pending retest)
First full Windows run: 1296 tests, 1 failed, 9 errors, 1 skipped (49.152s). Backup-read tests and HTTP suite teardown leaked sqlite3.Connection objects because a `with sqlite3.connect(...)` block commits/rolls back but does NOT close the connection. Windows then refused temporary database deletion (WinError 32). Replaced 11 inspection blocks with `contextlib.closing(...)`. Also updated the previous world-switch UI assertion to include the added backupBusy guard. No production backup/HTTP/UI logic changed. 1296-test Windows acceptance remains pending.

## 2026-12-15 — Phase 10-01 accepted; 10-02 verified SQLite backup implementation (pending)
10-01 Windows retest passed 1259/1259 (30.953s), confirming the SQLite date-column fix. Added SQLite Connection.backup() snapshot verification, distinct DB-specific destinations under ignored jp_backups/, no overwrite atomic hardlink publication, memory-demo refusal, source transaction safeguards, catalog/list endpoint, explicit UI backup button, and disposable --demo-backup mode. No restore/delete/upload/download endpoints. 37 new offline tests (expected 1296). Windows acceptance and manual backup UI testing not yet confirmed.

## 2026-12-15 — Fix Phase 10-01 SQLite CURRENT_DATE keyword bug (pending Windows acceptance)
The second Windows run again failed 1/1259 at test_catalog_contains_dates. It revealed that the stored world date was 1985-01-01 while catalog returned today's date (2026-12-15). Root cause reproduced: unquoted `current_date` in a SQLite SELECT is the built-in CURRENT_DATE expression, not the `worlds.current_date` column. Fixed production catalog query to use `worlds."current_date" AS "current_date"`. Retained the improved regression comparing the catalog to the stored per-world dates. Test total remains 1259, Windows acceptance not yet confirmed. Earlier attribution to a brittle test was incomplete.

## 2026-12-15 — Phase 10-01 acceptance failure investigation and test correction
Windows full regression failed 1/1259 at test_catalog_contains_dates, which compared the world list to the hardcoded 1985-01-01 value. Replaced that assertion with checks against each world's authoritative SQLite current_date, verified ISO date parsing, and added a divergent-date check after an approved one-day advance. Production save catalog and selection code unchanged; Phase 10-01 remains NOT accepted until the user reruns the full suite successfully. Actual unexpected date value from the first failed run was not printed, so a specific root cause is not asserted.

## 2026-12-15 — Phase 10-01 save catalog and in-session world selection (pending Windows acceptance)
Added read-only list of worlds from the already opened SQLite file; current world selector in the Nublar console; locally scoped /api/worlds and guarded /api/worlds/select endpoints. Switch creates a new gateway and discards pending approval tokens. No browser-supplied paths, new saves, restores, deletions or clones. 33 new offline tests, 1259 expected full regression. Phase 09-04 accepted 1226/1226 Windows. No 10-01 acceptance claimed yet.

## 2026-12-15 — Phase 09 full automated acceptance
09-04 passed on notebook Windows: 1,226/1,226 tests, 60.429s, 0 failures or errors. This closes Phase 09 automated acceptance, including local HTTP and persistence regression. Manual browser walkthrough and live Gemini are still outstanding, not claimed. Next Phase 10: selected SQLite worlds, save management and backups.

## 2026-12-15 — Phase 09-03 accepted; Phase 09-04 integration suite pending
09-03 Windows acceptance: 1195/1195 PASS (29.430s). Demo HTTP GET /, /api/contacts, /api/overview, /api/history returned 200; favicon 404 noncritical. Added 31 new offline integration tests (real loopback subprocess, command preview/rejection/approval, security headers, persistence, cross-world isolation, role-scoped contact updates, an actual first research day). UI refreshes status and roster after accepted commands. Expected full 09-04: 1226; Windows verification not yet received. No Gemini live API test, no completed park opening claims.

## 2026-12-15 — 09-03 explicit order approval and Nublar reference map (pending)
09-02 accepted on Windows: 1167/1167 PASS (60.052s). Added two-step, explicit executive action approval through existing gateway with single-use tokens; no chat-to-action autoexecution. Added 16 Nublar reference-image-pixel paddock candidates from the 2026-11-27 user-traced JSON, not surveyed geographic locations or active facilities. Sorna map excluded. 28 new offline tests; expected 1195. No API calls in tests.

## 2026-12-15 — Retrospective 08-27 acceptance via 09-01 full regression
The 1134/1134 Windows 09-01 regression also covered all 20 tests added in Phase 08-27. Mark 08-27 accepted through comprehensive regression, not a claimed dedicated verify_phase08_27.py run. No new production world changes.

## 2026-12-15 — Phase 09-02: Nublar control room and personnel chat (pending)
Phase 09-01 formally accepted on laptop Windows: 1134/1134 PASS (39.024s). Added current-appointment-bound employee directory, individual chat history with world/role isolation, control-room UI, and optional explicit Gemini read-only chat. Sorna remains remote-only placeholder without a map. 33 new offline tests; expected full regression 1167. No new world mutations or action confirmation UI.

## 2026-12-15 — Normalize README detail across all phases

Replaced the uneven, subphase-heavy README with a uniform Phase 00–11 overview. Each phase now has one comparable summary and a clear implementation/acceptance status. Kept comprehensive technical records in docs/phase*.md rather than expanding only Phases 07–08. No runtime code or acceptance status changed.

## 2026-12-14 — Full phase-by-phase README rewrite
Expanded the README into an implementation handbook covering Phase 00–06, every major Phase 07 step, all 27 Phase 08 steps, observed regression results and the planned Phase 09 UI. Clarified the GitHub main-vs-feature branch selector shown in the user's screenshot. Documentation-only; no runtime changes or new acceptance claims.

## 2026-12-14 — Pre-09-02 documentation handover and UX decision
Replaced stale README status with verified 08-26 Windows 1098 PASS; clarified 08-27/09-01 testing gaps. Recorded the frozen Phase 08 scope, Phase 00–08 development summary, and the Phase 09 decision: Nublar central control room, individual AI staff chats, Sorna reports/communications only (no Sorna map). This commit is documentation-only; 09-02 not implemented.

## Phase 09-01 — UI transition / read-only local dashboard (acceptance pending)
Phase 08-26 Windows 1098 PASS. Phase 08-27 has 20 new tests pending Windows signoff. Stop indefinite Phase 08 subdivision; begin v0.0.8-equivalent UI. Built local read-only dashboard, no real map coordinates, no write APIs or AI use. 16 new tests, 1134 total expected.

## Phase 08-27 — dinosaur care case audit (pending acceptance)
08-26 Windows accepted: 1098/1098 PASS, 22.632s. Read-only management risk listing for overdue, stalled, unassigned and follow-up-pending cases. 20 new tests; expected 1118.

## Phase 08-26 — verified case follow-up (pending)
08-25 accepted on Windows: 1075/1075, 31.414s. Added independent post-work normal observation validation and explicitly verified case closure while retaining legacy workflow. 23 new tests; 1098 expected.

## Phase 08-25 — care-case staff work reports (pending)
08-24 accepted 1055/1055 in 21.038s. Added staff-attested, nonclinical work reporting and audit trail, with no automatic resolution, treatment or spending. 20 additional tests, 1075 expected.

## Phase 08-24 — care case work plans (pending acceptance)
08-23 Windows accepted 1031/1031 (20.935s). Staff/department/site-bound administrative planning, attendance readiness, deadline priority and blocking diagnostics. 24 new tests, 1055 expected.

## Phase 08-23 — animal care case workflow (pending)
08-22 Windows 1007/1007 PASS (22.658s). Staff-observation-triggered administrative cases, no automatic clinical interventions. 24 new tests; 1031 expected.

## Phase 08-22 — staff observations (pending)
08-21 Windows 981/981 PASS (22.453s). Per-animal staff observation logs and suggestions without new spending, clinical diagnosis or unauthorized action. 26 new tests, 1007 expected.

## Phase 08-21 — social behavior and temperament integration (pending)
08-20 Windows 956/956 PASS (21.674s). Added deterministic stress modulation from individual temperament, hierarchy and observed daily behavior, separate from treatment and feeding. 25 additional tests; 981 expected.

## Phase 08-20 — individual traits and group hierarchy (acceptance pending)
08-19 accepted: 932/932 PASS, 20.973 seconds (2026-12-14 JST). Adds stable individual temperament, same-species social ranking, private undiscovered leadership. 24 new tests; expected 956.

## Phase 08-19 — ecosystem interaction (acceptance pending)

Phase08-18 accepted in Windows: 904/904 PASS (18.966s). New deterministic nonfatal predator/prey encounters, herd mitigation and resource competition; 28 tests, 932 expected. No real predation or automatic kills.

## Phase 08-18 hotfix — forage outcome precedence

Prevent successful hidden-offspring foraging from being overwritten by territorial aggression in the same daily tick; add 2 regression tests. Windows re-acceptance pending, expected 904 total.

## Phase 08-18 — autonomous dinosaur behavior (acceptance pending)

Deterministic paddock activity and social behavior, small territorial conflicts, environmental stress, and hidden-offspring-only forage. Reports exclude undiscovered individuals. 27 tests added, expected 902; 08-17 Windows 875/875 PASS (19.288s).

## Phase 08-17 hotfix — hidden offspring access control

Filter undiscovered dinosaurs in lifecycle list and direct-ID reports; add two regression tests. Expected full suite: 875.

# Changelog

## Phase 08-16 — veterinary care and survival (acceptance pending)

Game veterinary appointments, paid generic supplies, disease pressure, examination, treatment and registered-animal mortality with atomic population counts. 22 new tests, 851 expected. No real medical model.

## Phase 08-15 — regression accepted

Windows at 1d31686: 829/829 PASS in 18.346 seconds using older 08-13 discovery script; dedicated 08-15 banner not verified.


## Phase 08-15 — budgeted feed procurement (acceptance pending)

Explicit feed purchasing budgets, stock coverage targets, paid orders and delayed deliveries; logistics head availability and pending inventory accounted for. 22 tests added; 829 expected. Veterinary treatment deferred.

## Phase 08-14 — accepted

Windows 807/807 PASS in 20.072 seconds at e442007.


## Phase 08-14 — daily delegated care (acceptance pending)

Site-assigned care employees issue paid rations within attendance, staffing and capacity limits, prioritizing poor condition. Daily reports and vet review requests; no autonomous purchasing or clinical treatment. 22 tests added; 807 expected.

## Phase 08-13 — accepted

Windows 785/785 PASS in 24.029 seconds.


## Phase 08-13 — standard dinosaur biology (acceptance pending)

Daily species-specific game growth, ration accounting, nutrition, hunger, stress and physical condition. Standard feature, not opt-in; no automatic deaths or feeding. 22 tests added, 785 expected.

## Phase 08-12 — accepted

Windows 763/763 PASS in 14.661 seconds at 61fdb39.


## Phase 08-12 — 2026-12-14 JST (implemented, acceptance pending)

World-scoped single-species paddock capacity, explicit executive placement/return, live occupancy and welfare alerts upon loss of readiness. 20 tests added; 763 expected. No automatic movement or safety certification.

## Phase 08-11 — accepted

Windows 743/743 passed in 14.280 seconds at 37801ce. Zero failures/errors.

## Phase 08-11 — 2026-12-14 JST (implemented, Windows acceptance pending)

Added explicit welfare case due-date scheduling and staff availability/read-only follow-up review. The executive can assign a qualified InGen employee, set a game-date deadline and record instructions, with audit trails and idempotent updates. Overdue/unassigned/approaching due alerts are administrative only and never execute care or change animals, cash or case resolution. 19 new offline tests, 743 total expected. main unchanged.

## Phase 08-10 — 2026-12-14 JST (accepted)

User verified `py -X utf8 -u verify_phase08_10.py`: **724/724 passed in 14.059 seconds**, zero failures/errors. Human-managed welfare case ledger accepted within scope.

## Phase 08-10 — 2026-12-14 JST (implemented, Windows acceptance pending)

Added explicitly captured and world-scoped dinosaur welfare warning case ledger. Open/acknowledged/resolved cases are auditable and assigned to named active InGen employees. Active duplicates are disallowed; resolution requires the currently observed flag to have disappeared, while recurrence opens a fresh case. No automatic warning collection, feeding, treatment, health changes, dinosaur movement, or expense. 17 new offline tests, 724 total pending. Main unchanged.

## Phase 08-09 — 2026-12-14 JST (accepted)

User verified `py -X utf8 -u verify_phase08_09.py`: **707/707 tests passed in 13.817 seconds**, zero errors/failures. Read-only dinosaur care screening accepted within scope.

## Phase 08-09 — 2026-12-14 JST (implemented, Windows acceptance pending)

Read-only per-dinosaur welfare attention list based on existing health reports, paid feed inventory, feeding recency and active quarantine facility. Provisional configurable 7-game-day feed-record review threshold; never diagnoses malnutrition, starvation or health risk automatically, and never changes animal states, inventory or funds. 18 new offline tests, 707 total pending. Main unchanged.

## Phase 08-08 — 2026-12-14 JST (accepted)

User verified `py -X utf8 -u verify_phase08_08.py`: **689/689 tests passed in 13.768 seconds**, zero errors/failures. Paid inventory, feed logging and quarantine transfers accepted within scope.

## Phase 08-08 — 2026-12-14 JST (implemented, Windows acceptance pending)

Added world-isolated, paid feed stock and per-dinosaur feed consumption ledger, integrating existing cash-transaction accounting and explicit executive approvals. Species diets are provisional game categories, with no automatic health effect. Same-island active laboratory quarantine transfers are allowed after direct approval; paddock release and cross-island transfers remain blocked. 27 new offline tests, 689 expected total. Main unchanged.

## Phase 08-07 — 2026-12-14 JST (accepted)

User verified `py -X utf8 -u verify_phase08_07.py`: **662/662 passed in 13.188 seconds**, zero failures/errors. Explicit game-birth and animal health/population ledger accepted within scope.

## Phase 08-07 — 2026-12-14 JST (implemented, Windows acceptance pending)

Added executive-attested in-game dinosaur hatching from a recorded viable-review embryo, one-hatch-per-embryo ledger, atomic population and individual state, mandatory initial lab quarantine and evidence-backed health/death transitions. Explicit confirmation in CLI; no automatic hatch, release into enclosure, biological physics, AI actions or safety certification. 24 new offline tests; 662 total regression pending. Stable main unchanged.

## Phase 08-06 — 2026-12-14 JST (accepted)

User verified `py -X utf8 -u verify_phase08_06.py`: **638/638 tests passed in 12.822 seconds**, zero failures/errors. Attested embryo identity and incubation state management accepted in scope.

## Phase 08-06 — 2026-12-14 JST (implemented, Windows acceptance pending)

Added world-scoped, individual embryo specimen attestation ledger linked to approved batch plans, with globally unique IDs per world, quantity quotas, researcher and laboratory revalidation, and guarded registered/incubating/viability_review/nonviable transitions. Every declaration is audit logged and requires executive confirmation in CLI. This does not synthesize real embryos, hatch living animals or change populations. 23 new offline tests, total 638 pending acceptance. Main unchanged.

## Phase 08-05 — 2026-12-14 JST (accepted)

User verified `py -X utf8 -u verify_phase08_05.py`: **615/615 tests passed in 12.291 seconds**, no failures/errors. Embryo batch planning and decision-scoped acceptance complete.

## Phase 08-05 — 2026-12-14 JST (implemented, pending Windows acceptance)

Added world-isolated embryo batch **planning** ledger: explicit draft creation, one-way approval or cancellation, prerequisite rechecks against complete species documentary DNA reviews, active named InGen scientist and island-local research laboratory. Approved quantity is a *plan*, not real embryos or live dinosaurs; no physical entities, project progress or cash changed. CLI /embryo-plans, /embryo-plan, /embryo-decide with confirmation. Added 26 offline tests; full regression 615 pending. Main unchanged.

## Phase 08-04 — 2026-12-14 JST (accepted)

User verified `py -X utf8 -u verify_phase08_04.py`: **589/589 tests passed in 12.085 seconds**, failures 0, errors 0. The documentary species DNA research milestones are accepted within their bounded scope.

## Phase 08-04 — 2026-12-14 JST (implemented; Windows acceptance pending)

Added species-specific documentary DNA research milestones (jp_core/dino_research.py), gated on authoritative general research availability and prior stage reviews. Only an active InGen employee with explicit evidence may be recorded; all self-reported reviews are audited, isolated by world/species, and do not produce embryos, dinosaurs or real biological proof. Game CLI /dna-status, /dna-species and /dna-review added with confirmation for writes. 26 new offline tests, 589 total regression expected. Main unchanged.

## Phase 08-03 — 2026-12-14 JST (accepted)

User verified `py -X utf8 -u verify_phase08_03.py`: **563/563 passed in 12.054s**, zero failures and errors. Containment inspections and safety planning scope accepted; no physical certification claimed.

## Phase 08-03 — 2026-12-14 JST (implemented, pending Windows acceptance)

Added world-scoped containment inspection declarations from an active InGen employee with recorded evidence, pass/fail and a 7-game-day expiry, linked to power planning and security staff evidence. Expiry, stale personnel, inactive enclosures and power plan overload block a planning review. No inspection declaration certifies real energized fences, physical containment, dinosaur presence, animal transfer or safety approval. Added explicit confirmation CLI and 31 offline tests; 563 total expected. Main not modified.

## Phase 08-02 — 2026-12-14 JST (accepted)

User-confirmed `py -X utf8 -u verify_phase08_02.py`: **532/532 tests passed in 11.987s** after correcting the shared load-comprehension NameError. Failures 0, errors 0. Planning-only electrical model accepted within its documented scope.

## Phase 08-02 — 2026-12-14 JST (implementation, pending acceptance)

Added opt-in-by-explicit-configuration, world-scoped power source and load planning (jp_core/power_grid.py). Executive may record provisional generator nameplate capacity and facility demand/source mapping after CLI confirmation. Read-only diagnostics detect overload, disconnected/inactive facilities and unavailable sources; planning data does not claim physical supply or electrical safety. 31 new offline tests; 532 total regression expected. No cash, construction, power switching or opening effects. Stable main unchanged; see docs/phase08.md.

## Phase 08-01 — 2026-12-14 JST (accepted)

User verified `py -X utf8 -u verify_phase08_01.py`: **501/501 tests passed in 11.815 seconds**, no failures/errors; initial park readiness model accepted within its documented scope.

## Phase 08-01 — 2026-12-14 JST (implementation, pending acceptance)

Read-only, grounded Isla Nublar / Isla Sorna park infrastructure readiness from authoritative facility and security staffing states; reports power facility presence but never claims verified capacity, operating fences, animal safety or automatic opening. Executive CLI /park-status and /park-site added. 24 new offline tests; full regression 501 pending Windows verification. See docs/phase08.md. Stable main unchanged.

## Phase 07-14 — 2026-12-14 JST (accepted)

User verified Windows py -X utf8 -u verify_phase07_14.py: **477/477 passed in 11.942 seconds**. One earlier test selected the wrong (newer) arc; corrected to a stable incident key and reverified. No failures/errors. Scope limited to integrity audit and long-run regression, not physical park systems.

## Phase 07-14 — 2026-12-14 JST (implementation, pending acceptance)

Added world-scoped, read-only integrity audit (jp_core/world_audit.py), available via game CLI /world-audit. Detects invalid finance/inventory/project capacity, duplicate daily cycles, future events, broken causal references (including cross-world references), and inconsistent causal arc roots/resolutions/choices. Added 25 temporary/in-memory stress and regression tests including 365-day deterministic progression, split-vs-single runs, SQLite restart, multi-world isolation and atomic rollback after injected hook failures. Full regression target 477, offline. No automatic fixes, AI requests or gameplay-save access. Main not modified.

## Phase 07-13 — 2026-12-14 JST (accepted)

User verified full Windows run py -X utf8 -u verify_phase07_13.py: **452/452 tests passed, 10.793 seconds**, no failures or errors. Event-chain and executive-decision-history foundation accepted within its documented scope; physical accidents and playable world forks remain pending.

## Phase 07-13 — 2026-12-14 JST (implementation, pending acceptance)

Added an independent, default-off, world-scoped causal history engine (jp_core/causal_history.py) that consumes real Phase 07-12 incident-opened/resolved event IDs, derives bounded review implications, records two-day review due transitions, links closures to authentic resolution events, and separates repeated incident occurrences. Recorded human-selected `monitor` / `prioritize_review` narrative paths are idempotent and immutable; no money, personnel, research or facility operations occur. Counterfactual paths are read-only previews, not playable world forks. CLI commands `/causal-history`, `/causal-on`, `/causal-off`, `/causal-timeline`, `/causal-paths`, and `/causal-choose` require the existing authority/context checks and confirmation for mutations. 29 offline tests added, planned full regression 452; Windows acceptance pending. Stable main unchanged.

## Phase 07-12 — 2026-12-14 JST (accepted)

Cause-based, opt-in 07-12 warning/event lifecycle from real research, facilities, financial, department and explicit weather state. User's home Windows Python 3.14.11 confirmed 423/423 tests OK in 10.863 seconds. No physical damage, auto spending, auto hiring or external AI. See `docs/phase07.md` for exact scope and audit trail.

## v0.0.6-alpha / Phase 07-03A — 2026-12-14 JST
Added provisional InGen/department goal catalog, parent-goal links, responsibility/availability checks, measured research progress, explicit deduplicated review events and bounded world/date-scoped history. Added /org-goals, /org-goal-review and /org-goal-history, plus scoped current goals in ordinary dialogue. Saved personal plan input signatures remain unchanged. No schema migration, automatic economic execution or new API calls for goal operations. Added a three-conversation live-check script using an in-memory world and the existing shared quota ledger. All 212 tests passed locally in 9.440s (18 goal tests and 2 checker tests added). Gemini authentication/model listing succeeded; live 07-03A response verification remains pending. Updates target feature/autonomous-world; main integration is deferred. Save databases, API credentials and local execution logs are excluded.

## v0.0.3-rc1 — 2026-12-07
Phase 04 release candidate: Gemini command parsing and read-only dialogue, approval gateway, persistent request/latency ledger, transient retries, optional backup, offline fallback, Japanese reports, finance correction and human-readable dialogue context. Discard responses if world fingerprint changes. Final 45-test run pending; no main merge yet. Memory and autonomous agents remain future phases.
## v0.0.2 — 2026-12-07
Phase 03 baseline: daily simulation, cash ledger, project progression, stock consumption, agreed hire/appointment/land agreements, sales/equity receipt recording. 18 local tests passed; 365-day reconciliation and CLI integration verified. External agreements are trusted test inputs, not AI commands. No automatic market/negotiation, GUI or cloud.
## v0.0.1 — 2026-12-07
Phase 02 public snapshot: SQLite world/entity/event store, 53 scenario records, CLI, five tests. 16 local paddock records and reference coordinates intentionally withheld pending rights review.

## Phase 08-17 — unexpected reproduction (acceptance pending)
Rare fictional sex change and breeding, hidden nests and offspring, staff observation and known population registration. 22 tests added; 873 expected. 08-16 accepted: 851/851 in 18.761s.
