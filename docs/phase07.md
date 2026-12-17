# Phase 07 — Autonomous world, v0.0.6-alpha
Started 2026-12-11 JST from stable main e0d8dfea472cde6eca9671df107bc9748fd88019. Phase 06 accepted 132/132 in 2.724s, live exact balance $9,735,370.97. Keep main unchanged. Python/SQLite authoritative; Gemini sole in-game generative provider, free-tier billing disabled by operator, no new API requirement.

## Roadmap
07-01 deterministic observation/event foundation; 07-02 personal goals/plans; 07-03 organization activity; 07-04 game-time scheduling; 07-05 independent external society; 07-06 optimization; 07-07 release checks. Design remains provisional.

## 07-01A
Added autonomy.py, Autonomy.scan/history. Reuses validated research_options, compares deterministic hash of current candidate set with latest world-scoped observation, records changed sets (including cleared sets), no duplicate when unchanged across restart. No spending, project execution, changes to entities/date or AI calls; only audit events. /autonomy and /autonomy-history. CLI scans after approved ordinary advance/start/buy_stock/appoint and approved duty proposal. No startup scan or daily tick, no automatic approvals, no event replay of intermediate changes or direct manage.py/simulate.py hooks; manual scan reconciles final state. History defaults to 20, bounded 100. Observation is not a persistent executable queue. Candidate affordability still checked at approval. Hash ignores date alone; unchanged candidate set does not create daily duplicates. Research-only. Six new tests expected 138 total; Windows execution pending. No schema migration. Next 07-01B: explicit game-time triggers and durable pending work lifecycle, with approval boundary and restart/idempotence checks.

## 07-01B
Live 01A: observation 57 deduplicated; purchase 270 supplies for $27,000, cash $9,708,370.97; observation 62 start ancient DNA. 138 exact test output still not supplied. Added additive activity_tasks table, weekly research review anchored to first reconciliation, pending/review_required/completed/cancelled. Startup and existing approved CLI action hooks reconcile tasks; /activities reconciles and lists, /activity-ack ID explicitly acknowledges only, not command approval. Due review without options completes locally; changed candidates or head cancel stale outstanding tasks. Missed weeks coalesced into one actual-date review and next date +7 days, no invented historical observations. No API or economic execution. Task transitions audited atomically, separate from approved action transaction; startup/manual reconciliation repairs missed ticks. No daily integration yet, no full action queue, no automatic notice on due date unless inspecting tasks, no other departments. Repeated unchanged reviews on successive weeks may accumulate until acknowledged. Eight tests added, expected total 146; not run by developer. Back up database before startup. Next: verify then improve daily triggers and personal plans.

## 07-01C
01B live verified: 1985-02-07 cash 968133929 cents, task 1 due and acknowledged, task 2 due Feb 14, both persisted after restart without duplicates. User reported OK, exact 146 count/time not supplied. Added Simulation.after_day hook, AtomicManagement override runs ActivityQueue.tick within the approved advance transaction when activity_tasks table exists. Base Simulation remains unchanged in behavior, including direct simulate.py; enabled gateway advances run on each successful day, after accounting and project completion. Failed days do not trigger tasks. Existing outer gateway transaction rolls back entire approved advance on unexpected failure. Weekly identical outstanding reports auto-complete with duplicate_of and retain audit; no auto spending or AI calls. CLI prints committed transition dates after advancement. Four new tests expected 150 total, not executed here; prior coalescing test updated. Existing database schema unchanged from 01B. Limitations: scans still load full task history daily, table activation is database-wide rather than per-world, no direct simulate.py hooks, notices after command not realtime, no historical backfill, research-only. Next 07-02 after validation.

## 07-02A
01C live verified 28 days to 1985-03-07, cash 957377420 cents, weekly transitions Feb 14/21/28 and Mar 7, one outstanding report and next due Mar 14. User reported OK after rerun request, exact 150 summary not provided. Added goals.py: provisional catalog, fixed priorities, own contract salary target $75k (design assumption), Wu research completion count only with actual research appointment, other goals unmeasured pending evidence mechanism. Legacy personal_goals overrides replace catalog with unmeasured goals. /goals PERSON read-only, /goal-review PERSON records changed evidence snapshots only, no API. Employee context includes only own progress; candidate context unchanged. No schema migration, no automatic execution, no autonomous goal edits, no daily goal review yet. Seven new tests expected 157 total; developer has not executed. Next 07-02B bounded plans.

## 07-02B
02A acceptance: user supplied 157/157 in 5.192s; Wu progress 16%, Nedry compensation achieved, manual goals unmeasured, repeated review dedup, live dialogue 1.08/1.12s. Added plans.py with deterministic goal-linked options, actual research authority, draft-only manual goals, discussion-only unmet salary goal. Gemini selects one or none and gives 1–5 hypothetical text steps; no arbitrary commands. Saved personal_plan events contain candidate, reason, steps and input signature; unchanged inputs reuse latest plan without generation, current view flags stale. Date alone excluded from signature; other context and notes included. /plan-options, /plan-review, /plan-current, /plan-history PERSON. Plan is a proposal only; actual research actions still use existing /duty-review or approved gateway command, no direct plan approval/execution, no automatic scheduling yet. Estimated days is preset project duration, 0 for stock request, null for drafts/discussions. Eight new tests expected 165 total, not run by developer. No schema migration. Main unchanged. Next 02C link to time and controlled action lifecycle.

## 07-02C
02B acceptance 165/165 in 7.480s, live Wu/Hammond/Muldoon plans, Wu event 113 reused twice without new generation, unchanged cash 957377420 cents; Nedry live plan not shown. Added personal_activities table and PlanActivities reconciliation at startup, after plan review, approved standard/duty commands and successful daily gateway advancement. Existing current plans scheduled at first observation +1 game day (provisional), no retroactive records. A valid due plan prepares its saved outline, requests discussion, or becomes approval_required. No text step is executed and no AI calls on daily tick. /personal-activities, /plan-approve ID, /plan-reject ID. Explicit approval revalidates current plan and preview, uses existing command gateway and persists result atomically; stale or replaced pending requests cancelled. Rejection terminal for same plan. Seven tests expected 172 total; not executed by developer. Back up before schema addition. Limitations: only existing AI-generated plans scheduled, no new autonomous AI plans, no actual draft document or discussion execution, no automatic goal progress change, strict plan signature may cancel requests on unrelated context changes, no direct simulate.py integration, daily scans not optimized. Main unchanged.

## 07-02D
02C accepted 172/172 in 7.411s; live four persistent personal activities, Wu start executed Mar 8, duplicate approval refused, Mar 9 progress 1%, cash 955853226 cents. Added personal_cycles table and local GoalCycle.tick after successful gateway day, startup and selected CLI operations. Reuses goal evidence and current plan/candidate status; records changes only; /goal-cycles, /replan-requests, /goal-cycle-history PERSON. Rejected unchanged candidate held, prepared outline/discussion retained if same candidate, no candidates wait or all goals achieved. New plan generation remains explicit /plan-review; no automatic API or goal mutation, no fabricated success, fixed priorities unchanged. Seven tests expected 179 total, not executed here. No direct simulate.py support, daily repeated scans remain optimization target. Existing main unchanged. Back up test DB before schema addition.

### 07-02D validation hotfix
179/179 in 4.704s; live research completed Jun 6, cash 852120834 cents, Wu progress 33%, new sequence stock candidate 270 units, replan event 258. Live plan generation rejected by command validation ValueError; reconnect only clears transient cooldown, not hard failures. Exact original invalid output unknown. Added responseSchema enum for exact candidate ID and plan structure, explicit prompt instructions, sanitized validation diagnostics and non-disabling rejection for ValueError in non-executable plan validator only. No automatic retries or backup bypass, failed attempts still count, normal command hard failures unchanged. Existing saved plan signatures unchanged. Five additional tests expected 184 total; not run here. Restart required to clear old in-memory hard failure; retry only plan generation, no time advance. Main unchanged.

## 07-02E
02D hotfix accepted 184/184 in 4.859s; live Wu sequence stock plan b171b6957c0d475fb2871e5dbf59380f saved, due Jun 7, pending, 270 units $27,000. Added deterministic own-player relationship feedback to goal priorities. Strain (conflict >=60, trust <30 or satisfaction <25) adds temporary relationship_repair goal priority100, ordinary goals -15, compensation +15 capped100; cooperation (trust>=75, satisfaction>=60, conflict<60) ordinary goals +5 capped100. Default scores preserve prior goal structure and plan signatures. Repair goal disappears when strain clears; discussion only, no automatic relationship or salary changes. Existing /relate approvals reconcile activities and cycles, stale pending proposals cancelled, historical outlines retained, higher-priority new candidates trigger replan. No changes to actual research authorization, no automatic API, no psychological claims; thresholds provisional. Eight new tests expected 192 total, not run here. No schema change. Main unchanged. Relationship only toward player influences goals; other relationships and automatic feedback from actions deferred. Next Phase 07-03 after acceptance.

## 07-03A — 組織目標・部門目標の管理（2026-12-14 JST）

07-02Eの過去チャットに192件成功の報告あり。このローカル作業でも変更前192件が7.111秒で成功したことを確認した上で開発。

### 実装

- `organization_goals.py` にInGenの全社目標3件と9部門の目標各1件を定義。タイトル・優先度・上位目標・達成条件・状態・根拠を返す。目標と優先度はゲーム独自の暫定カタログであり、史実や実際に採択された経営方針の断定ではない。
- 全社目標は恐竜復元事業の実現可能性、経営基盤、安全なパーク運営の準備。各部門の目標は全社目標のいずれかを参照する。子目標の達成から親目標の達成を自動推定しない。
- 研究部門は指定6件（標本・古代DNA・配列・ゲノム・胚・孵化）の研究状態から完了数を集計。`progress` は件数ベースの整数百分率で、工数・技術的実現性の評価ではない。無関係な追加研究は分母に含めない。必要レコードが欠ける場合は未測定とする。
- その他の目標にはまだ機械判定できる達成条件がないため、`progress: null` / `unmeasured` とする。組織ノートやAIの発言を達成の根拠にしない。
- 組織非稼働、部門未稼働、責任者不在・退職・死亡などを `blocked` と理由で表す。条件不足になっても完了済み研究の証拠は保持する。目標を表示・評価しても、部門設立・任命・研究・支出は実行しない。
- `/org-goals [SCOPE]` は現在の一覧または指定組織を表示。`/org-goal-review SCOPE` は現在の評価を観測として保存。`/org-goal-history SCOPE [LIMIT]` は既定20件、最大100件の履歴を表示。
- 評価は既存 `events` に `organization_goal_review` としてトランザクション内で記録。状態が同じなら日付だけが進んでも重複しない。責任者・目標の状態・根拠が変われば新しい評価を記録。世界線とゲーム内日付を分離し、未来の評価は参照しない。
- 通常会話で経営補佐には全目標、在職人物には全社目標と現在責任者を務める稼働部門だけを供給。役職交代で旧責任者の部門情報へのアクセスを解除。仮面談・定型挨拶には追加しない。
- 目標は会話処理で追加し、個人計画が再利用する `speaker_context` は維持。導入だけで既存個人計画を失効させない。目標の計画候補への反映は07-03B以降。

### 検証

新規18件：階層、読み取り時の無変更、未設立部門、実任命、研究完了・欠落、親目標の過大評価防止、ノートとの区別、担当者失効、非稼働会社、閲覧制限、入力検証、評価の重複防止、世界線・未来日付の分離、書込み失敗時のロールバック、会話コンテキスト、個人計画互換性、再起動、オフラインCLI。

```text
python -X utf8 -u -m unittest discover -s tests -v
Ran 210 tests in 13.529s
OK
```

テストはメモリ内または一時DBで実施。Gemini実接続は行っておらず、会話連携は模擬AIでのコンテキスト検証。開発ログは `dev-progress.log`（Git除外）へ追記。

### 範囲と次工程

