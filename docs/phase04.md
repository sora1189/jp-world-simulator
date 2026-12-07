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
