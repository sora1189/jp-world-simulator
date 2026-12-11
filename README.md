# JP World Simulator — v0.0.5
非公式のAI世界・物語・企業経営シミュレーター。Python 3.10+、標準ライブラリのみ。

## Run
```sh
python main.py create
python main.py list
python main.py show WORLD_ID
python manage.py WORLD_ID hire-agreed wu 500000 hire-001
python manage.py WORLD_ID appoint wu dept_research
python manage.py WORLD_ID buy-stock lab_supplies 20 10000 stock-001
python manage.py WORLD_ID start research_specimen --days 10 --daily-cost-cents 500000 --staff 3 --resource-units-per-day 2
python simulate.py advance WORLD_ID --weeks 2
python manage.py WORLD_ID ledger
python -m unittest discover -s tests -v
```
WORLD_ID は create/list の world_id。--db は位置引数・サブコマンドの前に指定。金額はUSDセント。旧JPの保存形式とは独立。

## Status
Phase 02: SQLite世界線・定義/状態・出典・イベント、53件の初期データ。地図座標と16区画は権利確認まで公開保留。
Phase 03: 日次進行、財務台帳、研究・建設、在庫購入・日次消費、合意済み採用・土地契約の記録、責任者任命。18件のテストをローカルで実行済み。CLIの10日研究シナリオと365日会計照合も成功。
外部合意・入金記録は試験用の信頼済み入力であり、AIや一般プレイヤーに無条件で公開する命令ではない。自動交渉・自動売上・GUI・クラウドは未実装。詳細は docs/phase03.md と CHANGELOG.md。
非公式ファンプロジェクト。作品名等は各権利者に帰属。ライセンス未設定。APIキー、セーブDB、第三者画像・地図は登録しない。

## Phase 04 — validated baseline
Gemini is the only in-game generative provider; offline parsing is available without a key. Use an AI Studio free-tier project with billing disabled. Set GEMINI_API_KEY locally, never commit it. List available models with python gemini_models.py. Launch:
```sh
python executive.py WORLD_ID --gemini-model gemini-3.5-flash-lite --backup-model gemini-3.1-flash-lite --rpm 12 --rpd 450
```
/people lists speakers; /talk advisor QUESTION provides non-authoritative advice; /reconnect clears transient cooldown. Japanese approval is supported. Persistent conversation memory is enabled by default. Local quota limits are per model, not a billing guarantee. User Windows logs confirm 45/45 tests in 0.589 seconds and live adjusted dialogue. See docs/phase04.md. Phase 05 memory baseline is validated; live backup failover has not been verified.

## Phase 05 — validated memory baseline
Windows acceptance: 75/75 tests in 1.802 s at code commit f6c152173c951fb7e3ee8965807a95cf50add518. Full dialogue archive term index, legacy backfill, scoped recall and invalidation. Back up the world DB with the game closed before first migration. /history SPEAKER, /recall SPEAKER QUERY, /memory-audit SPEAKER, /invalidate SPEAKER ID REASON (confirmation), /timeline [QUERY], /events START END [QUERY]. --no-memory disables dialogue memory; --profile-dialogue prints timing breakdown. python benchmark_memory.py uses synthetic in-memory worlds, no API. Oldest and newest targets retrieved at 100001 records; broad query median 989.61 ms. Official events still bounded to 2000; semantic search, summaries, factual verification and latency optimization deferred. Memory is plaintext and relevant history is sent to Gemini. No paid API changes. See docs/phase05.md.

## Phase 06 — validated person and organization AI
Windows acceptance: 132/132 tests in 2.724 s (2026-12-11 JST). Live test: negotiation counter accepted at $75,000 annual salary; 16 staff; research purchase, start and 30-day completion; exact remaining cash $9,735,370.97. See docs/phase06.md. Commands: /people, /permissions, /interview, /talk, /relationship, /relate, /org-note, /org-recall, /meeting, /meeting-next, /minutes, /offer, /negotiation-history, /accept-counter, /duties, /duty-review. Research-only duty detection and manual AI review; no background autonomy. Back up saves before migration. No billing changes.
