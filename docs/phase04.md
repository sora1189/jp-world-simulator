# Phase 04 / v0.0.3-alpha — AI and natural language
2026-12-07 JST

CommandGateway strictly validates one JSON action, with explicit human approval for all mutations. Approvals are one-use, session-only, and invalidated by changed world state. Execution and event log are transactional. Fixed tentative project durations, cost and resource presets are used, not AI-supplied prices. Developer-only receipt/hire/agreement operations are unavailable to the parser.

## Offline test
Python 3.10+.
Run python main.py create, then python executive.py WORLD_ID (replace with created world ID).
Example inputs: 資金状況を確認 / 研究用資材を60個購入して / 標本調査を開始して / 2か月進めて. Type yes to approve each mutation; exit to quit.
python -m unittest discover -s tests -v : 25 tests passed locally (18 existing, 7 new).

## Optional local model
Run a trusted local Ollama installation with cloud features disabled and a downloaded model. Then python executive.py WORLD_ID --ollama-model MODEL_NAME. This adapter uses localhost /api/chat, JSON mode, bounded response, timeout and no HTTP proxy or redirect. Ollama API reference: https://docs.ollama.com/api/chat
Local model not installed or tested in development environment. Offline parser is a limited pattern matcher, not generative AI. Failed connection falls back to offline. No paid provider or API key enabled. Token counts are recorded only in memory per parser instance; persistent usage ledger, price comparison, cloud API budget enforcement and model quality tests are pending. Local compute/electricity cost not measured.

## Limitations
No real dialogue, autonomous agents, external agreements, dynamic project estimation, persistent approvals, user authentication, UI, or long-term memory yet. Context contains current company data, not a finalized information-visibility model. All changes are on the development branch; main remains v0.0.2.

## 2026-12-07 JST — user-approved provider decision
ChatGPT is the development assistant (design, implementation, testing, GitHub maintenance). Gemini is the sole generative AI provider for in-game commands, character decisions/dialogue, narrative and reports. Python/SQLite remain authoritative for game state, permissions, money and time. No OpenAI API is required for gameplay. OfflineParser is retained as a non-generative fallback; the experimental Ollama adapter is not the standard runtime.

Phase 04 next: implement Gemini Developer API adapter with configurable eligible model, structured JSON output and command validation; verify the project's actual free-tier limits in AI Studio. Start with a free-tier project without enabling paid billing. On quota/auth/network failures, stop AI calls and fall back to offline controls; no automatic paid upgrade. Keep the key server-side in environment variables, never in GitHub or browser client. Store token usage, errors, and budget metadata without secrets. Existing target AI <= JPY 1000/month and total <= JPY 1500/month remains a planning ceiling, not permission to incur charges. Paid usage requires separate user approval. Free-tier prompts may be used for product improvement; do not send personal or confidential data. Student chat subscription is separate from API entitlement.

Status: provider choice confirmed; Gemini adapter and actual API connection are NOT yet implemented or tested. Exact model and account quota remain unverified.
Official pricing: https://ai.google.dev/gemini-api/docs/pricing
API setup: https://ai.google.dev/gemini-api/docs/get-started


## Gemini integration — implementation update
Added jp_core/gemini.py, gemini_models.py, tests/test_gemini.py and updated executive.py. This supersedes the earlier Ollama CLI instructions.
Use a free-tier project with billing disabled; keep GEMINI_API_KEY in the local process environment. Never commit or paste the key into chat.
Run python gemini_models.py to discover exact generateContent model IDs; compare with AI Studio free quotas. For the user's reported Flash Lite tiers (15 RPM, 500 RPD), use --rpm 12 --rpd 450. Lower limits explicitly for other models. No automatic model switching.
Run python main.py create, then python executive.py WORLD_ID --gemini-model MODEL_ID --rpm 12 --rpd 450. Replace placeholders. Without model flag the CLI uses offline parsing.
REST generateContent JSON MIME output is validated against the existing strict command gateway. API attempts and returned prompt/candidate token counts are persisted in gemini_usage.db (ignored by *.db). Rolling local per-model 60-second and 24-hour request windows; not project-wide enforcement, no TPM or monetary cap guarantee. Use a single working directory and quota DB. No automatic retry or paid upgrade. On transport/invalid output failure the adapter pauses for the session, CLI falls back to offline patterns; quota exhaustion also falls back. No key, prompt or raw response in usage ledger.
Four mock transport/quota/model-list tests added; execution and live API test pending. Main remains v0.0.2. Model ID, actual quality, account eligibility, response narration and automatic model switching remain unverified/unimplemented.


