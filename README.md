# JP World Simulator — v0.0.7-alpha / Phase 08-16

非公式のAI世界・物語・企業経営シミュレーター。Python 3.10+、標準ライブラリ中心。

## 現在の開発状況（2026-12-14 JST）

- **安定版 `main`：Phase 06（132/132件合格）**。未許可の統合はしない。
- **開発版 `feature/autonomous-world`：Phase 07-12正式受入れ済み**。2026年12月14日の自宅Windows Python 3.14.11にて **423/423件 PASS、10.863秒**。
- **Phase 07-13：正式受入れ済み（452/452件 PASS、10.793秒）**。条件に基づいて発生した07-12インシデントを正式イベントIDで追跡し、確認が必要な事象へ2ゲーム日で遷移。元の問題が解消すればArcを終了し、再発は別Arcで保持。経営者の選択は`monitor`／`prioritize_review`の履歴を保存するだけで、修理・支出・研究・採用を自動実行しない。分岐プレビューは仮想経路であり、プレイ可能な別世界線ではない。新機能は世界ごとに初期OFF。
- **Phase 07-14：正式受入れ済み（477/477件 PASS、11.942秒）**。365日連続・分割進行の再現性、セーブ復元、全体トランザクション巻戻し、複数世界線の参照隔離、因果履歴の読取専用整合監査を追加。ゲーム内 `/world-audit` で保存状態と履歴の不整合を検出可能（自動修復なし）。
- **Phase 08-01：正式受入れ済み（501/501件 PASS、11.815秒）**。ヌブラル島・ソルナ島の施設・発電・管制・輸送・囲い・飼育医療・警備・来園者施設の準備状況を権威あるゲーム状態から読取評価。開園・電力容量・安全性は自動認定しない。`/park-status` と `/park-site nublar|sorna` を追加。
- **Phase 08-02：正式受入れ済み（532/532件 PASS、11.987秒）**。島別の計画電力容量・施設需要・供給元の接続設定をSQLiteに監査可能な形で登録し、負荷超過・停止設備を保守的に検知。実通電や開園、安全認定は行わない。ゲーム内で `/power-status`, `/power-site`, `/power-generator`, `/power-connect`, `/power-disconnect` を追加。
- **Phase 08-03：正式受入れ済み（563/563件 PASS、12.054秒）**。囲い施設の点検を現役InGen担当者・具体的根拠付きで自己申告記録、7ゲーム日の有効期限と警備/電力計画/囲い稼働を照合。すべて成立しても実物の安全承認・通電・恐竜の放出はしない。ゲーム内で `/containment-status`, `/containment-site`, `/containment-inspect` を追加。
- **Phase 08-04：正式受入れ済み（589/589件 PASS、12.085秒）**。既存6段階の汎用研究を、種別の証拠つき書類確認と段階的に連携する。研究者と根拠を明示した人間の判断だけを記録し、胚・恐竜個体の生成や実研究の完了はしない。
- **Phase 08-05：正式受入れ済み（615/615件 PASS、12.291秒）**。種別DNA研究書類の全6段階と島内の実在する稼働中研究施設を条件に、胚作製の計画バッチを登録・承認・取消する。全判断は人間が確定し、実際の胚・恐竜・研究進捗・支出は作らない。ゲーム内で `/embryo-plans`, `/embryo-plan`, `/embryo-decide` を追加。
- **Phase 08-06：正式受入れ済み（638/638件 PASS、12.822秒）**。承認された胚バッチの数量を上限に、世界線内で一意の胚識別ID、担当科学者、場所、自己申告根拠と段階的な培養状態を監査可能に記録。物理的な胚・孵化・恐竜個体数・支出には作用しない。
- **Phase 08-07：正式受入れ済み（662/662件 PASS、13.188秒）**。経営者が明示的に孵化を確認した時にのみゲーム世界の恐竜個体を生成し、種別・会社の生存個体数と出自を同一トランザクションで更新する。初期個体は研究室で隔離し、檻への自動移送や安全の自動承認を行わない。健康・死亡の申告も監査履歴を保持。
- **Phase 08-08：正式受入れ済み（689/689件 PASS、13.768秒）**。島別の実ゲーム内餌在庫を経営資金で購入し、現役InGen担当者の給餌で在庫を消費して監査記録を残す。同じ島の稼働中研究室間の隔離移送のみ許可。パドックへの自動移送・給餌による健康自動改善・未給餌時の死亡は未実装。
- **Phase 08-09：正式受入れ済み（707/707件 PASS、13.817秒）**。個体別の給餌履歴・餌在庫・健康記録・隔離研究室の稼働状態を横断する読取専用の要確認事項一覧（`/dinosaur-welfare`）を追加。暫定7ゲーム日の記録確認を行うが、飢餓・疾病・死亡の自動判定や自動対応はしない。
- **Phase 08-10：正式受入れ済み（724/724件 PASS、14.059秒）**。警告の手動取得、未解決の同一警告の重複防止、担当者の確認と警告解消後の解決登録を監査台帳として追加。自動給餌・治療・健康変更・経費支出なし。
- **Phase 08-11：正式受入れ済み（743/743件 PASS、14.280秒）**。未解決の飼育警告に担当InGen社員・対応期限・対応指示を人間の承認で登録し、期限切れや担当者の不在を読取専用で検知。自動給餌・治療・実作業の実施・資金支出はしない。
- **Phase 08-12：正式受入れ済み（763/763件 PASS、14.661秒）**。区画の種・定員・担当者設定と承認付きゲーム内移送、帰還、収容条件の失効警告。物理安全認定・開園・自動移送なし。
- **Phase 08-13：正式受入れ済み（785/785件 PASS、24.029秒）**。標準の日次恐竜生態計算。種別成長・給餌量・空腹・栄養・ストレス・身体状態を連動。自動死亡なし。
- **Phase 08-14：正式受入れ済み（807/807件 PASS、20.072秒）**。飼育部門の担当島・勤務・人員枠・有料餌在庫に基づく自動給餌と日次報告。自動購入・治療なし。
- **Phase 08-15：全829件回帰合格（18.346秒、旧08-13検証スクリプトで全件自動検出）**。承認残予算内の飼料発注・会計支出・配送中在庫・到着処理。獣医療・輸送経路は後続。
- **Phase 08-16：実装済み・受入れ待ち**。獣医配置・有料医療資材・疾病負荷・治療・登録個体の死亡と個体数整合。
- [docs/phase07.md](docs/phase07.md) に07系統、[docs/phase08.md](docs/phase08.md) に08系統の範囲と制限を記録。