この工程は暫定目標の参照・評価・履歴基盤。任意の目標作成・編集・廃止、優先度編集、組織目標の日次自動評価、部門への予算・人員配分、部門間依頼、AIの自動計画生成は未実装。評価履歴の検索にはSQLite JSON1を使用し、大規模履歴への専用索引は未追加。DBスキーマ変更なし、目標操作のAPI呼出し0回。

次は **07-03B：部門の業務計画と活動候補**。その後、07-03C人員・業務配分、07-03D部門間連携、07-03E意思決定・予算要求、07-03F統合検証を予定。

実装時点のローカルフォルダには `.git` がなく、変更はローカルに保存した。後述のGitHub更新では接続済みGitHubツールを使い、既存の開発ブランチに反映する。mainへの統合は別工程。

### 07-03A 実Gemini検証準備

2026-12-14 JST、ユーザーのターミナルでモデル一覧の取得成功を確認。`gemini-3.5-flash-lite` を含む応答を確認したが、一覧取得だけでは生成や07-03Aの意味的な応答の正しさは未確認。

`verify_gemini_0703a.py` を追加。キーを設定済みのターミナルから起動し、メモリ内の一時世界で研究1件完了（6件中1件、16%）を用意する。研究責任者、未任命職員、責任者交代後の旧責任者の順で3回だけ通常会話を呼び出し、JSON形式・供給情報の範囲・世界状態の無変更を確認する。回答と確認基準はJSONレポートと開発ログに保存。意味的な妥当性は実際の回答を読んで判断し、スクリプトの終了コードだけで完全成功とはしない。

既存の利用量台帳と上限を使用し、エラー時は停止する。セーブDBは開かない。検証スクリプトの模擬テスト2件成功（0.076秒）。直前の本体回帰試験210件とは別に実施。

### GitHub更新時の検証（2026-12-14 JST）

ユーザーの依頼により `sora1189/jp-world-simulator` の `feature/autonomous-world` を更新対象とした。確認時点の先頭は `aa41e7c81ef9a62a96b406050177a8360bdba965`（07-02E）。DB、APIキー、実行ログ、実Gemini応答レポートは公開対象に含めない。

検証スクリプト追加後の全回帰試験：`Ran 212 tests in 9.440s` / `OK`。Geminiの認証・モデル一覧取得は成功しているが、3回の実生成による07-03A検証結果は未取得のため、実応答検証済みとは扱わない。

### 07-03A 実接続検証・役職誤認への修正（2026-12-14 JST）

ユーザー実行の07-03A検証は3/3 API/JSON/閲覧範囲/世界無変更が成功したが、意味的検証では2/3のみ合格。研究責任者ウーは6研究中1件完了・16%、全社目標は未測定と回答。未任命ハモンドは権限外の研究/財務情報を断定せず。交代後の旧責任者ウーは具体的な研究進捗値を漏らさなかった一方「私が担当している遺伝子研究部門」と現在の役職を誤認した。従前のコンテキストは appointments=[] で正しかったが、モデルが専門性と現職を混同した。

会話の指示に現在の任命のみが現職の根拠であること、空リストなら現在部門責任者を務めていないこと、専門性・過去の担当と区別することを明示。通常会話の実AI入力に current_appointment_grounding を追加。speaker_context 自体は変更せず、既存個人計画の署名互換性を維持。模擬テスト1件追加、全テスト予定213件。改修後のユーザー実Gemini再検証は未実行。生成内容の役職正確性は保証されず、誤認が続く場合は決定論的回答や回答後検証を検討する。main変更なし。

### 07-03A 実Gemini再検証合格（2026-12-14 JST）

ユーザーが修正版 verify_gemini_0703a.py を実行。Geminiモデル認証・3回の生成と形式・世界状態不変の機械検証に成功。意味的内容も3/3合格：ウー（研究責任者）は6件中1件完了・16%、全社目標未測定と正確に回答。ハモンド（未任命）は権限外の研究・財務詳細を断定せず。交代後ウーは「現在、私はどの部門の責任者も務めておりません」と明確に回答し、担当外の進捗数値も不開示。従前の現職誤認を今回の実走では再現せず。シナリオ3例の合格であり、モデルの全出力が常に正しい保証ではない。追加後の全213件自動テストのユーザー実行結果は未受領（GitHub更新前212件成功の記録はあり）。07-03A機能・実AI試験を受入れ、次は07-03B。ただし全213件の回帰確認を推奨。main変更なし。

## 07-03B — 部門目標から活動候補と非実行計画（2026-12-14 JST）

07-03Aの実Gemini3ケースはユーザーによる再試験で意味的にも3/3成功（旧責任者ウーが現職なしと正しく回答）。213件全体の回帰試験について今回のユーザー発言は「問題ないよ」であり、件数・所要時間のログは未受領。

### 実装

`jp_core/department_plans.py` を追加。9部門のうち責任者が有効で部門が稼働中のものについて、07-03Aの部門目標から候補を決定論的に提示。研究部門では既存 `duties.research_options` の研究権限・在庫・研究前提条件を再利用し、実際に現在可能な購入・研究開始の選択肢を表示。その他の部門では暫定の検討事項整理（`draft_only`）のみを提示。候補はAIが任意のコマンドを発明できない構造。未設立・無責任者・達成済み・ブロック中の部門目標から候補を作らない。部門間の依頼や予算を伴う新しい権限はまだ追加しない。

`DepartmentPlans.propose` は責任者自身の性格、部門目標、部門ごとの正式ノート、選択可能な候補のみをGeminiに送り、厳密なJSON応答 (`choice,reason,steps`) から1件または `none` を選択。モデルへ厳密なchoice列挙スキーマを渡す。これは文章の提案だけで、業務/支出/承認/配属等の自動実行はしない。保存は世界線別の既存events `department_goal_plan` に限定し、無変更入力は再生成せず同じ案を再利用。日付だけでは失効せず、責任者・目標・選択肢・本人情報・正式ノートの変化で失効、モデル生成の途中変更も検出して不採用。現在案を`stale`で判別。新DBテーブルは不要。旧個人計画と既存研究の承認パスは変更なし。AI APIは明示的な計画生成時のみ通常最大1回。

CLIに `/dept-plan-options 部門ID`, `/dept-plan-review 部門ID`, `/dept-plan-current 部門ID`, `/dept-plan-history 部門ID [1..100]` を追加。GitHubの開発ブランチのみ変更、mainは保護。

### 検証

`tests/test_department_plans.py` に10テストを追加。未任命時の候補なし、全社スコープ拒否、暫定草案のみ、実研究権限、無実行/同一案再利用、責任者交代・途中変更拒否、`none`/不正JSON、世界線分離、正式ノート変更による失効、日付のみでの再生成禁止を検査。全テストの期待総数223件（既存213＋追加10）。**本ターンではローカルPython試験および実Gemini試験は未実施**。ユーザーのPowerShellで試験し、結果を確認してから07-03Bを受け入れる。

### 次工程

07-03Cでは部門内の担当者・業務配分、07-03Dでは部門間依頼、07-03Eで経営者による組織予算・承認の適切なフロー、07-03Fで総合検証に進む。現状の03B提案は自動実行待ちキューや承認対象ではない。

### 07-03B 受入れ試験成功（2026-12-14 JST）

ユーザーのWindows PowerShellで `python -X utf8 -u -m unittest discover -s tests` を実行し、**Ran 223 tests in 12.145s / OK**。ゲーム内1985-06-06、研究責任者wu、既存の6研究のうち2件完了33%。`/dept-plan-options dept_research` が配列解析の研究資材270個・$27,000の候補 `dept_research:stock_research_sequence` を正しく提示。Gemini `gemini-3.5-flash-lite` による `/dept-plan-review dept_research` は1 API呼び出しで同候補を選択し、理由と仮想ステップ3件を生成。イベントに `plan_id=9fb81a11945d41c0beb3465a050d1d49` を保存。`/dept-plan-current dept_research` はイベント276、`status=proposed`, `stale=false`。資材購入や研究開始は自動実行せず、承認権限・既存個人計画は維持。07-03Bを受入れ、次は07-03C部門内の人員・業務配分。実Geminiでの同一案再利用は未実行（自動テストで確認）。main未変更。

## 07-03C — 部門内の人員・業務配分候補（2026-12-14 JST）

07-03BはユーザーPowerShellで223/223件（12.145秒）合格し、実Geminiから研究部門の在庫不足270個・$27,000に対する計画を1回のAPI呼び出しで生成、`stale=false`で保存。07-03Cはその**既存の部門計画を情報源**として、提案ステップ単位の実名職員の検討候補と責任者を読み取り、経営者が任意に非拘束の分担案を記録できるようにする。

### 実装

`jp_core/work_allocation.py`: `WorkAllocation.options(scope)` は有効な `DepartmentPlans.current(scope)` がある部門のみAI生成済みのステップを `proposed_only` で列挙。未選択・未任命・旧計画・現在の計画が失効している場合は `plan_required`。在職・生存・InGen所属の**実名人物のみ**を候補表示し、他の稼働部門の責任者は除外（勝手な引抜防止）。今の部門責任者は `current_head`、その他は `candidate_only` として区別し、利用可能な稼働時間・正式な部門所属はいずれも `unknown/not_recorded` と明記。ゲーム内社員総数だけから個人を創作せず、AIの文章を実行済みの作業と解釈しない。人物の基礎専門領域は暫定 `personality` 定義のみ使用し、他者の個人目標・関係・交渉内容は出さない。

`WorkAllocation.preview(scope,step-id,person-id)` は実際の計画・候補を再計算し、ハッシュ署名付きの**相談用プレビュー**を返す。`record(preview)` は経営者が確認した後に世界線別 `department_allocation_proposal` イベントだけを保存する。対象の作業・職員・責任者・候補プールが変わっていたら拒否。重複の直近案は再保存せず、単なる日付経過では無効にならない。**配属・契約・人員予約・研究開始・支出・進捗は変更しない**。専用DB表・DB移行・Gemini生成は不要で、利用0API。

CLI: `/dept-staff 部門ID`, `/dept-work-propose 部門ID step-番号 職員ID` （yes/はいで記録のみ）、`/dept-work-history 部門ID [件数]`。既存の `/dept-plan-*` と並列で動作し、旧個人計画や研究承認には介入しない。

### 検証

`tests/test_work_allocation.py` に11件のテストを追加。計画なし、架空人員の排除、他部門責任者の除外、非拘束・重複排除、現責任者の区分、異動・採用による旧プレビュー失効、改ざん拒否、世界線分離、日付単独の非失効、再起動後の履歴を検査。期待自動テスト総数 **234件**（既存223＋新規11）。**GitHub上で実装済み、ユーザーのPowerShellでの回帰試験待ち**。main変更なし。

### 制約・次工程

実際の配属・部門所属・個人別稼働時間・同時稼働競合の管理は現行データモデルにないため、03Cでは推測も確定も行わない。03Dでは部門間の承認を伴う依頼、03Eでは予算・人員の正式な承認、03Fで総合試験を実装する。07-03Cの記録は**配置完了ではなく提案の履歴**である。

### 07-03C 受入れ試験成功（2026-12-14 JST）

ユーザーのPowerShell実行で `Ran 234 tests in 6.166s / OK`（既存223＋新規11）。実世界線 `2ae1c535-d859-4fd7-b130-8fceb5cc8a10` の1985-06-06において、`/dept-staff dept_research` は先行07-03B計画 `9fb81a11945d41c0beb3465a050d1d49` を参照し、ウーの計画から3ステップ（調達リスト作成、実験環境整備、安全性・再現性確認）をすべて `proposed_only` として表示。候補には実名のハモンド、マルドゥーン、ネドリー、ウーを列挙。ウーは `current_head`、他3名は `candidate_only`。全員の個人稼働時間 `unknown`、正式部門所属 `not_recorded` と表示。

`/dept-work-propose dept_research step-1 wu` を経営者が yes 承認し、`discussion_recorded` / `record_id=89de0fccb0bc41729bd472d99511d6c2` / `action_executed=false` を確認。`/dept-work-history dept_research` でイベント277、部門と作業・担当候補・元計画IDを保持していることを確認。新しいAPI生成0回。配属、支出、研究、業務実行は行っていない。07-03Cの基礎を受入れ、次は07-03D部門間の依頼・連携。main変更なし。