## Windows acceptance and recovery update
User logs confirm 29/29 tests passed on Windows Python 3.12 after explicit UTF-8 and SQLite closing fixes; live Gemini 3.5 Flash Lite model listing, natural-language query and approved purchase of 60 lab supplies succeeded. HTTP 503 later caused offline fallback; specimen research completed after 30 simulated days, date 1985-01-31, cash 975593549 cents, lab supplies 0. Full research/advance workflow was offline, not live Gemini.
Added recovery.py and five mock tests: retry once after 2 seconds for 502/503/504/connection failures, 60-second per-model cooldown following two transient failures, opt-in backup gemini-3.1-flash-lite, /reconnect clears transient cooldown only. Hard failures and local quota errors do not switch or retry. All attempts share existing persistent per-model request ledger. No project-wide TPM or billing enforcement; keep billing disabled. CLI supports Japanese approval and reprompts invalid answers. Launch with --backup-model gemini-3.1-flash-lite in addition to prior primary flags. No database migration. Five new tests and live recovery behavior not yet verified on user PC. Natural-language reports, multi-topic queries and dialogue remain pending.

## Japanese reports and latency
User confirmed live primary model recovery, with perceived delay (not measured). Added deterministic Japanese report rendering, --json debug flag, read-only query_many (2–5 unique topics), prompt clarification for ongoing research and time advance, elapsed CLI time and per-attempt duration_ms ledger migration. No extra AI call for rendering. Four new tests added; total expected 38, execution pending. Full conversational narration, character dialogue, latency optimization and stable merge remain pending. Mutations remain single-action with approval.

## Dialogue prototype and finance correction
User reported successful tests and live timings 0.77, 1.12, 4.38 seconds. Compound research/finance was incorrectly classified as research/organization. Added finance topic, explicit prompt guidance and exact local shortcuts for reported phrase. Added /people and /talk SPEAKER_ID QUESTION, using the same Gemini quota ledger and recovery. advisor is an explicitly fictional advisory interface, not an employee; named characters require active employment, alive true and InGen organization. Named speakers receive restricted snapshot (date; Wu receives research status); no persistent conversation memory. Dialogue is untrusted generated text, not authoritative; cannot mutate state, and factual accuracy of prose is not guaranteed. Five tests added (expected total 43), not yet executed. No main merge or world DB migration. Live dialogue remains unverified.

## Final adjustment / v0.0.3-rc1
Live user logs confirm finance shortcut (0.00 s rounded), /people, advisor dialogue (1.59 s and 11.95 s), refusal of unconfirmed Wu employment and separate approval requirement. No world mutation is available through dialogue. Last explicitly reported test success was 38-test stage; final 43/45-test output not supplied. Dialogue now sends Japanese rendered snapshot in USD rather than raw cents and internal identifiers, and rejects stale replies when world fingerprint changes. Two new regression tests bring expected total to 45. Generated prose can still misstate facts; deterministic reports are authoritative. Pending: final test run, live adjusted dialogue and backup failover, then main integration. Latency variation remains a tracked optimization task; no billing enabled by code, but user must maintain free-tier project. Phase 05 memory not started.

## Phase 04 acceptance — 2026-12-07 JST
User Windows log: Ran 45 tests in 0.589s, OK. Live primary Gemini dialogue returned USD and Japanese resource labels (3.28s); casual greeting produced an irrelevant corporate report (3.39s). Follow-up authoritative report confirmed cash $9,755,935.49, date 1985-01-31, no change (0.84s). Generated dialogue rounded cash to whole dollars. Track conversational relevance, exact monetary presentation, latency and live backup failover as residual issues. Phase 04 baseline accepted for development; Phase 05 not started. No key or save data published.