**Windows新PCの一括オフライン受入れ試験**

```powershell
git pull --ff-only
py -X utf8 -u verify_phase09_01.py
```

既存829件＋新規22件で**合計851件**の予定。テストは一時/メモリ内の世界だけを使用。Gemini API呼出しなし。

**ゲーム内CLI**（CMDではなく `executive.py` の `指示>` に入力）：

```text
/world-events
/world-events-on
/causal-on
/causal-history
/causal-timeline
/causal-paths security_coverage_gap ingen 1
/causal-choose security_coverage_gap ingen 1 monitor
/world-audit
/park-status
/park-site nublar
/park-site sorna
/power-status
/power-site nublar
/power-generator power 500
/power-connect control_room power 50
/power-disconnect control_room
/containment-status
/containment-site nublar
/containment-inspect raptor_pen barrier pass muldoon 外観点検実施
/dna-status
/dna-species velociraptor
/dna-review velociraptor specimen wu 研究ノート記録
/embryo-plans
/embryo-plan batch-001 velociraptor nublar nublar_lab wu 3 研究計画
/embryo-decide batch-001 approve
/embryo-specimens
/embryo-register specimen-001 batch-001 wu 培養台帳に記録
/embryo-stage specimen-001 incubating wu 培養状況を確認
/dinosaurs
/dinosaur-hatch specimen-001 animal-001 wu 孵化を確認
/dinosaur-health animal-001 stable wu 健康状態を確認
/dinosaur-care nublar
/dinosaur-feed-buy nublar meat 10 100 feed-ref-001
/dinosaur-feed animal-001 meat 3 wu 給餌記録
/dinosaur-quarantine animal-001 second_lab wu 隔離移送
/dinosaur-welfare
/dinosaur-welfare nublar 7
/welfare-cases
/welfare-capture nublar 7
/welfare-decision 1 acknowledge wu 対応調査を指示
/dinosaur-biology
/veterinary
/vet-assign wu nublar
/vet-supply-buy nublar 10 100 medical-001
/feed-procurement
/feed-policy nublar meat 14 100 100000 2
/care-staff
/care-staff-site wu nublar
/paddocks
/paddock-config raptor_pen velociraptor 3 muldoon 区画計画
/paddock-transfer animal-001 raptor_pen muldoon 移送確認
/paddock-return animal-001 nublar_lab muldoon 隔離帰還
/welfare-followups
/welfare-schedule 1 wu 1985-01-05 餌在庫を確認
```