## 07-03D — 部門間の連携・依頼（2026-12-14 JST）

07-03CはユーザーのPowerShellで234/234件（6.166秒）成功。実ゲームのイベント277にウーの検討分担案を `action_executed=false` で保存・再読込できた。

### 実装

新規 `jp_core/department_requests.py` の `DepartmentRequests` により、稼働中の依頼元部門が保存済みの有効な07-03B部門計画から1つの作業ステップを選び、別の稼働中の部門に情報提供・調整を依頼する。依頼元責任者と計画の最新性を検証し、依頼先の状態を確認。権限外情報・支出コマンド・個人の関係や契約は依頼文に含めない。AI APIなしで、全て決定論的な読み取り・イベント保存。

状態は `pending` → `accepted` / `declined` / `stale` の履歴。依頼先の部門が稼働中でも責任者不在なら `awaiting_head` として保留し、現在有効な責任者が任命されるまで回答不可。依頼先の現責任者だけが応諾・辞退の名義になる。依頼元の計画・役職・関連作業が変化した場合、回答時に `stale` として処理し、古い依頼を実行可能な承認へ転換しない。重複の同一計画・同一作業・同一相手先への依頼は再作成せず、日付だけで失効しない。履歴は既存 `events` の `department_request_sent` / `department_request_response` を世界線別・ゲーム日時別で収集。永続テーブル追加なし。

CLI追加：`/dept-request-preview 依頼元 依頼先 step-番号`, `/dept-request-send 依頼元 依頼先 step-番号`（経営者のyes確認）、`/dept-requests [部門ID] [件数]`, `/dept-request-respond 依頼ID accept|decline`（経営者のyes確認）。受領の `accepted` は情報共有・協議への同意**のみ**。研究・資材購入・部門の仕事開始・新規採用・人員配属・予算執行を意味せず、部門間の依頼や回答をAIに勝手に実行させない。07-03Eで正式な予算・経営承認のフローを別設計する。

### 検証予定

`tests/test_department_requests.py` に12件：計画なし拒否、データ漏洩防止、依頼先無責任者からの後日受諾、辞退と二重回答拒否、重複防止、元計画・元責任者の変更時失効、不正範囲・作業・回答拒否、改ざんプレビュー拒否、依頼送信前の責任者変更拒否、世界線分離・履歴制限、SQLite再起動・日付経過を確認。全テスト期待件数246件（234＋12）。**本ターンのローカルPython実行とゲーム内での実試験は未実施**。ユーザーのPowerShellで結果を取得してから受入れを判断。main未変更。

### 07-03D 受入れ試験成功（2026-12-14 JST）

ユーザーのPowerShellで `Ran 246 tests in 7.958s / OK` を確認（既存234件＋新規12件）。実データベース `jp_org_test.db` を `jp_org_test_before_0703D.db` にバックアップ後、世界線 `2ae1c535-d859-4fd7-b130-8fceb5cc8a10` でオフラインCLIを起動。ゲーム内1985-06-06に `/dept-request-preview dept_research dept_finance step-1` がウー（研究開発部）から財務部門への「不足している研究資材の調達リストを作成する」という依頼候補を表示。財務部門の責任者不在につき `recipient_head_id=null` / `delivery=awaiting_head` を正しく返した。

`/dept-request-send dept_research dept_finance step-1` をユーザーがyesで承認し、`status=pending`、`request_id=2cfd5923f6aa47e1a8eb30e5f0420b03`、`action_executed=false` の保存結果を確認。`/dept-requests` でイベント278を読み戻し、依頼内容・ゲーム内日付・依頼元計画ID `9fb81a11945d41c0beb3465a050d1d49`・`response=null` を確認。今回の実地試験で受諾・辞退は未実行（自動テストでは検証）。API生成・支出・資材購入・研究・人員配置は行わず。07-03Dの基礎機能を受入れ、次工程は07-03E経営判断・予算要求。main未変更。

## 07-03E — 経営判断・予算要求（2026-12-14 JST）

07-03D受入れ：ユーザーのWindows環境で246/246件（7.958秒）成功し、研究部から財務部へ情報共有依頼（イベント278、ID `2cfd5923f6aa47e1a8eb30e5f0420b03`）をpending / awaiting_headで保存、支出・実行なし。

### 実装

新規 `jp_core/budget_requests.py` の `BudgetRequests` は、既存の有効な部門計画から `executive_request` という定量的な経営承認候補を取り出し、事前定義の費用だけで予算要求を組み立てる。`draft_only` の部門計画から架空の金額を作らない。責任者・部門稼働・現在計画・候補の種類・金額を確認してからプレビューを返す。米ドルとセントを区別し、現時点の会社残高と必要額を表示。これは資金繰りの一時点の確認で、予算を取り置かず、別支出への排他制御も行わない。

経営者のCLI確認操作だけで `department_budget_requested` を保存、`pending` として管理。`/budget-decision ID approve|reject [理由]` の再確認により承認・却下を `department_budget_decided` イベントに記録し、過去の決定を保持。現時点で責任者または対象計画・候補が変わった場合は `stale`、承認時の会社残高が不足する場合は拒否して `pending` を維持する。重複の同一計画・候補の要求は重複作成しない。日付だけでは失効しない。世界線別・ゲーム日時別に既存イベントテーブルへ保存するので、DBマイグレーションなし。API呼出し0回。

**重要**：`approved` は「予算要求を経営者が審査し了承したという記録」のみ。`reservation_cents=0` / `action_executed=false`、現金残高・在庫・研究・雇用を一切変更せず、将来の支出可能性も保証しない。実際の資材購入・プロジェクト開始には従前どおり別途コマンドゲートウェイでの明示的な承認が必要。部門への金額別予算口座・資金拘束・予算執行権の委任はこの工程ではしない。

CLIを4種追加：`/budget-preview 部門ID`、`/budget-submit 部門ID`（確認後に依頼を記録）、`/budget-requests [部門ID] [1～100]`、`/budget-decision ID approve|reject [理由]`（確認後に審査結果を記録）。

### テスト・受入れ条件

`tests/test_budget_requests.py` に12件追加。未任命・無計画拒否、既存の研究費用根拠、非支出の提出/承認、却下/二重判断防止、同一要求の重複防止、金額未定義の草案拒否、計画・責任者変化時の失効、残高不足時の承認拒否、入力改ざんと残高変更時の旧プレビュー拒否、世界線・入力検証、再起動・日付だけでの非失効を確認する。期待テスト総数**258件**（既存246件＋新規12件）。**新規コードのローカルPython実行と実ゲーム試験はまだ行っていない**。ユーザーのPowerShellでテストと承認／残高不変確認を実施してから受入れ判断する。main未変更。次は07-03F総合検証。

### 07-03E 受入れ試験成功（2026-12-14 JST）

ユーザーのWindows PowerShellで `Ran 258 tests in 7.539s / OK`（既存246＋新規12）を確認。`jp_org_test.db` を `jp_org_test_before_0703E.db` にバックアップしてゲーム内世界線 `2ae1c535-d859-4fd7-b130-8fceb5cc8a10`、1985-06-06でオフラインCLIを実行。`/budget-preview dept_research` が研究部門責任者ウーの計画 `9fb81a11945d41c0beb3465a050d1d49` から配列解析研究資材270個分 `$27,000`（`estimated_cost_cents=2700000`）を表示。事前残高は `852120834` cents、`affordable_at_preview=true`。`/budget-submit dept_research` に yes で提出し、イベント279、要求ID `07ea6b5cf96a45b291295b562600fb5b`、状態pendingを履歴で確認。

最初の2回はCLIに文字列 `要求ID` をそのまま入力して拒否され、有効な要求状態は未変更。正しいIDを使った `/budget-decision 07ea6b5cf96a45b291295b562600fb5b approve 研究資材調達の予算要求を承認` に対し、yes入力後 `status=approved`、`action_executed=false`、`reservation_cents=0` を確認。`/budget-requests` にイベント280、`actor_id=player`、承認理由を含む判断履歴が反映。予算承認は支出や購入ではなく、別の明示的な承認経路を維持。07-03E受入れ完了。次工程07-03F組織活動総合検証。main変更なし。

## 07-03F — 組織活動の総合検証（2026-12-14 JST）

07-03EはユーザーのWindows環境で258/258件（7.539秒）成功。研究資材270個・$27,000の予算要求（イベント279、ID `07ea6b5cf96a45b291295b562600fb5b`）を経営者が承認し、イベント280で `approved`、`action_executed=false`、`reservation_cents=0` を確認。資金移動・購入は未実行。

### 07-03Fの実装と受入れ基準

新規 `tests/test_phase07_integration.py` に8件の独立したオフライン統合テストを追加。1) 07-03Aの組織目標・07-03Bの部門計画・07-03Cの作業担当候補・07-03Dの部門間連携・07-03Eの予算提出/承認を同じ一時世界線で順番に処理し、業務・資金・在庫・世界スナップショットが変わらないことを確認、2) 財務部門責任者不在から任命後の依頼受諾、3) 研究責任者交代による旧計画・担当候補・依頼・予算判断の失効、4) 正式部門ノートによる再計画の必要性、5) 現金残高不足での予算承認拒否、6) 二重提出・二重決定防止、7) 複数世界線の履歴隔離および同一条件で0 APIの再提案、8) SQLite再起動と1日経過後も記録が維持されることをチェック。ユニットテストのカウントは258+8＝**266件予定**。

追加した `verify_phase07_03f.py` はこの8件だけを個別に実行する専用ランナー。**Gemini API・ネットワーク・本番セーブDBへのアクセスなし**。すべてメモリまたはOSの一時ディレクトリに作成したテスト世界線を使用。現行の07-03A〜EのモデルやCLI実装の変更はなく、既存ユーザーの `jp_org_test.db` は触らない。実Gemini生成を改めて行わないのは、07-03A/07-03Bでそれぞれ実接続検証済みであり、今回の焦点を部門横断の権限と状態整合性に限定するため。

PowerShell：`python -X utf8 -u -m unittest discover -s tests` で266件を確認し、`python -X utf8 -u verify_phase07_03f.py` で8件専用結果を確認。**2026-12-14時点では新しいテストのWindowsローカル実行結果は未受領**。全件合格後に07-03Fおよび07-03全体を受入れ、次工程07-04へ進む。main未変更。

### 07-03F 専用統合テスト合格（2026-12-14 JST）

ユーザーのWindows PowerShellにて `python -X utf8 -u verify_phase07_03f.py` の結果 `Ran 8 tests in 0.835s / OK`、`[PASS] 07-03F: all 8 integrated checks passed.` を確認。07-03A〜Eの一時世界線での横断検証8ケースがすべて成功。Gemini API不要、本番・既存試験セーブを操作しない。07-03Fの専用テストは合格。**ただし新規追加後の全266件の回帰試験ログは未受領**のため、07-03全体の最終受入れは全件回帰の確認後とする。main未変更。

## Phase 07-04 — ゲーム内スケジューリング・経営判断インボックス（2026-12-14 JST）

**方針変更：小工程ごとの手動確認を廃止し、07-04は一括実装・一括テストに統合。** 開発ブランチ `feature/autonomous-world` のみ変更し、`main` と既存セーブは保護する。

### 実装範囲

