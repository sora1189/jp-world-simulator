# JP World Simulator — v0.0.6-alpha / Phase 07-03A
非公式のAI世界・物語・企業経営シミュレーター。Python 3.10+、標準ライブラリのみ。

## 現在の開発状況（2026-12-14 JST）
Phase 07-03A「組織目標・部門目標の管理」の基礎実装。InGenと9部門の暫定目標、全社目標との関連、優先度、根拠に基づく研究進捗、手動評価の履歴を表示します。全212件の自動テスト成功（9.440秒、07-03Aの18件＋実接続検証スクリプトの模擬テスト2件を追加）。

`executive.py` の `指示>` で利用できます。これらのコマンドにGemini接続は不要です。

```text
/org-goals
/org-goals ingen
/org-goals dept_research
/org-goal-review dept_research
/org-goal-history dept_research 10
```

一覧・表示は読み取りのみ。評価は変化した観測結果だけを既存イベント表に記録します。研究進捗は指定6件の完了数による値で、工数の割合ではありません。他の目標の達成条件は未定義で「未測定」、未設立・責任者不在などの場合は「条件不足」として扱います。目標・優先度の編集、部門の業務計画・自動実行・日次評価は今後の工程です。

人物との通常会話には全社目標と現在の担当部門の目標を渡します。候補者面談・挨拶には追加せず、既存の個人計画の署名も変更しません。会話への連携は模擬AIで検証済み、実Geminiでの今回の応答確認は未実施です。詳細と制約は [docs/phase07.md](docs/phase07.md) を参照してください。

実Geminiの確認は、`GEMINI_API_KEY` を設定したターミナルで次を実行します。

```powershell
python -X utf8 -u verify_gemini_0703a.py
```

指定モデル（既定 `gemini-3.5-flash-lite`）の一覧取得後、最大3回の生成で研究責任者・未任命職員・交代後の旧責任者への応答を確認します。試験世界はメモリ内のみ。既存の `gemini_usage.db` に利用量を記録し、既存の上限を適用します。自動再試行・モデル切替はありません。実行結果は `gemini_0703a_check.json` と開発ログに保存し、回答内容の妥当性は別途確認します。APIキーは出力・保存しません。

開発中の出力は `dev-progress.log` に追記しています。PowerShellで表示するには：

```powershell
Get-Content .\dev-progress.log -Encoding UTF8 -Tail 30 -Wait
```

以下のPhase 02～04の説明・テスト件数は当時の記録です。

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

## Phase 04 — release candidate
Gemini is the only in-game generative provider; offline parsing is available without a key. Use an AI Studio free-tier project with billing disabled. Set GEMINI_API_KEY locally, never commit it. List available models with python gemini_models.py. Launch:
```sh
python executive.py WORLD_ID --gemini-model gemini-3.5-flash-lite --backup-model gemini-3.1-flash-lite --rpm 12 --rpd 450
```
/people lists speakers; /talk advisor QUESTION provides non-authoritative advice; /reconnect clears transient cooldown. Japanese approval is supported. No persistent conversation memory. Local quota limits are per model, not a billing guarantee. User Windows logs confirm 38 tests and live dialogue; final 45-test run pending. See docs/phase04.md. Main remains unchanged pending final verification.