`/causal-on` は07-12の `/world-events-on` を自動で有効化しない。いずれも本番世界で初回有効化する前にセーブのバックアップを推奨。実DB・APIキーを公開GitHubに登録しない。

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

### Phase 08-17
08-16 Windows 851/851 PASS (18.761s). Unexpected reproduction and delayed staff discovery; 873 tests expected, acceptance pending. /reproduction-reports. Debug truth: --json /debug-reproduction.

### Phase 08-18
08-17受入れ済み：875/875件 PASS、19.288秒。恐竜の自律活動・社会性・縄張り・未発見の自然個体に限定した野生採餌。/dinosaur-behavior。追加29件・904件予定、Windows受入れ待ち。

### Phase 08-19
Phase08-18 Windows 904/904 PASS in 18.966 seconds. Nonfatal predator/prey pressure, herd defense, territorial resource competition and hidden-individual information isolation. /ecosystem. 28 new tests; 932 expected; Windows acceptance pending.

### Phase 08-20
08-19 Windows 932/932 PASS in 20.973 seconds. Deterministic individual temperament and observed herd hierarchy, private hidden leaders. /dinosaur-personality. 24 tests added; expected 956. Windows acceptance pending.

### Phase 08-21
08-20 Windows 956/956 PASS, 21.674s. Temperament and group hierarchy now influence daily stress responses to socializing, agitated behavior, exploring, searching for food and competition. /dinosaur-social. 25 tests added, 981 expected, Windows acceptance pending.

### Phase 08-22
08-21 Windows 981/981 PASS in 22.453s. Staff-attested individual daily observations and nonbinding management review suggestions. /dinosaur-observations. 26 tests added, expected total 1007. Windows acceptance pending.

### Phase 08-23
08-22 Windows 1007/1007 PASS (22.658s). Non-executing care work-item workflow from staff-observed review flags; explicit assignment and resolution only after newer normal observation. 24 new tests; expected 1031; Windows acceptance pending.

### Phase 08-24
08-23 Windows 1031/1031 PASS (20.935s). Explicit non-executing daily care case work plans, department/roster verification and staff readiness dashboard. /dinosaur-care-workplans. 24 new tests; 1055 expected; Windows acceptance pending.

### Phase 08-25
08-24 Windows 1055/1055 PASS (21.038s). Explicit staff-attested work report, separate from clinical care and follow-up normal observation; 20 new tests, 1075 expected, Windows acceptance pending.

### Phase 08-26
08-25 Windows 1075/1075 PASS (31.414s). Read-only case follow-up verification and explicit stricter closure needing work report plus later normal observation. /dinosaur-care-followup and /dinosaur-care-verified-resolve. Existing 08-23 resolution retained for compatibility. 23 new tests; 1098 expected; Windows acceptance pending.

### Phase 08-27
08-26 Windows 1098/1098 PASS, 22.632s. Read-only risk audit of open/overdue/stalled care cases, follow-up readiness and management priorities. /dinosaur-care-audit [stale days]. 20 tests added; 1118 expected; Windows acceptance pending.

## UI・マップ移行 (Phase 09-01 / v0.0.8相当)
Phase08の追加枝番を終了。08-27のWindows受入れは未確認。正式な開園・観光・事故処理は未実装のまま、既存世界の管理UIを先に構築する。最新の移行判断と未完成項目は [docs/phase09.md](docs/phase09.md) を参照。

ローカル表示デモ（本番セーブには接触しない）:
```cmd
git pull --ff-only
py -X utf8 -u verify_phase09_01.py
py -X utf8 -u run_dashboard.py --demo
```
ブラウザで http://127.0.0.1:8765 を開く。島内施設は仮の概念図であり、実座標を表示しない。データは読み取り専用、未発見個体は非公開。09-01の予定総数は1134件、Windows受入れ未確認。