- `jp_core/organization_scheduler.py`: `OrganizationScheduler` はゲーム内日付に連動する週次（7日ごと）の経営レビューを提供。既存世界では初期状態OFF。経営者が明示的にONにすると、世界線別 `organization_schedule` テーブルに設定と次回レビュー日を永続保存。OFFで停止、再ONで当日から7日後に再設定。ゲームの`advance`による毎日の進行処理がスケジュールを照合し、期限到来時に`organization_cycle_review`イベントを1件保存。期限を過ぎていたらまとめて1件のレビューに合算し、同じ日の再実行では二重記録しない。
- 経営者向け`inbox`は定期実行とは独立に**常に現在の組織状況をリアルタイム評価**。稼働中の部門について、未任命責任者／有効な部門計画がない・失効／部門間の依頼待ち・担当者不在・再評価／予算要求の承認待ち・残高不足・計画失効を優先度順に最大100件表示。全て`review_only=true`。
- `jp_core/commands.py` の `AtomicManagement.after_day` に既存日次処理後の任意スケジューラー呼出しを追加。表が存在しない旧セーブへの日次処理は変更なし。スケジューラーがOFFならレビューイベントなし。
- `executive.py` に `/org-schedule-status`、`/org-schedule-on`（確認あり）、`/org-schedule-off`（確認あり）、`/org-cycle-tick`、`/org-inbox [件数]`、`/org-cycle-history [件数]`を追加。
- `tests/test_organization_scheduler.py` 9件を追加。初期OFF・インボックスは参照のみ、ON/OFF冪等、7日経過時の自動レビュー、3週で3件記録、部門間依頼と予算の優先度付き表示、経営者回答後の更新、責任者交代時の再評価、不正入力拒否、SQLite再起動と世界線分離を検証。
- `verify_phase07_04.py` を追加。既存266件＋新規9件の**計275件**を一括検証。新たなPythonライブラリ、Gemini API、ネットワーク不要。テストはメモリ・一時ディレクトリの世界のみ使用する。

### 権限とゲーム性の境界

**自動化対象はスケジュール・観測・報告のみ**。本工程ではAIが勝手に部門計画の再生成、職員への指示、部門間依頼の送信・回答、予算承認、採用、研究開始、資材購入を行わない。過去の`approved`予算審査は現金引当や購入許可ではなく、`reservation_cents=0`のまま。現実のゲーム内業務が進行するのは、これまで通り経営者の別途実行承認と既存のシミュレーションだけ。週次レビューによる現金変化なし。ただし`advance`そのものに従来からある給与・施設維持費・稼働中研究費は通常どおり発生する。

**今回の統合検証はGitHub実装後のユーザーWindowsで1回のみ。** 一括検証：
`python -X utf8 -u verify_phase07_04.py`
期待表示：
`[PASS] Phase 07-04 acceptance: 275 tests passed.`
この開発記録を作成した段階ではまだ実行ログを受領していないため、07-04受入れ合格とは記載しない。

### 07-04 一括受入れ試験成功（2026-12-14 JST）

ユーザーのWindows PowerShell環境で `python -X utf8 -u verify_phase07_04.py` を実行し、**Ran 275 tests in 8.874s / OK**、**[PASS] Phase 07-04 acceptance: 275 tests passed.** を確認。既存266件＋新規9件の一括回帰試験がすべて成功。個別コマンドの追加手動検証はユーザー方針に沿って省略。07-04の週次観測・経営者向け案件一覧・永続スケジューラーを受入れ完了とする。次の開発は小工程ごとに確認を挟まず、大きなまとまりで実装・一括テストする。main未変更。

## Phase 07-05 — 職員・部門の内部下書き活動（2026-12-14 JST）

前工程07-04はユーザーのWindowsで275件の一括テストを実施し、**275/275件（8.874秒）PASS**。新規開発はより実際のゲーム内時間に連動した自律的な部門内部活動を対象とし、ユーザー要望に従って細分化せず一括更新・一括試験。

### 実装

- `jp_core/department_desk_work.py`：週次レビューが**明示的にONで期限到来した場合のみ**、稼働部門の有効な部門計画に記載された次の1作業ステップから、部門責任者名義の**検討資料の下書き**を1件作る。各部門最大1件/週、同じ計画の同じステップは二重作成しない。資料には目標・選択候補・手順タイトル・実務実行ではないことを明記し、`draft_only=true` / `work_completed=false` / `action_executed=false` / `api_calls=0`。
- 計画失効・部門責任者交代時は既存の未確認下書きを`cancelled`に遷移し、新しい計画がない限り作成停止。`/desk-ack 計画ID step-N`で経営者は内容を確認した旨のみ記録できるが、実務の完了・予算審査・購入の承認にはならない。確認済みは`reviewed`としてイベントに保存。
- `jp_core/organization_scheduler.py`：週次レビューの内部に下書き生成を連結し、イベント`organization_cycle_review`に生成・中止一覧を保存。経営者向け `/org-inbox` に未確認・現在有効な下書きだけを `department_draft_review` として通知。手順の新規生成、Gemini呼出し、部門間の自動送信、予算要求の自動提出や自動承認は行わない。
- `executive.py`：`/desk-work [部門ID] [件数]` で履歴参照、`/desk-ack 計画ID step-N` で非実行の確認。以前のスケジュールON/OFFコマンドをそのまま使用。
- 履歴は既存DB内の新規 `department_desk_work` テーブルに保存（世界線・部門・計画ID・ステップごとにユニーク）。既存セーブでは週次スケジューラーがデフォルトOFFであるため、新たな活動は発生しない。経営者の明示的なON以降の7ゲーム日ごとに作成される。

### 試験

新規`tests/test_department_desk_work.py` に8件（OFFで作成しない、週次1件の生成と安全フラグ、二重実行防止、複数週で手順を段階処理、確認と通知の消去、責任者交代で失効、入力検証と権限境界、世界線分離・再起動、既存の給与等を除く金銭／資材への無影響）を追加。**既存275＋新規8＝283件**の一括検証を `python -X utf8 -u verify_phase07_05.py` に統合。ユーザーの実施ログを受け取ってから受入れ判定する。main未変更。

### 境界・次段階

本工程は**計画の下書き準備の自律化**であって研究の実行・施設建設・個人への実際の割当ではない。資料の内容は既存のAI計画から安全に引用するだけで、部門責任者の独自判断を毎週Geminiで生成するものではない。今後の実質的な実務自律化は、人員稼働・部門所属・予算予約などの実体データモデルが整ってから、費用発生しない内部作業と経営者の承認を要する外部作業を区別した上で進める。

### 07-05 一括受入れ成功（2026-12-14 JST）

ユーザーのPowerShellで `Ran 283 tests in 20.493s / OK`、`[PASS] Phase 07-05 acceptance: 283 tests passed.` を確認。既存275件＋新規8件がすべて合格。07-05は一括受入れ完了。ユーザーがPowerShellの `PS ...>` プロンプトで `/desk-ack 計画ID step-1` を実行したところPowerShell標準の `CommandNotFoundException` が発生したが、これはCLI独自コマンドをゲーム外で実行したためであり、Pythonコード内の不具合を示すものではない。`/desk-ack` は `python executive.py --db jp_org_test.db <world_id> --no-memory` 起動後の `指示>` でのみ使用する。さらに下書き確認はスケジューラーON後、ゲーム内7日以上の経過により作成された既存の `draft_prepared` が必要であり、`計画ID` は実際の `plan_id` に置換する。開発方針に従い追加手動試験は要求しない。main未変更。

## Phase 07-06 — 職員配属と日次の内部実務進行（2026-12-14 JST）

前工程07-05はユーザーのWindowsで **283/283件（20.493秒）PASS** を確認。07-06はユーザーの「実際に職員が仕事を担当し、日数経過で業務が進む仕組み」を実装する工程。従来どおり開発ブランチ `feature/autonomous-world` にまとめて実装し、一括テストのみ要求する。

### 新規実装

- `jp_core/staff_operations.py`：新規 `StaffOperations`。経営者が**既に雇用済みのInGen職員を活動中の部門に明示的に登録**し、業務能力として`analysis` / `administration` / `technical` / `operations`のいずれか、1～5のゲーム用能力値を設定。能力は設計仮定であって映画設定や実在の職員の実績から推測しない。1職員1部門登録、他部門責任者の引き抜き禁止、退職・死亡・責任者交代・計画失効時の業務取消、稼働中業務がある職員は登録解除不可。
- **内部の仕事を実際に日次進行**：週次スケジューラーがONの世界では、プレイヤーによる通常の`advance`に連動し、既存の有効な部門計画から`internal_plan_documentation`型の社内検討・文書作業を、登録済み職員へ自動配分。原則1職員1日1業務・各部門最大1件進行中。開始日は0/4単位から、翌日以降に1～3単位/日進行。部門別優先能力に適合する職員を優先し、能力値と適性により速度が変化する。日付が進むと`running`→`completed`へ移行し、進捗％・作業者・開始日・完了日・作業履歴をSQLiteに永続化。同じゲーム日の二重進行防止、世界線別の記録分離。
- 進行中の内部業務は`/staff-task-cancel 計画ID step-N`で明示的に取消可能。完了した仕事は`/staff-reports`および`/org-inbox`の`internal_staff_work_report`に通知。経営者の`/staff-report-ack 計画ID step-N`で受領を記録（再受領不可）。
- CLIを追加：`/staff-enroll 職員ID 部門ID 能力区分 能力値`（明示確認あり）、`/staff-release 職員ID`（明示確認あり）、`/staff-roster [部門ID]`、`/staff-tasks [部門ID] [件数]`、`/staff-task-cancel 計画ID step-N`、`/staff-reports`、`/staff-report-ack 計画ID step-N`。
- `jp_core/commands.py`の既存`AtomicManagement.after_day`に日次進捗を追加。新規テーブル`internal_staff_members`と`internal_staff_tasks`は必要時のみ作成。元の雇用・給与データは変更しない。既存セーブではスケジューラー初期OFFのままなので、明示的にONにしない限り勤務は進まない。

### 重要な制約

**実際に進捗・完了するのは社内の情報整理・計画検討・文書作業であり、映画世界での実験や建設そのものではない。** AIが提案したステップの文言が「資材購入」「解析実施」などであっても、その外部行動を実行したことにはしない。完了したのは当該手順を検討する社内作業だけ。研究進捗・技術解除・在庫・銀行残高・雇用・部門間送信・契約は更新しない（ただし従前の`advance`による給与・維持費等は通常どおり）。学習済みGeminiは使わずAPI 0回。個別研究プロジェクトへ配属する人員の実名・工数は従前モデルでは未管理のため、本工程でその予約・競合防止まで保証しているわけではない。現在のcapacityは**内部業務同士のみ**で排他管理。

### 受入れ試験

`tests/test_staff_operations.py`に20件追加。初期OFF、登録済み職員のみ配属、日次の進捗・完了、能力別速度と適性マッチ、重複登録・登録解除、責任者交代・計画失効時の中止、同日重複進捗防止、停止/再開、世界線分離・SQLite再起動、内部実務と研究／資金の分離、完了報告と受領などを確認。新規`verify_phase07_06.py`で既存283＋新規20＝**303件**を一括回帰。追加の手動ゲーム内操作は不要。Windowsでの一括試験結果を受領するまでは「実装済み・検証待ち」とする。main未変更。

### 07-06 既存配分候補との整合性

`jp_core/work_allocation.py` の候補一覧に07-06で正式登録された部門所属・内部業務の稼働状態（available/busy）を反映。他部門の正式登録職員は候補に表示せず、未登録者の従来の`not_recorded`/`unknown`は保持。これに関する2件の統合検証を追加し、07-06全体の期待件数を**303件**へ更新。内部業務と従来の研究プロジェクトが消費するスタッフ数の統合は今後の課題として残る。

### 07-06 回帰試験の修正（2026-12-14 JST）

ユーザーWindowsで全303件を実行し、1件だけ `test_does_not_complete_research_or_buy_stock` に `KeyError: 'inventory'` が発生（他の302件は成功）。追加した職員内部業務の本体処理ではなく、シナリオ初期状態では `ingen.state.inventory` が省略可能であるにもかかわらず、テストが辞書の添字で必須参照していたため。テストで前後の在庫比較を `.get('inventory', {})` に変更した。業務本体のコード変更なし。修正後の303件一括テストのユーザー実行ログを受け取るまで最終合格とはしない。

### 07-06 一括受入れ成功（2026-12-14 JST）

修正版 `tests/test_staff_operations.py` をユーザーが `curl.exe -L -f` で取得後、Windows CMDから `python -X utf8 -u verify_phase07_06.py` を実行し、**Ran 303 tests in 10.804s / OK** と **[PASS] Phase 07-06 acceptance: 303 tests passed.** を確認。初回の1件の `KeyError: 'inventory'` はオプショナル在庫フィールドをテスト側が必須扱いしていたためで、テストを `.get('inventory', {})` に修正して解決。07-06の職員登録・日次内部作業進捗・完了報告・世界線分離と既存回帰を受入れ完了。不要な追加手動テストは省略。main未変更。なお、内部文書業務の進行と実際の研究・建設の進捗は別であり、同一職員の研究稼働との横断的工数競合は未統合。

## Phase 07-07 — 内部業務と研究・建設プロジェクトの人員管理統合（2026-12-14 JST）

07-06は2026-12-14に303/303件（10.804秒）PASS。今回の07-07は、旧来の研究・建設プロジェクトが使用する**合計人数枠**と、07-06の実名職員が使用する**内部業務人数枠**を共有する。従来の小分け手動確認を廃止し、一括実装・一括回帰試験とする。

### 実装変更

- `jp_core/project_staffing.py` を追加。既存 `ingen.staff_count` の役員を除く人数を最大稼働枠とし、進行中の研究・建設の `assigned_staff` 合計＋実行中の内部文書業務の担当者数がこの上限を超えないようにする。`project_named_staff` テーブルで既に雇用されている実名職員のうち、07-06で明示的に部門登録された適任者を、プロジェクト開始時に任意の実名枠として割り当てる。実名の枠が不足しても旧来の匿名の人員枠を残すため、既存ゲームの研究・建設の操作が不必要に失敗しない。実名職員は複数のプロジェクトに重複割当せず、内部業務中の職員を実名プロジェクトへ無断で引き抜かない。
- `jp_core/simulation.py`: `start_project` の既存の前提条件・日数・費用・必要人数と経営者の承認経路を維持し、実際の開始トランザクション中に全体稼働枠を再確認。進捗は原則1単位/ゲーム日。**担当する登録職員が部門適性に一致し能力値4以上の場合のみ**、ゲーム内バランス上の仮定として3日おきに追加1単位の作業進捗を加える。進捗100%達成時の研究・技術解放・施設稼働・人件費は既存処理に任せる。これは実際の研究・建設の所要日数を一部短縮し得る仕様変更。技能補正分は `project_staff_skill_bonus` 監査イベントで記録。完了時にプロジェクトの実名配属を解放し、`project_named_staff_released` を残す。実名配属がない旧セーブでは従前の進捗速度（1日1単位）を維持する。
- `jp_core/staff_operations.py`: 日次社内文書業務を開始する前に、研究・建設の占有枠を考慮して空き人数を再計算。研究・建設に実名配属されている職員は内部業務候補から除外し、`/staff-roster` に`busy`、`project_assigned`を表示する。実名プロジェクト配属中は `/staff-release` を拒否。稼働できなかった日も1日1回の処理済みマークを記録して同日重複を防止する。停止・再開・従来の週次観測設定を変更しない。
- `jp_core/work_allocation.py` は従来の07-06連携を通じて新たにプロジェクト参加中の実名職員を`busy`として表示。
- `executive.py`：`/staff-capacity` で総人数枠・研究建設枠・内部事務枠・残り人数・二重計上の有無を表示。`/project-staff [プロジェクトID]` で、個別研究・建設の進捗・実名担当者・匿名スタッフ枠・技能補正後の有効作業量を確認する。表示専用、API 0回。

### 一括受入れ試験

新規 `tests/test_project_staffing.py` 17件を追加。旧来の匿名枠、実名登録、同一職員の内部/研究重複回避、総人数上限、複数実プロジェクトの重複回避、技能補正の進捗、技能不足時の従来速度、完了時解放、外部実行の未承認禁止、予算・在庫との分離、世界線の隔離、SQLite保存再開、失敗した研究開始での配属漏れ防止、定員報告を検証。既存303件＋17件＝**320件**。新規 `verify_phase07_07.py` で1回の全体回帰を実施し、ユーザーのWindows試験結果を受け取ってから07-07の受入れを判定。実際のゲームセーブに直接書き込まず、メモリ/一時世界のテストのみ実行。main未変更。

### 制約

既存の `assigned_staff` は「匿名を含む人数」であり、名前の記録がない既存研究プロジェクトに過去の職員配属を捏造しない。研究・建設の費用や資材をAIが勝手に使う機能は実装しない。個別職員の曜日別勤務・欠勤・複数名からなる専門チームや物理的な勤務時間の厳密管理は次の開発候補とする。

### 07-07 一括受入れ試験成功（2026-12-14 JST）

ユーザーのWindowsコマンドプロンプトでGitHubコミット `c51ed9c9c2a6df01351164b47443df7e0dda3195` の変更7ファイルをダウンロードし、`python -X utf8 -u verify_phase07_07.py` を実行。**Ran 320 tests in 11.684s / OK**、**[PASS] Phase 07-07 acceptance: 320 tests passed.** を確認。既存303件＋07-07新規17件の一括回帰が全件合格。実名職員・匿名人数枠の併存、内部業務と研究・建設との総人数上限、技能補正、完了時の解放、旧セーブ互換性等の自動試験を受入れ完了とする。追加の手動ゲーム内試験はユーザーの開発方針に従って省略。main未変更。

## Phase 07-08 — 勤務日・休暇・疲労・回復と業務効率（2026-12-14 JST）

前工程07-07はユーザーのWindowsで320/320件（11.684秒）合格し、GitHub受入れ記録済み。今回も開発ブランチ `feature/autonomous-world` に機能をまとめて実装し、最後に全件回帰を1回実行する。

### 実装

- `jp_core/staff_wellbeing.py`：**世界線ごとの明示的なON/OFF**を`staff_wellbeing_config`へ永続化。旧セーブはデフォルトOFF（勤務日・疲労によるペナルティなし）。ONの世界では、ゲーム内の月～金を勤務日、土日を休日とする単純なゲーム用勤務カレンダーを使用。正式登録済み職員の疲労（0～100）、日次の勤務可否、休暇予定、出勤履歴を世界線ごとにSQLiteで保存。値は法制度・映画設定の再現ではなく**ゲームバランス上の暫定仕様**。
- 業務中の登録職員は、通常の勤務日に疲労が15上昇。休日・休暇・非稼働日・疲労回復日は25回復。勤務前疲労が80以上ならその日の勤務を休んで回復する。日次出勤記録は`(world_id,person_id,game_date)`単位で重複防止。追加の賃金・休暇手当や資金移動は発生しない。
- 経営者は将来日付の連続1～30日の休暇を明示的に登録・取消可能。重複、過去日付、職員未登録を拒否。休暇登録により、日付が来たら自律的に休み、内部業務は中断（キャンセルしない）し、勤務日に再開する。
- `jp_core/simulation.py`：成功した日次進行トランザクション内で出勤・疲労を一度だけ計算。実名登録スタッフ**だけ**で稼働する研究・建設プロジェクトは、全員が休日・休暇・疲労休養日の場合、その日の作業進捗を0とする。匿名スタッフ枠が1名でも残る場合は、従前の1日1単位の進捗を維持。通常の日次人件費・維持費・資材消費・研究費は従前の処理どおりに発生するため、進捗が止まっても費用は生じ得る。旧セーブ・機能OFF時の進捗速度は変更しない。
- `jp_core/project_staffing.py`：技能4以上による追加進捗は**実際に勤務した日**に限定。休暇や疲労回復で初日から働けない職員は、プロジェクト新規開始時に名前付き担当者に選ばず従来の匿名スタッフ枠を使う。採用・異動・研究開始・購入の自動化なし。
- `jp_core/staff_operations.py`：部署内部の文書業務は勤務可能日だけ開始・進捗。週末・休暇・疲労回復日は既存担当者と進捗率を保持したまま休止する。
- `executive.py`：ゲーム内コマンド `/staff-wellbeing`、`/staff-wellbeing-on`、`/staff-wellbeing-off`（ON/OFFは確認入力あり）、`/staff-leave 職員ID YYYY-MM-DD YYYY-MM-DD`（確認あり）、`/staff-leave-cancel 職員ID YYYY-MM-DD`（確認あり）、`/staff-attendance 職員ID [件数]`を追加。今後の休暇や回復状況を可視化。

### 境界・検証

**職員勤務カレンダーをONにしても、経営者の研究着手・建設着手・資材調達の承認ルートは変更しない。** 各人の現実の健康状態を扱わず、疲労は純粋な架空のゲームパラメータ。休日労働や交代勤務の追加ルール、職員の生活・食事・健康管理の物理シミュレーションは将来工程。

新規 `tests/test_staff_wellbeing.py` に**19件**（旧世界OFF、ON/OFF冪等、曜日と回復、文書業務の休日停止、休暇、疲労による自動回復、実名プロジェクト停止と匿名枠での継続、技能加速の抑制、休暇事前登録の検証と取消、二重日次処理、資金/在庫への不介入、世界線分離とSQLite再読込、初日欠勤/疲労時の匿名枠フォールバックなど）を追加。**320＋19＝339件**の一括回帰は `python -X utf8 -u verify_phase07_08.py`。ユーザーのWindows実行ログ確認前は「実装済み・受入れ検証待ち」とする。main未変更。

### 07-08 受入れ試験で発見した技能ボーナス判定の修正（2026-12-14 JST）

Windowsの初回一括試験では339件中338件成功、`test_weekend_suppresses_skill_bonus` のみ `AssertionError: 6 != 7`（全実行22.721秒）。原因は勤務可否を加味した技能ボーナス判定が`elapsed_days % 3`（暦上の3日ごと）に残っており、週末の休みを挟んだ月曜日にも追加1単位が発生して6ゲーム日で研究が完了したこと。

`jp_core/simulation.py` で**技能4以上の適格者が実際に勤務した累積日数**`qualified_work_days`をプロジェクト状態に保持し、技能ボーナスを3適格勤務日ごとに発生するよう変更。休日・休暇・疲労回復の日はカウントしない。機能OFF時は毎日勤務可能のため従来の07-07の3日周期と同じ動作。既存進行中プロジェクトで新フィールドがない場合はゼロから計測開始（累積の過去勤務日は推測しない）。`tests/test_staff_wellbeing.py` に休暇・週末後の3勤務日目にだけボーナスが発生する新規回帰テストを追加し、**全体340件**に変更。

**修正後の受入れ試験はユーザー実行待ち**。前回の339件のうち338件成功だけでは合格扱いにしない。新しいGitHub変更は`simulation.py`、`tests/test_staff_wellbeing.py`、`verify_phase07_08.py`、本開発記録の4ファイルのみ。main未変更。

### 07-08 受入れ完了（2026-12-14 JST）

ユーザーが新規Gitクローン `jp-world-simulator-git` 上で `python -X utf8 -u verify_phase07_08.py` を実行し、**Ran 340 tests in 14.645s / OK** および **[PASS] Phase 07-08 acceptance: 340 tests passed.** を報告。07-08の勤務・休暇・疲労管理と旧機能全340件の回帰が合格、正式受入れ完了。今後のローカル更新は開発ブランチ `feature/autonomous-world` を `git pull --ff-only` で同期する。以前のZIP展開フォルダと既存セーブ・API設定は自動移行していないため、移行時に別途保護する。main未変更。

## Phase 07-09 — 休暇時の自動代行・復職時の引継ぎ・業務優先順位（2026-12-14 JST）

前工程07-08はWindowsの新規Gitクローンで **340/340件、14.645秒で合格**。利用者の方針により `feature/autonomous-world` ブランチに一括実装し、最後に単一コマンドでフル回帰する。main未変更。

### 実装

- `jp_core/staff_handoff.py`：世界線別に既定 **OFF** の自律代行・業務優先管理を新設。 `/staff-handoff-on` で明示的に有効化した世界でのみ、**内部文書業務**（`internal_plan_documentation`）の担当者が週末・休暇・疲労休養などでその日勤務できない場合、**同じ部署に登録され、同日に出勤可能な、別の内部作業／研究・建設に拘束されていない職員**へ一時代行する。候補がいない場合は従来どおり進捗停止。能力種別適合→能力値→IDの安定順で候補を選ぶ。すでに代行者が勤務できる場合は新たな代行者へ無用に移さない。
- 元担当者 `owner_id` を `staff_task_owners` に永続化し、戻って勤務可能になった日に同一作業を元の担当者へ返す。担当者の切替は `internal_staff_tasks.person_id` のみ更新し、作業の `progress_units`、`required_units`、開始日、承認フローを維持。研究・建設の開始／購入／支出は一切行わない。代行と復帰のイベントは `internal_staff_task_handed_off` / `internal_staff_task_restored` として人員・元担当者・理由・維持進捗を記録し、世界線ごとに照会可能。
- 代行中、**元の担当者も作業の持ち主として保護**し、`/staff-release` で登録解除したり、新しい名前付き研究・建設へ無断配属されたりすることを防ぐ。一時代行者も同時に別の業務を担当できない。既存のスタッフ人数上限と部門単位の同時実行上限は維持。
- 07-08の出勤・疲労記録は職員の代行先変更より先に計算されるため、`StaffWellbeing.reconcile_reassignment` で**同日に本当に内部作業を進めた担当者のみ疲労+15／未就業者は回復-25**へ訂正する。世界線別・ゲーム日別で冪等、監査イベント `staff_attendance_reconciled` を残す。休暇・休日の勤務可否は変更しない。
- 部門間で人数枠が不足したときの新規内部作業開始順を `staff_handoff_priority` の優先度 **5（最優先）～1（低）** で並べ替える。同点では既存部門順を維持。現在は「部門の処理順」に限定し、他部門の職員の引き抜きや進行中タスクの強制中断は行わない。優先順位ルールは07-09設定がOFFの場合は適用されない。
- `StaffOperations.tasks()` に本来の `owner_id` と `temporarily_assigned` を追加。元の社内業務の報告・受領と旧セーブはそのまま。
- `executive.py`：`/staff-handoff`（状態・一時代行中業務）、`/staff-handoff-on` と `/staff-handoff-off`（確認あり）、`/staff-priority 部門ID 1～5`、`/staff-handoffs [件数]`（代行・復帰の監査ログ）を追加。**ゲーム起動後の `指示>` でのみ入力するコマンド**で、WindowsのCMD/PowerShellに直接入力するものではない。

### 安全性・制約

従来の休暇・疲労管理 `/staff-wellbeing-on` と独立してON/OFF可能。勤務不可の判定は07-08の勤務管理を使い、既存世界では両方ともデフォルトOFF。研究所や建設現場の物理的な代理責任者の自動任命ではなく、**社内文書の担当移管のみ**実行。元の担当者が勤務できない間の休暇・疲労回復のルールを上書きしない。AI API 0回、職員を自動採用・異動・解雇しない。ゲーム内の日付が進まなければ何も実行しない。

### テスト・受入れ

`tests/test_staff_handoff.py` に**18件**を追加：デフォルトOFF、設定冪等、優先順位と不正値、同部門の休暇代行、復帰時の元担当者への再移管、進捗維持、元担当者保護と別プロジェクトへの重複配属防止、代行者も休みの場合・研究配属中の場合の停止、ON/OFF中断/再開、同日二重処理防止、費用・研究の非介入、同日勤務者のみ疲労計上、SQLite保存再読込、複数世界線の隔離、元担当者の登録解除防止など。既存340＋新規18＝**358件**を `python -X utf8 -u verify_phase07_09.py` で全件回帰。

**実装済み・Windowsでの受入れテスト待ち**。GitHubから `git pull --ff-only` で同期する方式。旧セーブDBは回帰テストに使わない。main未変更。

### 07-09 初回一括試験の失敗と修正（2026-12-14 JST）

ユーザーの新Gitクローンで `git pull --ff-only` により `69f1cff` まで同期後、一括回帰358件のうち1件失敗（`Ran 358 tests in 14.991s`、failures=1/errors=0）。失敗した `test_original_owner_is_not_recruited_into_project_during_handoff` は代行中の研究開始後も元担当者に作業が戻ることを要求していたが、研究開始は研究部門の選択候補と計画の署名を変更するため、既存07-06の「失効した内部計画は中止する」仕様が発動する。該当テストを、元担当者が研究の名前付き配属へ無断転用されないこと、古い内部作業が `cancelled` になること、進捗と元担当者の履歴が保持されること、新研究が通常稼働することの確認へ修正。通常の元担当者復帰時の引継ぎは `test_original_worker_return_restores_and_retains_progress` 等で引き続き検証。**実装ロジックは変更なし、該当テスト1ファイルのみ修正**。修正後の358件のWindows受入れログ待ち。main未変更。

### 07-09 一括受入れ成功（2026-12-14 JST）

ユーザーがGit管理された `jp-world-simulator-git` で `git pull --ff-only` により開発ブランチのコミット `130695a` を取得後、 `python -X utf8 -u verify_phase07_09.py` を実行。結果は **Ran 358 tests in 12.793s / OK**、**[PASS] Phase 07-09 acceptance: 358 tests passed.**。07-06から07-09までの職員管理を含む既存・追加テストが全件合格し、Phase 07-09を正式受入れ完了とする。代行時の元担当者復帰、職員予約、進捗と履歴の保持、および研究開始によって失効した旧部門計画の安全なキャンセルの回帰を含む。ユーザー方針により追加の手動ゲーム内テスト不要。旧セーブファイルの移行は別途扱い、main未変更。

## Phase 07-10 — 組織目標・業務優先順位・職員能力と疲労に基づく自律的な内部作業割当（2026-12-14 JST）

07-09はユーザーの新Gitクローン `jp-world-simulator-git` で**358/358件（12.793秒）PASS**を確認。今回も `feature/autonomous-world` ブランチへの一括実装と、最後の全体回帰テストだけで受入れ判定を行う。mainは変更しない。

### 実装

- 新規 `jp_core/staff_optimizer.py` — `StaffOptimizer`。**世界ごとに初期OFF**、`/staff-optimizer-on` による経営者の明示操作でのみ内部業務割当の最適化を有効化。世界線ごとにSQLite `staff_optimizer_config` 保存、設定の同値再実行は無変更。ON/OFFの変更を`staff_optimizer_setting`に記録。
- **部署の実行順を目標の重要度から選択**：既存の `OrganizationGoals.view` にある有効な部門目標の優先度（0～95）と、07-09の経営者設定 `/staff-priority`（1～5）の両方を参照。`score = 100 × 部門優先度 + 部門目標の最大有効優先度`で処理順を決定。同点は従来の部門順。経営者の優先度設定を目標の初期値より優先する。既存の部門計画がなければ新たな計画や実務を作成しない。
- **新規内部業務の担当候補を決定的にランキング**：同じ部署へ正式に登録済みで、在籍・生存条件を満たし、当日出勤可能で、研究・建設や他の内部業務に拘束されていない候補だけを対象。`score = (部門の適性技能一致なら100) + 能力値×15 - ⌊勤務前疲労÷2⌋`で選択し、同点の場合は職員ID順。疲労管理がOFFの世界では疲労0として扱う。全員休日・休暇・疲労回復中なら割当を見送り、業務を無理に進めない。
- **閲覧のみの事前確認**：`/staff-opt-preview 部門ID` で、次の内部作業ステップ、同じ部署の候補と採点結果、勤務前疲労、空き人数、部門目標・業務優先度、有効計画の有無、業務を開始できない理由を表示。事前確認はイベント・DB設定・AI API・業務進捗を更新しない。07-09の一時代行中は元担当者も保護対象とし、余剰人員として誤って表示しない。
- **割当監査**：新しい内部文書業務が実際に始まった場合だけ `staff_optimizer_assigned` イベントを生成。職員ID、部署、計画ID、ステップ、能力適合、計算点数、勤務前疲労、候補人数を記録。日付・世界線ごとの既存冪等ルールを維持。
- `jp_core/staff_operations.py` へ統合。既存の `StaffHandoff` による代行・復帰と `StaffWellbeing` による勤務休止、`ProjectStaffing` による人員枠の排他を維持。最適化OFFでは従来の職員選択と部署実行順を**変更しない**。
- `executive.py` に追加したゲーム内の `指示>` コマンド：`/staff-optimizer`（現在の優先度・順位）、`/staff-optimizer-on` / `/staff-optimizer-off`（確認入力あり）、`/staff-opt-preview 部門ID`（書込なし）、`/staff-opt-history [件数1～100]`（監査履歴）。

### 安全境界・制約

自律的に変更できるのは、**既に保存された部門計画内の社内文書作業の開始順と、正式登録済み職員の担当者選定だけ**。AIは呼び出さず、職員を自動採用・解雇・所属替えしない。既存の物理的な研究・建設の開始やプロジェクトへの実名配属、資金移動、資材調達は自動化しない。社内文書の完了は研究の完了ではない。部門の採点はゲームバランス用の決定的な仮定で、登場人物の原作設定に記載された能力値ではない。最適化をONにしても組織スケジューラーがOFFなら自動内部業務は開始されない。

### 一括受入れ検証

新規 `tests/test_staff_optimizer.py` に**18件**の完全オフライン検証。既定OFF・設定冪等、読取専用プレビュー、適性/能力と疲労による担当者選択、部門目標の重要度による実際の処理順・経営者優先度による逆転、スケジューラーOFFと計画不足・研究への人員配属を検知した業務停止、同日二重割当の防止、SQLite再起動と複数世界の分離、不正引数、研究・在庫・外部承認への不干渉、連続ステップ進捗を検証。既存358件＋新規18件＝**376件**。`verify_phase07_10.py` で1回の回帰を実行。ユーザーのWindowsでの実行ログを確認するまでは**実装済み・受入れ待ち**とする。

更新はGitクローンのプロジェクト内で `git pull --ff-only`、検証は `python -X utf8 -u verify_phase07_10.py`。実際の既存セーブDBやGeminiを使用しない。mainは変更しない。

### 07-10 正式受入れ完了（2026-12-14 JST）

利用者がGitクローン `jp-world-simulator-git` で `git pull --ff-only` によりコミット `eaae486` まで取得し、`python -X utf8 -u verify_phase07_10.py` を実行。**Ran 376 tests in 13.920s / OK** および **[PASS] Phase 07-10 acceptance: 376 tests passed.** を確認。全376件合格（失敗0、エラー0）につき、07-10「部署目標と明示優先度、技能・能力・疲労・勤務状況を考慮した内部文書業務の最適化」を正式受入れ完了とする。既定OFF、外部業務の承認・予算・研究開始の自動化なし。07-06～07-10までの職員管理機能が全体回帰で合格。main変更なし。ローカル旧セーブのデータ移行は別途。

## Phase 07-11 — 人員需要の推定・採用候補提案・部署間不足分析（2026-12-14 JST）

07-10はユーザーのWindows新Gitクローンで **376/376件（13.920秒）全件合格**。今回はその上に、人員需要予測と不足の根拠を示す経営支援を追加する。既存ゲームの自律採用・異動・解雇は実施しない。main未変更。

### 実装内容

- 新設 `jp_core/staff_demand.py` の `StaffDemand` は**読取り専用**の見積と、経営者が別途明示した場合だけ提案をイベント履歴に記録する仕組み。世界線の現在日から**1～30ゲーム日先**を対象として、現在進行中の研究・建設に必要な職員枠、進行中の内部文書作業枠、現行の有効な部門計画で着手可能な未開始作業（部署につき最大同時1枠）を集計し、総人数枠と比較して不足見積を表示。現行の匿名プロジェクト配属枠は既存ルールを尊重し、新しい人材を自動採用しない。
- 部門ごとに登録済み職員、すでに業務や研究へ拘束されている職員、空き実名担当者、プロジェクト配属枠、未着手の計画ステップ、進行中の内部業務、部門目標の優先度と経営者指定優先度を表示。全社の人員不足と「全社には余力があるが、その部署に空き登録者がいない」場合を**別の不足理由**として扱う。
- 07-08の勤務機能と接続し、指定日数内の土日および登録済みの将来休暇について、部署の空き担当者が出勤可能な日と不足する日を提示。これは**現在の業務・計画を固定したシナリオ見積**であり、これから蓄積される疲労、計画の作成・失効、事業開始、途中の採用・異動・退職、研究完了による枠解放はシミュレートしない。予測した人数の保証ではなく意思決定用の参考値。勤務ルールOFFの場合は従来どおり全日勤務可能と扱う。
- 改善提案は`enroll_or_reassign_candidate`（当該部署の登録・配属候補を検討）、`review_leave_or_shift_schedule`（出勤日・休暇と必要担当者の調整を検討）、`review_recruitment`（全社の同時必要枠超過に対して採用人数を**提案**）に限定。全て`requires_executive_approval=true`。**提案表示・記録自体では雇用・給与・所属・事業・資金・在庫・研究進捗を変更しない**。AI/Gemini呼出しなし。
- `record_proposal` は経営者が明示したときのみ `staff_demand_proposal_recorded` をイベントに記録。同一ゲーム日・同一算出条件・同じ提案は二重記録しない。無提案の場合はイベントを追加しない。世界線ごとの履歴を保存し、再起動後も照会可能。
- `executive.py` のゲーム内 `指示>` コマンド：`/staff-demand [日数1～30] [部門ID]`（分析結果）、`/staff-hiring-proposals [日数1～30] [部門ID]`（改善提案一覧）、`/staff-demand-record [日数1～30] [部門ID]`（確認操作後に提案**だけ**を保存）、`/staff-demand-history [件数1～100]`（提案履歴）。Windows CMDではなく**ゲーム起動後のコマンド**である。
- 全社推定は部門絞込みを指定しても全社分を集計してから表示範囲を限定する。研究・建設枠と社内文書の既存担当枠を**二重に数えない**。一人が複数部署に登録されない既存の制約を維持。

### 安全境界・受入れ検証

新規 `tests/test_staff_demand.py` **21件**：何もない世界の読み取り不変、現行計画の需要、登録者不足の原因と提案、計画無し・失効、勤務管理ON/OFF時の週末差と将来休暇、将来疲労が予測対象外である明示、業務枠の二重計上防止、活動中の研究枠、部署絞込みによる全社見積維持、研究配属中の担当者除外、提案記録・同日二重記録抑止・無提案時の無変更、妥当性チェック、SQLite保存再読込、世界線の隔離、全社人数枠を超過した想定での採用**提案のみ**、最大30日の冪等読取り、承認・予算・研究に作用しない境界を検証。

**既存376件＋新規21件＝397件**を `python -X utf8 -u verify_phase07_11.py` で一括検証。既存セーブDBは回帰テストで開かず、Gemini呼び出しなし。テスト結果をユーザーがWindows上で提示するまで、状態は**実装済み・受入れ検証待ち**。ローカルは `jp-world-simulator-git` 内で `git pull --ff-only` によりGitHubから同期する。main未変更。

### 07-11 初回受入れ試験の失敗とテスト修正（2026-12-14 JST）

ユーザーのWindows新Gitクローンに `155577c` を同期後、`python -X utf8 -u verify_phase07_11.py` を実行。結果 **397件・14.859秒、失敗2・エラー0**。失敗した2件について検証コードの前提条件を修正し、ゲーム本体の需要分析ロジックは変更していない。

1. `test_approved_future_leave_is_counted`：ゲーム開始1985-01-01からの4日先は1/2～1/5で、休暇1/3・1/4の2日間に加えて土曜日1/5も週末休業。人員不足は2日ではなく**3日**が正しいため、3日という日数と該当日付を明示的に検証するよう修正。
2. `test_company_shortfall_is_explicit_and_recruitment_only_advisory`：研究部門の有効計画は職員数・研究候補の変動によって失効し得る。テストで事業人数枠を1名へ縮小すると研究部門の計画が失効し、部署の未開始作業1件分が消えていた。会社全体の不足人数を調べるテストでは、実際の候補変化に左右されない**財務部門・管理部門**の既存の社内文書計画2件を準備し、職員枠1に対する必要2・不足1、計画の有効性、採用が提案のみであることを検証するよう変更。

変更は `tests/test_staff_demand.py` と本開発記録のみ。**397件の再受入れ試験はユーザーのWindowsで未実施**。`git pull --ff-only` と `python -X utf8 -u verify_phase07_11.py` で一括検証する。main未変更。

### 07-11 正式受入れ完了（2026-12-14 JST）

ユーザーがGitクローン `jp-world-simulator-git` で `git pull --ff-only` を実行し、コミット `fd65dbc` までの最新実装・修正テストを取り込んだ上で `python -X utf8 -u verify_phase07_11.py` を実行。結果は **Ran 397 tests in 14.906s / OK**、**[PASS] Phase 07-11 acceptance: 397 tests passed.**。全397件成功、失敗0・エラー0につき、Phase 07-11「人員需要予測・採用提案・部署間の人員不足分析」を正式受入れ完了とする。07-06～07-11の職員関連機能は一括回帰で確認済み。雇用・異動・解雇・資金使用等の経営判断は引き続き明示的な経営者の承認対象。次工程候補は07-12自律イベント発生エンジン。main未変更。

## Phase 07-12 — 状態からの自律イベント発生基盤（2026-12-14 JST）

Phase 07-11はユーザーのWindows Gitクローンで **397/397件（14.906秒）合格**し、正式に受入れ完了した。本工程は新しい世界イベントを追加するため、既存世界での挙動を勝手に変えないよう世界線ごとの **デフォルトOFF** を厳守する。mainは変更せず開発ブランチ `feature/autonomous-world` へ追加。

### 実装

- 新規 `jp_core/world_incidents.py`：`WorldIncidents` クラス。ゲーム内で日数が**正常に1日進んだ後**、権威ある世界状態を観測し、入力条件を満たすイベントを決定的に発生。乱数やGemini/外部天候APIなし。`world_incident_config` と `world_incidents` を必要時にSQLiteで遅延作成。従来セーブには自動で変更を適用しない。
- **設備点検期限**（`maintenance_review_due`）：稼働施設の起動/完成から30日以上経過した場合の点検勧告。30日という間隔はゲームデザイン上の仮定であり、実際の故障や施設破損を意味しない。完成イベントを持つ施設は`project_completed`日を、初期から稼働中の施設はシナリオ開始日を参照。
- **研究資材逼迫**（`research_supply_pressure`）：進行中の研究が1日あたり消費する研究資材に対して在庫が7日分未満になった場合、在庫・消費量・残り日数の根拠を記録。
- **警備部署の責任者不足**（`security_coverage_gap`）：稼働中施設が存在し、有効な在籍・生存状態のInGen職員を責任者とする稼働中警備部署が確認できない場合に警告。侵入・犯罪・現実の被害を発生済みとして扱うものではない。
- **明示天候による暴風曝露**（`storm_exposure`）：世界に保存済みの`location.state.weather_condition=='storm'`が明示された場所で、稼働施設が存在する場合のみ警告。**日付や島の気候から暴風を勝手に捏造しない**。天候データを作成するエンジンは本工程の範囲外。後続工程への接続点。
- **資金余力逼迫**（`cash_runway_pressure`）：給与、稼働中施設の維持費、進行中プロジェクトの日次費用を基準として現金が14日分を下回る場合、現在のランレートからの概算として表示。実際の将来費用の確約や負債の新規計上ではない。
- **ライフサイクル・因果証跡**：イベント種別×対象IDを世界線内の一意キーとする。条件が成立したときに`world_incident_opened`、条件が継続してゲーム日数7日/30日経過または条件の危険度が上がると`world_incident_escalated`、条件が消失すると`world_incident_resolved`を追加し、再発時は`occurrences`を増加する。トリガーの具体的証拠を`evidence_json`として保持し、後続07-13の因果関係参照に利用可能。ゲーム日内二重処理禁止と世界線別隔離、原子的な日次トランザクション、異常で日数進行が停止した場合のイベント非発生を保証。
- **経営者による確認**：`world_incident_acknowledged` は内容を**確認済み**にするだけで、修理・警備人員採用・物理的な事故解決・資材購入・研究進捗変更を意味しない。出来事が本当に解決したかどうかは現実のゲーム状態から次回の観測で評価。
- `jp_core/commands.py` の `AtomicManagement.after_day` から、従来組織スケジューラーとは**独立**に条件付き日次呼び出し。07-12設定テーブルが無い既存世界では呼ばない。
- `executive.py` のゲーム内 `指示>` コマンド：`/world-events [件数1～100]`（設定と現在イベント）、`/world-events-on` / `/world-events-off`（経営者の確認あり）、`/world-event-history [件数1～100]`（発生・悪化・解消・確認の履歴）、`/world-event-ack イベント種別 対象ID`（確認のみ、Yes/はい確認）。

### 範囲・注意事項

**今回は『イベント原因の検出・継続・重大度変化・解消・歴史の記録』を完成させる基盤であり、停電や恐竜脱走を勝手に発生させてゲーム状態を破壊する仕組みではない。** 人命事故・財務損失・研究の失敗などの実際の被害や相互作用・歴史分岐は、事故シミュレーションと承認/損失境界の仕様を固めた次のPhase 07-13以降で実装する。既存世界はデフォルトOFF、AI API 0回、セーブ互換。ゲーム内`/world-events-on`で明示的に有効化された後の新しいゲーム日だけ観測する。

### 一括回帰試験

`tests/test_world_incidents.py` **25件**：デフォルトOFF・設定冪等、初日警備不足と証跡、同日冪等、OFF時停止/ON再開、実在する警備責任者の有無と条件解消/再発、7日/30日の段階的重大度増加、施設30日点検期限、明示天候のみの暴風・自動解消、研究資材の日数カバー、低残高警告、確認済み操作の冪等と物理的効果なし、不正入力、世界線隔離、SQLite再起動、時間進行の資材不足ブロックでイベントを発生させない、世界の人物/施設/研究状態の不変、読取APIによるテーブル非作成を検証。

既存397件＋新規25件＝**422件**を `python -X utf8 -u verify_phase07_12.py` で全件オフライン回帰。ユーザーのWindowsからの受入れログがあるまでは**実装済み・受入れテスト待ち**。更新は既存Gitクローン `jp-world-simulator-git` 内で `git pull --ff-only`。main未変更。

### 07-12 監査証跡の継続更新と受入れ件数（2026-12-14 JST）

未解消イベントの根拠が日々変わっても重大度が同じ場合、`world_incidents.evidence_json` を最新の世界状態へ更新し、二重の `world_incident_opened` イベントは生成しない。例えば現金の減少により資金余力の根拠値が変わっても、同一のインシデントを追跡する。追加テスト `test_continuing_incident_evidence_updates_without_duplicate_open` を加え、**既存397＋新規26＝423件**を最終受入れ件数とする。受入れはユーザーによるWindows実行ログ待ち。main未変更。

### 07-12 正式受入れ完了（2026-12-14 18:59 JST）

ユーザーが自宅Windowsデスクトップの新クローン `C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim` に `feature/autonomous-world` をGitHubから取得。`git pull --ff-only` の結果 `Already up to date.` を確認。Windowsで `python` コマンドは未認識だが `py --version` は **Python 3.14.11** と表示し、次を実行した：

```powershell
py -X utf8 -u verify_phase07_12.py
```

ユーザーが提示した実行ログ：`Ran 423 tests in 10.863s` / `OK` / `[PASS] Phase 07-12 acceptance: 423 tests passed.`。**全423件成功、失敗0、エラー0**。Phase 07-12「状態からの自律イベント発生基盤」を正式受入れ完了とする。これはテスト用の一時／メモリ内世界での回帰検証であり、実ゲームセーブでエンジンをONにする実運用テストや、物理的事件の発生・連鎖を完成させたことを意味しない。Gemini・外部天候APIなし。次候補は07-13「因果関係、連鎖イベント、歴史分岐」。mainは変更していない。

## Phase 07-13 — 監査可能な因果連鎖と意思決定による履歴分岐（2026-12-14 JST）

**前提**：07-12 はユーザーの自宅Windows（Python 3.14.11、`py -X utf8 -u verify_phase07_12.py`）で **423/423テスト・10.863秒、OK** を確認し正式受入れ済み。今回の07-13は開発ブランチ `feature/autonomous-world` に追加し、**受入れ試験は未実行**。mainは変更しない。

### 新規実装と既存07-12連携

- `jp_core/causal_history.py` に `CausalHistory`。`causal_history_config`（世界線ごとに初期OFF）、`causal_story_arcs`（世界線・イベント種別・対象・発生回数で一意）を必要時だけSQLiteに追加。既存DBでは自動でONにならず、`world_incidents.py`の07-12インシデント機能も勝手に有効化しない。
- **因果の実在性**：`world_incident_opened` の**正式なevent ID**を`root_event_id`として参照。元イベントのない根拠を作らない。観測・審査期限・解消をそれぞれ `causal_implication_observed` / `causal_consequence_review_due` / `causal_arc_closed` で監査。出発点になったインシデントの種別と対象・発生回数を記録。意思決定イベントも`parent_event_id`で原因へ接続。
- **限定的な連鎖**：設備点検・研究資材不足・警備担当不在・明示された暴風リスク・資金不足の5種類が、対応検討の必要性を示す`review_only`な影響へ接続される。インシデント発生時は`watch`、原因が**2ゲーム日**続けば`review_due`へ一段階進む。これは業務レビューの必要性に関するゲーム上の仮定で、故障・恐竜脱走・事故・被害の確定ではない。レビューの派生から別のレビューを無限発生させない。
- **原因の解消**：07-12が実際に`world_incident_resolved`を記録した場合だけ、`resolution_event_id`を持つ`closed`へ遷移。プレイヤーが単に確認しただけでは原因解消と扱わない。後日再発した同じルール×対象は07-12の`occurrences`に基づく別の因果Arcとして追跡する。
- **明示的選択と歴史の違い**：各実際の因果Arcに対して経営者が`monitor`（見守る）、`prioritize_review`（経営上のレビュー優先方針を記録）を**一度だけ**選べる。選択すると`causal_history_choice_recorded`を正式イベントへ保存し、同選択は冪等、異なる選択への上書きは禁止。これらはあくまで意思決定履歴であり、**採用、部署変更、施設修理、研究進捗、財務支出、物理的な事件解決を実行しない**。
- **分岐プレビュー**：`branches()`は選ばなかった道を`hypothetical=true`、選択済みの経路を実際の履歴、原因が解消されたかどうかを`actual_outcome`に分けて読み取り専用で返す。**別のプレイ可能な世界線を生成・保存するものではない**。物理結果が違う本格的な歴史分岐と、会社・社会・恐竜への二次影響は後続工程で別途設計する。
- **稼働条件**：`AtomicManagement.after_day`で07-12の状態更新後に07-13を呼ぶ（07-12と独立に初期OFF）。成功した1ゲーム日ごとに1回、同日リプレイ禁止・原子的な日次トランザクション。07-12無効時・時間進行が止まった日には観測しない。07-13を有効化する以前のインシデントを過去にさかのぼって新たに生成しない。設定OFF→ON時にも停止期間の新規発生を遡及しない。既存の開いたArcの解消を記録することは可能。
- **ゲームCLI**：`/causal-history [件数]`（Arc一覧）、`/causal-on` / `/causal-off`（確認後のON/OFF）、`/causal-timeline [件数]`（原因IDを含む実記録）、`/causal-paths 種別 対象ID 発生回数`（仮想選択肢と実結果）、`/causal-choose 種別 対象ID 発生回数 monitor|prioritize_review`（経営者の明示確認後、履歴の選択だけ保存）。これらはPowerShell/CMDではなく`executive.py`起動後の`指示>`に入力する。

### 検証の準備と未完了

`tests/test_causal_history.py` **29件**を追加。初期OFF・07-12の非自動有効化・設定の冪等性、実際のroot event参照・2日遅延のレビュー・ループ抑止、同日冪等性、原因解消時の実event IDリンクと早期解消、再発別Arc、選択の永続性・変更禁止・結果への無断作用なし・仮想分岐プレビュー、過去イベント非遡及・停止期間非遡及・07-12停止、明示天候だけの暴風、世界線の分離・日時履歴、入力チェック、参照時のDB非変更、SQLite再起動・継続、資源不足で日数進行停止の場合の非実行などを試験。既存423件＋新規29件＝**合計452件**を次で一括オフライン検証する。

```powershell
git pull --ff-only
py -X utf8 -u verify_phase07_13.py
```

検証結果の判定条件：`Ran 452 tests` / `OK` / `[PASS] Phase 07-13 acceptance: 452 tests passed.`。Windows実行ログを受領するまでは「**GitHub実装済み・受入れ待ち**」に留める。本工程は管理レビューの因果履歴と仮想経路を実装した段階で、**本格的な物理事件・複合連鎖・プレイ可能な別世界線**まで完成したと主張しない。これらは明示的な安全仕様を定めて07-13拡張あるいは後続工程で実装する。main未変更。

### 07-13 正式受入れ完了（2026-12-14 JST）

ユーザーの自宅Windowsデスクトップ `C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim` にて、`git pull --ff-only` が `966dc7a..baf2e2b` のFast-forward更新を正常に実施。その後 `py -X utf8 -u verify_phase07_13.py` を実行し、ログは **`Ran 452 tests in 10.793s` / `OK` / `[PASS] Phase 07-13 acceptance: 452 tests passed.`**。全452件成功、失敗0、エラー0。新規29件を含む一括オフライン回帰が合格したため、Phase 07-13の今回実装した因果レビュー・意思決定履歴・仮想経路プレビューの範囲を**正式受入れ完了**とする。

ただし独立したプレイ可能世界線や物理事故・恐竜脱走・二次被害の自動シミュレーションが完成したことを意味しない。これらは後続工程として計画・仕様確定が必要。実本番セーブで新機能をONにする受入れも未確認。mainは変更していない。

## Phase 07-14 — 自律世界・イベント履歴の長期運転と整合監査（2026-12-14 JST）

前提：07-13はユーザーの自宅Windows（Python 3.14.11 / `py -X utf8 -u verify_phase07_13.py`）で**452件すべて合格、10.793秒**。07-13の現行スコープを正式受入れ完了後、07-14の長期・再現性・異常復旧工程に進む。mainは引き続き未変更、作業は`feature/autonomous-world`ブランチ。

### 開発内容

- **新規`jp_core/world_audit.py`**：`WorldAudit.run(max_findings=100)`。ゲーム内システムの読み取り専用整合監査。世界ID、ゲーム日、検査したEntity/Event/因果Arc件数、異常コードと根拠、表示上限による省略有無、読み取り専用フラグ、API呼び出し0件を返す。誤ったデータを勝手に修復せず、世界の意思決定や資金・研究・職員を変更しない。
- **資産/状態検査**：InGen残高・職員数・在庫の型と非負制約、進行中プロジェクトの職員枠重複超過と進捗0～100の検査。ほかの既存機能の権限・勘定処理は変更しない。
- **日次・監査履歴検査**：台帳の未来日付・不正日付、同一ゲーム日での`daily_accounting`の重複、07-12/07-13各日次サイクルの二重記録、因果イベント`parent_event_id`の実在性・親が同じ世界線で先行すること・意味上の`world_incident_opened`/`world_incident_resolved`参照の正当性を検査。
- **因果Arc検査**：`causal_story_arcs`の元警告イベント、同一対象・発生回数、解消イベント・選択イベントの参照先が正しいことを、外部キーだけでなく同一世界線かどうかも確認する。報告は最大1～1000件、実際の発見総数も保持。
- **ゲーム内CLI**：`executive.py`の`指示>`で`/world-audit [最大指摘数]`。世界を読み取るだけでセーブを修復・上書きせず、外部APIや経営者承認を自動実行しない。
- **検証対象（新規`tests/test_world_audit.py` 25件）**：初期世界、イベントエンジンOFFの90日進行、07-12/07-13を有効化した365日連続進行、90日一括と10日×9回の一致、複数世界のイベント（グローバルIDを除外した）再現性、繰返し読み取りでDBを変更しない、無効な入力値の拒否、資金/在庫/職員枠/進捗の異常検知、会計・イベントサイクルの二重記録、未来イベント・因果元ID異常・他世界のイベントを参照した因果Arcの検出、結果の件数制限、複数世界の厳格な隔離、日次フック中の例外に対する日付/資金/イベントすべてのトランザクション巻戻し、時間進行ブロック時の非発生、SQLiteを閉じて再開した後も履歴と判断が維持されること、AI呼び出しなし、既存研究完成時の職員枠開放。
- **受入れ試験**：従来の全452件＋新規25件＝**予定477件**を`verify_phase07_14.py`でオフライン一括検証。ユーザーの自宅Windowsでは`python`より**`py`**コマンドを使用。

```powershell
cd "C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim"
git pull --ff-only
py -X utf8 -u verify_phase07_14.py
```

期待ログ：`Ran 477 tests`、`OK`、`[PASS] Phase 07-14 acceptance: 477 tests passed.`。ログ確認までは**GitHub実装済み、07-14は受入れ検証待ち**とする。既存ゲームの本番用SQLiteセーブやGemini APIをこの検証では使用しない。長期ストレスの物理事故・外部社会AI・恐竜孵化・独立ワールド複製は07-14の対象外であり、次のPhase 08以降の設計対象として区別する。Phase 07の完全完了判断は、当初構想のうち未実装の自律世界機能が残る点を明示したうえで行う。

### 07-14 初回Windows受入れ・失敗1件の調査と修正（2026-12-14 JST）

自宅Windows `C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim` で `git pull --ff-only` が `baf2e2b..ed1575a` に更新し、`py -X utf8 -u verify_phase07_14.py` を実行。**477件・11.763秒、失敗1、エラー0**。失敗は `test_world_audit.WorldAuditTests.test_persistence_and_continuation_after_reopen` の最終比較（期待値`prioritize_review`、実際`None`）。

原因はテストが `CausalHistory.status()['arcs'][0]` を固定参照していたこと。`status()` は新しいArcから列挙するため、保存再開後に15ゲーム日進行すると「設備点検期限」による新規Arcが先頭に追加される。期待した`security_coverage_gap/ingen/occurrence=1`と異なるArcを検査していた。**現時点で、この失敗が選択履歴の保存破損を示す証拠はない**。

修正：`tests/test_world_audit.py` の当該1件のみ、`(rule_id, subject_id, occurrence)`で監査対象Arcを固定検索し、保存前・DB再オープン直後・15ゲーム日追加進行後の全3時点で`choice='prioritize_review'`と同一`choice_event_id`の永続性を検証。さらに後から新しい`maintenance_review_due`が発生することを明示的に検査。ゲーム本体コードの動作・セーブ形式・世界台帳・本番データは変更しない。

テスト修正はGitHub開発ブランチに保存済み。**477件再検証は未実施**で、正式受入れは保留。自宅Windowsでは `git pull --ff-only` → `py -X utf8 -u verify_phase07_14.py` で再確認する。

### Phase 07-14 正式受入れ完了（2026-12-14 JST）

ユーザーの自宅Windowsにて `git pull --ff-only` が `ed1575a..02aa371` Fast-forward、`py -X utf8 -u verify_phase07_14.py` は `Ran 477 tests in 11.942s`、`OK`、`[PASS] Phase 07-14 acceptance: 477 tests passed.` を報告。**477/477合格、失敗0・エラー0**。初回不合格の履歴参照テストを安定キーに修正した後の受入れ成功。Phase 07-14で実装した読取監査と長期回帰の範囲を正式受入れ完了とする。実際の世界の物理的リスクモデルの完成を意味しない。ユーザーは合格後に確認を待たず次工程へ進むよう指示しているので、Phase 08-01へ着手。mainは変更せず。
