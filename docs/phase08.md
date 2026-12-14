# Phase 08 — Jurassic Park 施設・研究・飼育・運営システム

更新：2026-12-14 JST。開発は `feature/autonomous-world` のみ。mainは変更しない。

## 08-01 — 島別インフラ・電力設備・安全準備状況の読取モデル

### 前提
Phase 07-14は2026-12-14にユーザーのWindows Python 3.14.11で **477/477件 PASS（11.942秒）**。07-14の整合監査・長期運転の今回実装範囲が正式受入れ済み。08-01はGitHub実装済み、Windows受入れ試験未実施。

### 実装
- `jp_core/park_operations.py`: `ParkOperations`。既存の1985年独立シナリオとSQLiteの権威ある施設・組織・人物状態だけを読み、`nublar` / `sorna` のインフラ準備状況を一覧化。**セーブデータの読み取りのみ**、外部AIなし、施設の自動建設や開園なし。既存DBのスキーマ変更も不要。
- 必要な分野：研究施設、中央管制、発電、港・ヘリ等の輸送動線、囲い／収容施設、飼育医療施設、来園者施設、警備部門。映画設定の確定事項ではなくゲーム設計上の**仮定**。各分野は実際に保存された`facility`の`status='active'`、または`dept_security`の有効な現役InGen所属責任者からのみ判定し、根拠Entity IDを表示。
- 新規施設は`facility.definition.park_role`を`lab/control/power/access/enclosure/care/visitor`のいずれかに明示すれば分類可能。既存1985年の初期研究所は`research_base`所在であり、ヌブラル島の建設済み設備と混同しない。
- 開園のための**インフラ必要条件**は中央管制・電力・輸送・囲い・飼育医療・来園者施設・警備の7分野。満たしても**開園承認は自動付与しない**。電力容量・需要、安全な電気柵運転、動物福祉、来園者安全、恐竜の実個体・遺伝子完成・需要/収支は未検証と明示。発電施設が`active`でも電力供給能力・負荷・停電リスクが判定されたとは扱わない。
- `executive.py` の`指示>`で `/park-status`（2島概要）、`/park-site nublar` または `/park-site sorna`（個別詳細）。読み取りだけで管理者の確認操作は不要。CMD/PowerShellから直接実行するコマンドではない。

### 非対象と次工程
- 08-01で動力、停電、電気柵、設備故障、燃料在庫、実際の建設工程、動物生成、繁殖、観光収入を物理シミュレーションしていない。状態不明を安全と見なさない。08-02以降で**電力容量／需要／設備接続の明示モデル**、研究成果と孵化の段階的な権威ある状態遷移、安全承認付き飼育・柵・給餌、スタッフと来園者との連携などを順に拡張する。
- 08-01は既存のPhase07と同様、ゲーム内の重要な意思決定をAIが勝手に実行しない仕様。実世界の恐竜・映画の正史や商標権の確定を主張しない。

### 検証
- `tests/test_park_operations.py`に新規24件：島別初期状態、研究拠点混同防止、未建設電源の非認定、稼働電源でも容量は未確認、発電・輸送・隔離・来園者施設の状態判定、警備責任者の所属・生死、セーブ非変更、AIなし、世界線隔離、DB再開、全7分野を満たしても開園不可、未来の`park_role`、不正サイトIDの拒否、ゲーム時間の整合。
- 既存477件＋新規24件＝**501件**。`verify_phase08_01.py`は最低501件の全体オフライン回帰を実行。

```cmd
cd /d "C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim"
git pull --ff-only
py -X utf8 -u verify_phase08_01.py
```

期待結果：`Ran 501 tests`、`OK`、`[PASS] Phase 08-01 acceptance: 501 tests passed.`。**未実施のテストを合格済みと扱わないこと。**合格ログ確認後、ユーザーの希望に従い確認を挟まず08-02に進む。

### 08-01 正式受入れ完了（2026-12-14 JST）

ユーザー自宅Windowsの `C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim` で `git pull --ff-only` を実行し `02aa371..c93eae4` Fast-forward後、`py -X utf8 -u verify_phase08_01.py` を実行。ユーザー提示ログは **`Ran 501 tests in 11.815s` / `OK` / `[PASS] Phase 08-01 acceptance: 501 tests passed.`**。501/501、失敗0・エラー0。島別インフラ準備状況の読取モデル（今回の実装範囲）を正式受入れ完了。電力容量の実測、建設、自動開園、恐竜関連の物理シミュレーション完成は意味しない。ユーザーの指示により、確認を待たずPhase 08-02に着手。mainは変更しない。

## Phase 08-02 — 電力容量・需要・施設接続の計画モデル（2026-12-14 JST）

### 前提・合格状況
ユーザー自宅Windowsの`py -X utf8 -u verify_phase08_01.py`で**501件全件合格（11.815秒）**。08-01の開発スコープを正式受入れ後、08-02開発を開始。main未変更、開発ブランチ`feature/autonomous-world`。**08-02のWindows受入れはまだ未実施**。

### 実装概要
- 新規`jp_core/power_grid.py`の`PowerGrid`は、既存の1985年シナリオに実在する`facility`・`location`と、その施設の`state.status`を権威あるデータとして参照する。島は`nublar` / `sorna`の2種。
- `park_power_config`という新規SQLiteテーブルで、世界線ごとに発電施設の**計画容量(kW)**と、施設負荷の**計画需要(kW)**、その接続先発電施設IDを記録する。初期状態では未設定。実ゲーム状態や人物・会社資金・施設稼働状態は変更しない。
- 登録には発電施設が`park_role='power'`または既存の発電設備IDである必要がある。施設負荷は自己発電施設・別島の発電施設・未登録供給源に接続できない。需要は1～1,000,000kWの整数（ゲーム仕様の検証上限）で、bool・文字列・負数・0を拒否。登録済み値を更新・切断でき、全設定をイベント台帳に記録する。同一内容の重複登録はイベントも増やさず冪等。
- 供給能力の計算は、**発電施設の稼働状態がactive**かつ**負荷施設もactive**であることが必要。各発電設備ごとの稼働負荷需要合計を算出し、計画容量を超える場合は`overloaded`と判定。その供給元に属する負荷施設は全て`planning_capacity_sufficient=False`。安全上の意図的な保守的判定であり、電気が一時的に止まったと断定しない。
- 有効な負荷が未接続、発電施設が停止、設備が建設中の場合は、供給が有効とみなされない。報告結果は`/power-site nublar`、`/power-site sorna`、`/power-status`。
- `/power-generator 施設ID 計画容量kW`、`/power-connect 需要施設ID 発電施設ID 計画需要kW`、`/power-disconnect 需要施設ID`のゲーム内CLIは**経営者による明示的なyes/はい確認後**のみ設定テーブルを更新する。あくまで**計画データ**の設定であり、実物の発電、停電制御、現場工事、予算支出、電気柵の安全承認は行わない。管理者がゲーム内部で直接メソッドを利用する場合も`g.context()`を介した経営者権限を要求する。
- セーブ再開・別世界線の設定隔離、監査イベント、外部AI利用なし、読取専用状態照会に対応。`ParkOperations`の`power_capacity_verified=False`と`opening_authorized=False`は引き続き維持し、計画の成立を実測済み・安全確定済みと混同しない。
- 今回は日々の電力消費や燃料在庫、故障、負荷遮断、冗長配電、パークの建設・開園・恐竜飼育・事故物理演算を動作させない。これらを将来の工程で実装する際は状態遷移・安全性・コストを別途設計する。

### 受入れ試験
`tests/test_power_grid.py`の**新規31件**が容量判定、接続・切断、施設active状態、過負荷・複数負荷・需要合計、未登録・別島接続拒否、複数世界線、権限、セーブ永続化、冪等性、異常入力拒否、監査イベント、AI呼出しなしを確認する。全体回帰は既存501件＋新規31件＝**532件**。

```cmd
cd /d "C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim"
git pull --ff-only
py -X utf8 -u verify_phase08_02.py
```

期待結果：`Ran 532 tests`、`OK`、`[PASS] Phase 08-02 acceptance: 532 tests passed.`。ユーザーの成功ログ確認までは**08-02実装済み・受入れ待ち**として扱う。以降はユーザーの継続開発指示に従い、合格すれば即08-03に移る。

### 08-02 Windows初回受入れ：変数参照ミスの修正（2026-12-14 JST）

ユーザー自宅Windowsの `git pull --ff-only` は `c93eae4..ef68dc9` に正常更新。一括オフラインテスト `py -X utf8 -u verify_phase08_02.py` は **532件実行、11.825秒、failures=0、errors=11**。エラー11件はすべて `jp_core/power_grid.py` の `PowerGrid.site()` 行173–174での同一 `NameError`：発電設備の負荷計算のジェネレーター式で `for _,lc,_ in attached` と匿名変数にしたにもかかわらず `entity['state']` を参照していた。ループの要素名がスコープ内にないため、負荷設定が存在する報告で例外が出る。

修正： `for _,lc,load_entity in attached if load_entity['state'].get('status')=='active'` と明示し、実際の接続先負荷施設のactive状態で計画需要を合算する。**ゲーム側の状態・セーブデータ・電力計画・経営資金は変更しない**。既存の31件に、稼働中／停止中の負荷、容量超過、複数負荷、永続化の検証が含まれるため、受入れテスト総数は引き続き**532件**。修正のGitHubコミットは `c2ef225195cbcdc08f138d5409ab329923766c23`。**合格は未確認**。

```cmd
git pull --ff-only
py -X utf8 -u verify_phase08_02.py
```

再実行結果が `Ran 532 tests` / `OK` / `[PASS] Phase 08-02 acceptance: 532 tests passed.` になるまでは08-02正式受入れにしない。ユーザーの指示に従い、合格後は確認を挟まず08-03に進む。

### Phase 08-02 正式受入れ完了（2026-12-14 JST）

ユーザーが自宅Windowsにて `git pull --ff-only`（`ef68dc9..f684a1c` Fast-forward）後に `py -X utf8 -u verify_phase08_02.py` を実行し、**`Ran 532 tests in 11.987s` / `OK` / `[PASS] Phase 08-02 acceptance: 532 tests passed.`** を確認。532件合格、失敗・エラーともに0。前回11件の同一NameErrorを修正済み。08-02の計画電力・施設負荷・過負荷診断の実装スコープを正式受入れ完了。通電の実測・電気柵の実稼働・物理事故は未実装。ユーザー指定に従い確認を待たずに08-03へ進む。

## Phase 08-03 — 囲い施設の点検履歴・電力と警備の連動チェック（2026-12-14 JST）

前提：08-02はユーザーが自宅Windowsにて**532件/532件合格（11.987秒）**を確認して正式受入れ済み。今回の08-03は開発ブランチでGitHub実装済み・Windows受入れ未実施。mainは変更しない。

### 実装範囲

- `jp_core/containment.py`に`Containment`を追加。1985年の既存`raptor_pen`や`facility.definition.park_role='enclosure'`を持つ将来の囲い施設を、権威ある世界/施設状態から島ごとに読み取る。新規`containment_inspections`テーブルを**点検を明示登録した時にのみ**作成。未登録セーブの参照はデータベースを変更しない。
- 点検項目は`barrier`（柵・障壁）、`gate`（ゲート）、`backup`（バックアップ）、`emergency_access`（緊急アクセス）の4種類。現役で生存しているInGen社員を担当者に指定し、結果`pass|fail`、自由記述の具体的な根拠を**経営者が明示的に確認した後**に記録する。同日に内容が全く同じものを繰り返しても二重登録しない。結果の変更は別の監査イベントに残す。申告はセーブデータ内の`containment_inspection_declared`イベントへ元情報を保存し、世界線ごとに完全分離される。
- **有効期限は7ゲーム日（試験用ゲーム仮定）**。経過8日以上で点検結果が古くなる。点検担当者が退職/死亡/他組織へ移籍した場合も現行の確認根拠として使えない。点検が不合格、未登録、期限切れの場合は`missing_or_expired_checks`に明記。
- 08-02の`PowerGrid.site()`から囲いごとの計画供給元と過負荷判定を取得。警備部門の有効なInGen所属責任者の有無と、囲いの`active`状態も照合。点検全4項目の適格な`pass`・電力**計画上の容量充足**・警備責任者・施設稼働がすべてそろった時だけ`planning_review_ready=True`（**次のレビューに進める条件がそろったこと**）とする。
- **絶対的な安全境界**：たとえ`planning_review_ready=True`でも、`actual_fence_energized_verified=False`、`actual_containment_verified=False`、`animals_present_verified=False`、`animals_released=False`、`safety_approved=False`。点検は`self_reported`で、物理計測・現場工事・本当の電気柵作動・恐竜輸送・孵化・事故・収支変更・開園許可を意味しない。
- ゲーム内CLI（`executive.py`の`指示>`）：`/containment-status`（2島のレポート）、`/containment-site nublar|sorna`、`/containment-inspect 囲いID barrier|gate|backup|emergency_access pass|fail 担当社員ID 点検根拠`（明示的なyes/はい確認を要求）。PowerGridと同じく、**設定記録は人間が確定し、AIは勝手に実行しない**。

### テストと次工程

- `tests/test_containment.py` **31件**：初期未知状態、未登録照会の非変更、島の分離、囲い以外・不正サイト/入力の拒否、現役社員制約、根拠文字列・失敗/合格、同日冪等と変更監査、7日有効/8日失効と新規更新、失職/死亡、電力/警備/囲いの未準備・過負荷・接続解除、全計画確認後も安全承認しない、世界線独立、SQLite再起動保存、経営者権限剥奪など。
- **既存532件＋新規31件＝予定563件**。ユーザーが自宅Windowsで`verify_phase08_03.py`を実行し、`Ran 563 tests`/`OK`/`[PASS] Phase 08-03 acceptance: 563 tests passed.`を確認するまでは受入れ待ち。新規テストは一時・メモリ内データだけを使用し、実セーブとGeminiには触れない。

```cmd
cd /d "C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim"
git pull --ff-only
py -X utf8 -u verify_phase08_03.py
```

次の候補は08-04で**研究結果／DNA段階と孵化前のプロジェクト管理**、08-05以降で**恐竜個体／給餌・健康・実際の柵・安全事件**を、許諾と施設・福祉確認を段階的に追加する。08-03では恐竜実個体や現実の物理故障は一切生成しない。

### Phase 08-03 正式受入れ（2026-12-14 JST）

ユーザーの自宅Windowsで `git pull --ff-only` により `f684a1c..b943d53` をFast-forward取得し、`py -X utf8 -u verify_phase08_03.py` を実施。ログは **`Ran 563 tests in 12.054s`、`OK`、`[PASS] Phase 08-03 acceptance: 563 tests passed.`**。563/563合格、失敗0・エラー0。Phase 08-03の点検宣言・期限・電力計画・警備照合の実装スコープを正式受入れ完了とする。実通電・動物個体生成・物理安全承認を意味しない。ユーザーの指示どおりPhase 08-04開発へ進む。main未変更。

## Phase 08-04 — 恐竜種別DNA研究の記録と孵化前レビュー（2026-12-14 JST）

### 08-03の合格確認
ユーザー自宅Windowsで `git pull --ff-only`（`f684a1c..b943d53`）後、`py -X utf8 -u verify_phase08_03.py` が **563/563件合格、12.054秒、失敗0・エラー0**。08-03のスコープは正式受入れ完了。08-04は実装済みだがユーザーのWindows受入れテスト未実施。mainは未変更。

### 研究記録の設計と実装
- 新規`jp_core/dino_research.py`の`DinoResearch`。1985年初期シナリオに定義済みの恐竜`species`を対象に、既存の汎用研究技術`tech_specimen`、`tech_ancient_dna`、`tech_sequence`、`tech_genome`、`tech_embryo`、`tech_hatch`に対応する6段階の**種別研究書類の確認履歴**を記録する。種別段階は`specimen`, `ancient_dna`, `sequence`, `genome`, `embryo`, `hatch_preparation`。一般技術が`available`になったことは**その種のDNA復元を意味しない**。
- 世界線・種ID・段階で一意なSQLite`dino_research_reviews`。設定テーブルは最初の明示登録時だけ作成し、通常の概要/種別読み取りはDBを変更しない。登録時には**対象となる汎用技術がavailable**、**直前の種別段階が有効な確認を持つ**、**担当研究者が生存中の現役InGen社員**、**具体的な記録根拠を添付**という条件を必須とする。
- 経営者の明示的な`yes/はい`確認で記録。ゲーム内`executive.py`の`指示>`から`/dna-status`（全種）、`/dna-species velociraptor`（特定種）、`/dna-review velociraptor specimen wu 研究ノート記録`（種別研究の確認）。書類の変更は`dino_research_review_declared`監査イベントに保存。同じ内容の再記録は冪等。担当者の死亡・退職・他組織異動、対応する汎用技術の利用不能、直前段階の失効がある場合は`review_current=False`になる。
- **科学的・ゲーム的制約**：これは人間が申告した**ドキュメンタリー上の研究マイルストーン**。材料の実証、配列解析の成功、胚の製造実績や細胞の生物学的安定性を認定しない。`hatch_preparation`まで揃っても、**恐竜の生成・孵化・解放・人口増加を実行しない**。既存の研究プロジェクトの`progress`、施設、財務、`species.population`、`ingen.dinosaur_count`は変更しない。外部AI呼出しなし。
- 想定の今後：08-05以降で追加の有効な研究成果をゲーム世界へ権威付ける要件、実際の胚と動物個体のライフサイクル、餌・健康・収容・許可の厳格な条件を段階的に設計。08-04単体で孵化が成立したとは扱わない。

### 検証
`tests/test_dino_research.py`新規**26件**。初期世界、種の登録状況、読取非変更、無効ID、汎用技術未完成・研究者不在、逐次段階・全段階の記録、個体数不変・既存研究進捗不変、記録根拠/入力チェック、同内容冪等・証拠更新監査、研究者失効・技術失効と後続への波及、2世界の隔離、同一世界の種分離、DB再開、経営者権限、イベント証跡など。従来563件＋26件＝**予定589件**を全体オフライン回帰する。

```cmd
cd /d "C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim"
git pull --ff-only
py -X utf8 -u verify_phase08_04.py
```

期待ログ：`Ran 589 tests`、`OK`、`[PASS] Phase 08-04 acceptance: 589 tests passed.`。ユーザーWindows実行ログを受け取るまでは「**08-04 GitHub実装済み・受入れ待ち**」として記録する。合格後は確認を挟まず08-05に進む。

### Phase 08-04 正式受入れ完了（2026-12-14 JST）

ユーザーのWindows端末で `git pull --ff-only` が `b943d53..fcc4459` Fast-forward。`py -X utf8 -u verify_phase08_04.py` の出力は **`Ran 589 tests in 12.085s`、`OK`、`[PASS] Phase 08-04 acceptance: 589 tests passed.`**。589件全件成功、失敗0・エラー0。汎用研究技術と種別の書類上のDNAマイルストーン確認の今回実装スコープを正式受入れ完了。胚・個体生成や実際の孵化は含まれない。ユーザーの方針に従い確認なしで08-05へ進む。main未変更。

## Phase 08-05 — 胚バッチの研究・作製計画台帳（2026-12-14 JST）

### 前提
ユーザーのWindowsで08-04は **589/589件合格（12.085秒）**。08-04の6段階・種別DNA書類レビューの今回実装範囲は正式受入れ済み。08-05は開発ブランチ`feature/autonomous-world`に実装済み、Windows検証前。mainは未変更。

### 実装したモデル
- `jp_core/embryo_batches.py`に`EmbryoBatches`を追加。独立した世界線ごとの`embryo_batch_plans`（計画ID、種、島、研究施設、担当科学者、計画数量、目的、日付、状態）を必要時にSQLiteへ追加。**初期データには胚・実個体を一切追加しない。**
- 研究計画を`draft`で登録、経営者の明示確認による`approve`で`approved`、または`cancel`で`cancelled`。確定後の異なる判断への書き換えは禁止。同じ判断は冪等。登録自体も同一世界内の計画ID重複を拒否。
- 作成・承認時の条件：対象の`species`がシナリオに存在、`DinoResearch.species()['pre_hatching_dossier_complete']`が真、担当科学者が現役で生存しているInGen社員、`nublar`または`sorna`島内に実在する`park_role='lab'`の稼働中研究施設。記録直後に対象研究技術・人員・施設の条件が失効していれば**承認時点で再評価して拒否**。数量は1～1000（ゲーム運用上の暫定上限）の整数。世界線間で設定を隔離する。
- 登録と判断を監査イベント`embryo_batch_plan_created`、`embryo_batch_plan_decided`に保存。実ゲーム上の`species.population`、`ingen.dinosaur_count`、`research.progress`、施設稼働・経営資金は変えない。計画の`quantity`は**実際に保有する胚数ではない**。`physical_embryos_verified=0`と`living_dinosaurs_created=0`を区別し、実態の証明なしに生物が存在すると扱わない。自動孵化・繁殖・給餌・飼育・物理事件・外部AI呼出しなし。
- ゲーム内の`executive.py` `指示>`に`/embryo-plans [計画ID]`、`/embryo-plan 計画ID 種ID nublar|sorna 研究施設ID 研究者ID 数量 計画目的`、`/embryo-decide 計画ID approve|cancel`を追加。変更は明示的な`yes/はい`確認後だけ実行。WindowsのCMD/PowerShellではなくゲーム内CLIで入力する。
- **重要な制約**：`lab_initial`は1985年シナリオでは`research_base`にあるので、ヌブラル島またはソルナ島の研究施設と混同してはいけない。新たに島内の`park_role='lab'`施設が稼働していることは、ユーザーの施設建設・シナリオデータを通じて正式に記録される必要がある。08-05は自動建設しない。

### 回帰テストと未完了事項
- `tests/test_embryo_batches.py`：新規**26件**。初期無変更、書類・研究室・サイト・研究者の必須条件、draft/approve/cancel各状態、承認冪等と確定済みの再判断拒否、承認時の再評価、失効後の取消、入力形式・数量/根拠制限、複数バッチの計画数量合算、世界線分離、監査イベント、権限確認、読取無変更、SQLite再起動後の永続化など。
- 既存589件＋新規26件＝**予定615件**。実セーブとGemini APIは使用せず、一時/メモリ内の世界線だけで全体回帰する。
- **08-05のWindowsテストは未実施。**期待ログ：`Ran 615 tests`、`OK`、`[PASS] Phase 08-05 acceptance: 615 tests passed.`。

```cmd
cd /d "C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim"
git pull --ff-only
py -X utf8 -u verify_phase08_05.py
```

合格を確認したらユーザーの指示に従い即座に08-06へ進み、動物個体台帳の**正式な生成条件**、研究施設と実際のインキュベーション事象の区別、個体ごとの健康・所在・収容の整合性、繁殖・孵化・権限承認などを慎重に追加する。

## Phase 08-06 — 胚識別台帳・培養状態の管理基盤（2026-12-14 JST）

前提：ユーザーWindowsで `py -X utf8 -u verify_phase08_05.py` が **615/615件PASS、12.291秒、失敗0・エラー0**。Phase 08-05の**胚作製計画の記録スコープ**は正式受入れ完了。Phase 08-06は開発ブランチで実装済み、Windowsでの受入れは未実施。main未変更。

### 追加した機能
- `jp_core/embryo_inventory.py` の`EmbryoInventory`と、初回登録時だけ作成する`embryo_specimen_records`テーブル。ユーザーが実ゲーム内で申告した**胚識別ID、承認済みバッチID、種ID、島、研究施設、担当研究者、証拠文字列、登録日・更新日、状態**を世界線単位で保存。既存セーブの参照ではテーブルを作らず、状態を勝手に変更しない。
- 新規個体台帳は**承認済みバッチ**からしか登録できず、バッチ内の登録済み胚ID数は`approved`計画の数量以下に制限（非生存状態になった記録も累計登録数として数える）。島内で稼働している`park_role='lab'`施設、現役InGen研究者、現在有効な種別DNA書類レビューが必要。
- 状態は`registered`（申告登録）→`incubating`（培養中の申告）→`viability_review`（生存可能性の書類確認待ち）の順。各状態から必要に応じて`nonviable`（非生存の申告）への遷移を許可し、`nonviable`から復帰不可。途中段階を飛ばせず、同じ状態への再指定は冪等。非生存の申告は研究施設が停止しても可能。担当研究者は各状態遷移時に再確認。
- ゲーム内CLI `/embryo-specimens [バッチID]`、`/embryo-register 胚ID バッチID 研究者ID 根拠`、`/embryo-stage 胚ID incubating|viability_review|nonviable 研究者ID 根拠`。登録・状態遷移は経営者が`yes/はい`で明示確認後のみ。イベント`embryo_specimen_attested`/`embryo_specimen_state_attested`が証拠と判断を監査可能に保持。
- **厳格な意味の区別**：現状は人が申告した**ゲーム内の胚サンプル登録**であり、現実の生物学的証明・細胞の実在・胚の作製作業そのものを自動シミュレーションするものではない。実際の孵化・恐竜個体の誕生・個体数増加・移動・給餌・飼育・電気柵通電・来園者安全許可を実行しない。既存`species.population`、`ingen.dinosaur_count`、研究進捗と資金は変更しない。外部API呼び出しなし。

### 検証と受入れ
`tests/test_embryo_inventory.py` **新規23件**で、初期読み取り・承認必須・個体識別と数量上限・重複ID・許可された状態遷移・非生存終端・段階飛ばし拒否・冪等・施設停止・書類無効化・現役研究者・世界線隔離・監査履歴・読み取り非変更・SQLite再起動後の保存確認・経営者権限などを試験。
全体回帰は既存615件＋23件＝**638件**。実セーブ・Geminiを利用せず一時/メモリ内の世界だけで実施。

```cmd
cd /d "C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim"
git pull --ff-only
py -X utf8 -u verify_phase08_06.py
```

期待ログ：`Ran 638 tests`、`OK`、`[PASS] Phase 08-06 acceptance: 638 tests passed.`。現時点では**08-06実装済み・ユーザーWindows受入れ待ち**。合格後は確認を挟まず08-07へ進む。

### Phase 08-06 正式受入れ完了（2026-12-14 JST）

ユーザーのWindows環境で `git pull --ff-only` が `8061d85..d229b38` にFast-forwardされ、`py -X utf8 -u verify_phase08_06.py` の結果は **`Ran 638 tests in 12.822s`、`OK`、`[PASS] Phase 08-06 acceptance: 638 tests passed.`**。638/638件合格、失敗0・エラー0。胚識別台帳・培養段階の今回の実装範囲を正式受入れ完了とする。実物の胚の生物学的存在や孵化の完了を意味しない。ユーザー指示に従い即08-07へ着手する。mainは変更しない。

## Phase 08-07 — 経営者による孵化確定・恐竜個体・健康管理（2026-12-14 JST）

### 実施条件と受入れ状況
Phase 08-06はユーザーの自宅Windowsにて **638/638件 PASS（12.822秒）**。個体識別と培養状態の胚台帳について実装スコープを正式受入れ完了。08-07は`feature/autonomous-world`ブランチに実装済み、**Windows受入れテスト未実施**。安定版`main`は変更していない。

### 恐竜個体の生成と出自
- 新規`jp_core/dinosaur_lifecycle.py`の`DinosaurLifecycle`。08-06の`embryo_specimen_records`で`viability_review`まで段階的に進んだ申告胚を、**経営者が確認した明示的な`hatch`操作でのみ**ゲーム内の`entity_type='dinosaur'`として生成する。生物の成長・孵化にかかる物理時間や成功率の自動シミュレーションではなく、明示的な孵化確認のゲーム状態反映。`dinosaur_hatch_records`に世界線・元胚ID・新個体ID・種・バッチ・研究者・根拠・日付を保存。
- 孵化実行前に**登録済み胚が`viability_review`**、**承認済み元バッチ**、**種別DNAの6段階書類レビューが現在も有効**、**稼働中の島内`park_role='lab'`研究施設**、**生存している現役InGen研究者**を再検証。孵化済胚の再利用不可。新恐竜IDは同一世界の全Entity IDと重複不可。`embryo_inventory.transition()`にも孵化済みの胚状態更新禁止を追加。
- **実ゲーム内の個体数**を更新するため、`species.state.population`と`ingen.state.dinosaur_count`を**個体Entity作成と同じSQLiteトランザクション内**で+1。孵化後の初期状態は`alive=True`、`life_stage='hatchling'`、`health='unknown'`、`housing='lab_quarantine'`、`location_id=元研究室`、`enclosure_placement_authorized=False`、`welfare_verified=False`。08-03の警備や電気柵の「計画が整っている」状態を、**実際の収容施設への移送許可には使用しない**。DNA書類だけで自動産卵・孵化や安全承認をしない。
- 健康状態は`unknown/stable/needs_care/critical/deceased`を人間が根拠・担当者付きで申告。`deceased`は不可逆で`alive=False`、会社と種の生存個体数を一回だけ-1。死亡後の回復・二重死亡・個体数の負数化を拒否。通常の健康更新では個体数不変。健康更新・孵化は`dinosaur_health_attested`、`dinosaur_hatch_attested`として監査イベントに保存。
- **誤解防止**：この段階で実装する「生きた恐竜」とは**ゲーム世界内に経営者が確定して存在させた個体データ**である。ユーザーの承認なしに自律的に新個体を作らず、現実の遺伝子実験・動物生存を証明するものでもない。飼育・餌・時間経過による成長・疾病・誕生成功率・死亡事故・収容檻への移送・観光客との遭遇・費用を自動生成しない。以後の工程で安全・福祉・運用状態を拡張する。
- ゲーム内CLI：`/dinosaurs [個体ID]`、`/dinosaur-hatch 胚ID 新個体ID 研究担当者ID 孵化確認根拠`、`/dinosaur-health 個体ID unknown|stable|needs_care|critical|deceased 担当者ID 根拠`。後二者は**yes/はいを必須**とし、個体数増減や死亡という不可逆な影響を事前説明する。AIは経営者の確認を代行しない。

### Windows受入れ手順
`tests/test_dinosaur_lifecycle.py`に新規**24件**：初期状態と後方互換、元胚・遷移の制約、1胚1孵化、個体ID重複拒否、2個体の合算、ゲーム時間だけでは自動孵化しない、失効研究/施設/研究者の拒否、個体隔離、健康と死亡時の個体数の整合、不可逆死亡、他世界隔離、イベント証跡、権限拒否、SQLite再起動など。全体回帰は**既存638件＋新規24件＝662件**。

```cmd
cd /d "C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim"
git pull --ff-only
py -X utf8 -u verify_phase08_07.py
```

期待出力：`Ran 662 tests`、`OK`、`[PASS] Phase 08-07 acceptance: 662 tests passed.`。合格ログ受領までは**08-07 GitHub実装済み・Windows受入れ待ち**。合格確認後はユーザーの指示どおり自動で08-08へ進む。

## Phase 08-08 — 恐竜の給餌・餌在庫・隔離収容先管理（2026-12-14 JST）

### 08-07の受入れ実績
ユーザーがWindowsで`git pull --ff-only`により`d229b38..e026654`をFast-forwardし、`py -X utf8 -u verify_phase08_07.py`を実行。結果は **662/662件合格、13.188秒、失敗0・エラー0**。明示承認によるゲーム内孵化・個体数・健康台帳の実装スコープを正式受入れ完了。

### 08-08実装済み（Windows受入れ待ち）

新規`jp_core/dinosaur_care.py`の`DinosaurCare`にて、**島別餌在庫と経営支出を伴う実ゲーム内給餌台帳**を追加する。
- `dinosaur_feed_stocks`：世界ID・島ID・餌区分（`meat`／`plants`／`fish`）別に在庫数量を保持。初期在庫は0。購入には有効な島の土地利用権、明示した数量・単価・一意の取引番号が必要。`Management.post`を使用して経営資金を**同一トランザクションで減額**し、既存の会計台帳に`animal_feed_purchase`として記録する。残高不足と重複取引番号は在庫変更ごとロールバック。餌単価はプレイヤーによる購入時の入力値であり、外部市場や現実相場をAIが捏造しない。
- `dinosaur_feed_log`：恐竜個体ID・種・担当者・ゲーム日・餌種別・数量・根拠で給餌実行を記録。**現役InGen社員の確認・恐竜の生存・同じ島で購入済の十分な在庫**を必須とし、給餌時に在庫を厳密に差し引く。種ごとに暫定的に割当てた`meat/plants/fish`のゲーム上の食性以外は拒否する。映画正史の厳密な食性確定、年齢・体重別栄養計算、給餌量の生物学的適正を保証しない。給餌では健康や個体数を勝手に改善しない。
- 個体ごとの最終給餌ゲーム日・経過日数・隔離研究室・食性区分と残在庫を読み取り専用`/dinosaur-care [nublar|sorna]`で表示。**未給餌だから即病気や餓死**という未実装の因果関係は捏造しない。給餌なしで時間経過しても在庫が自動で減ることはない。
- `relocate_quarantine()`で、恐竜を**同じ島の既に`active`で`park_role='lab'`の研究施設**へ経営者の承認と担当者・根拠付きで隔離移送できる。移送先がラプトル檻などの`enclosure`、別島、未建設・停止中施設の場合は拒否。`housing='lab_quarantine'`と`enclosure_placement_authorized=False`は維持し、電気柵計画や自己申告点検で実際の収容安全が成立したと偽らない。自動恐竜放出なし。
- CLI変更は全て`yes/はい`で明示確定：`/dinosaur-feed-buy nublar meat 10 100 feed-ref-001`、`/dinosaur-feed dino1 meat 3 wu 給餌記録`、`/dinosaur-quarantine dino1 nublar_lab wu 移送根拠`。いずれもゲーム内`executive.py`の`指示>`で入力する。自動実行・Gemini呼出しなし。
- ゲーム上の**永続化された事実**は「購入・在庫減・給餌記録・隔離場所の変更」。現在の餌の栄養要求量が満たされたこと、健康が改善したこと、安全な実際のパドック移送・事故不発生の保証ではない。別世界線との完全隔離、セーブ再起動、支出台帳、監査イベントを対象とする。

### 受入れテスト
`tests/test_dinosaur_care.py`：新規**27件**。空の世界・土地使用権・費用と残高・重複取引・購入累計・資金不足・給餌在庫消費・不足時の無変更・餌種別適合・型と数量の拒否・世界線隔離・死亡個体/退職担当者の拒否・最終給餌経過日・時間進行での非自動給餌・同じ島の稼働中研究室間での隔離移動・パドック/島間の移送禁止・イベント証跡・経営者権限・SQLite再起動。
**既存662件＋新規27件＝合計予定689件**のオフライン全体回帰。テストは一時・メモリ内SQLiteだけを使用し、実セーブやGemini APIを使わない。

```cmd
cd /d "C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim"
git pull --ff-only
py -X utf8 -u verify_phase08_08.py
```

期待：`Ran 689 tests`、`OK`、`[PASS] Phase 08-08 acceptance: 689 tests passed.`。**現在は実装済み、Windows受入れ待ち**。合格したらユーザーの希望どおり自動的に次の工程へ進む。mainは変更しない。

### Phase 08-08 正式受入れ完了（2026-12-14 JST）

ユーザーのWindows環境で `git pull --ff-only` は `Already up to date.`、続く `py -X utf8 -u verify_phase08_08.py` のログは **`Ran 689 tests in 13.768s` / `OK` / `[PASS] Phase 08-08 acceptance: 689 tests passed.`**。689件合格、失敗・エラーともに0件。給餌在庫・経営資金との照合・同じ島の研究施設間の隔離移送を対象とする今回の実装範囲について、08-08の正式受入れを記録。自動の疾病判定・実際の電気柵承認・パドック移送は含まれない。ユーザーの合格後継続方針に従いPhase 08-09に着手。安定版mainは変更しない。

## Phase 08-09 — 飼育記録に基づく個体別の要確認事項（2026-12-14 JST）

### 前提
ユーザーのWindowsで `git pull --ff-only` は `Already up to date.`、`py -X utf8 -u verify_phase08_08.py` の結果は **689/689件PASS、13.768秒、失敗0・エラー0**。08-08の給餌在庫・支出・研究室間隔離移送の実装スコープを正式受入れ完了。08-09はGitHub開発ブランチに実装済みだが、**Windowsでの受入れ試験は未実施**。mainは変更しない。

### 実装した機能
- `jp_core/dinosaur_welfare.py` に `DinosaurWelfare` を追加。08-07の個体ID・健康記録、08-08の購入済み餌在庫・個体別給餌履歴・収容先と稼働状態を**読み取り専用**で横断し、個体単位に注意事項を一覧化。既存データから導出し、新規テーブルや監査イベントは発生させない。
- 生存個体のみを表示し、死亡個体は既存`DinosaurLifecycle`に残す。健康状態`critical`は緊急要確認、`needs_care`や`unknown`は要確認。給餌履歴未登録、直近給餌記録が暫定しきい値より古い、島別・暫定食性別の餌在庫が0、隔離場所の施設が不明・停止中などのフラグを付ける。
- 給餌記録の確認間隔は**標準7ゲーム日、設定可能1～365ゲーム日**という試験用のゲーム上の暫定値（種ごとの栄養必要量を示さない）。給餌履歴の古さは「給餌の確認を促す」という意味だけで、飢餓・疾病・死亡・健康悪化を自動判定しない。餌が何単位必要か、生物学的な栄養が満たされているか、医療診断が成立したかを保証しない。
- 結果は`urgent_review`/`review`/`observed_no_flag`に分類。フラグが無くても**動物福祉や健康安全性の承認ではない**。餌の自動購入・給餌・治療・事故・飼育檻移送・管理者操作は一切しない。`read_only=True`、`api_calls=0`を明示。
- ゲーム内`executive.py`の`指示>`に`/dinosaur-welfare`と`/dinosaur-welfare nublar 7`などを追加（島名は任意、整数の確認間隔を指定する場合は島名が必要）。WindowsのCMDコマンドではない。AIサービスを使用しない。

### オフライン受入れテスト
`tests/test_dinosaur_welfare.py`に**18件**を追加。空の世界・無変更、無給餌と未評価の健康、餌在庫欠品と有料購入後の解消、給餌後・7日・8日経過時の記録検査、critical/needs_care、収容研究室停止、生存/死亡区別、警告0件でも医療保証しないこと、入力異常と島別集計、別世界線隔離、読取専用・閾値変更による警告のみの変化を検査。既存689件＋新規18件＝**707件の全体回帰**。

```cmd
cd /d "C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim"
git pull --ff-only
py -X utf8 -u verify_phase08_09.py
```

想定出力：`Ran 707 tests`、`OK`、`[PASS] Phase 08-09 acceptance: 707 tests passed.`。**合格ログを確認するまでは08-09受入れ待ち**。合格したらユーザーの指示に従い確認を挟まず次工程へ進む。

## Phase 08-10 — 飼育上の警告案件台帳・担当者の判断管理（2026-12-14 JST）

### 08-09合格
ユーザーが自宅Windowsで `git pull --ff-only` により `68750c7..c60c9ba` をFast-forward、`py -X utf8 -u verify_phase08_09.py` の結果は **707/707件合格、13.817秒、失敗0・エラー0**。08-09の飼育状態と給餌・健康記録の読取スクリーニングを正式受入れ完了。08-10は`feature/autonomous-world`に実装済み・Windows受入れ待ち。mainは変更していない。

### 追加実装
- `jp_core/welfare_cases.py`：`WelfareCases`。08-09 `DinosaurWelfare.review()` が根拠にする既存の恐竜個体・健康・給餌履歴・餌在庫・研究施設を再利用。**経営者が明示的に実行する`capture()`操作だけ**が`dinosaur_welfare_cases`テーブルへ警告案件を登録し、世界ID・恐竜個体ID・警告種別・初回確認ゲーム日・状態を保存する。
- 同じ世界線・恐竜個体・警告種別に対し、**未解決の案件は1件だけ**。SQLiteの部分ユニークインデックスで重複を防ぎ、連続キャプチャも冪等。ただし案件が解決された後に同じ警告が再発した場合は、**新しい案件として再登録**して過去の解決記録も保存する。
- 状態は`open`、`acknowledged`、`resolved`。`decide(case_id,acknowledge,assignee_id,note)`で生存する現役InGen社員へ対応記録を割当てる。`resolve`には**現在の08-09全島レポートから当該警告が消えていること**が必要。まだ発生中なら解決を拒否。案件番号の重複無し、他の世界線とは分離、SQLite再起動後も履歴は保持。
- 新規`welfare_case_opened`と`welfare_case_decision`監査イベントを記録。**案件の作成・担当者の割当て・解決の台帳処理のみ**で、給餌・在庫購入・治療・恐竜の健康悪化や死亡・移動・経営支出などを自動実行しない。飼育警告は仮のゲーム上の記録しきい値であり、獣医学的診断や栄養の適正を意味しない。
- ゲーム内の`executive.py`の`指示>`で、`/welfare-cases`、`/welfare-capture [nublar|sorna] [確認間隔]`、`/welfare-decision 案件番号 acknowledge|resolve 担当者ID 判断根拠`を追加。書込時は`yes/はい`の確認が必須。**日付経過での自動収集はデフォルトOFF**。将来の日次管理自動化を行う場合も、記録作成と実際の行動権限を分離する。

### 検証・引継ぎ
`tests/test_welfare_cases.py`に新規**17件**。空・無変更世界、対象個体と警告の作成、二重登録拒否、担当者への割当て、同一判断の冪等、警告が存在する限り解決拒否、実際の餌購入で警告が消えた後の解決、再発案件の新規発番、動物状態無変更、非雇用社員・異常入力拒否、別世界線分離、読取専用、SQLiteの再開、時間経過による自動介入なしなど。既存707件＋新規17件＝**予定724件**のオフライン全体回帰。

```cmd
cd /d "C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim"
git pull --ff-only
py -X utf8 -u verify_phase08_10.py
```

期待：`Ran 724 tests`、`OK`、`[PASS] Phase 08-10 acceptance: 724 tests passed.`。本機でのテスト実行はまだできていないので、**08-10はWindows受入れ待ち**。合格確認後はユーザーの希望に従い確認なしで次の工程へ進む。

## Phase 08-11 — 飼育警告の対応期限・担当者状況の追跡（2026-12-14 JST）

### 08-10の受入れ
ユーザーのWindows環境で `git pull --ff-only` が `c60c9ba..cebb3bc` へFast-forwardされ、`py -X utf8 -u verify_phase08_10.py` は **724/724件PASS（14.059秒）、失敗0・エラー0**。08-10の人間管理による警告案件記録・確認・解決の実装範囲を正式受入れ完了。Phase 08-11はGitHub開発ブランチに実装済み・Windows受入れ待ち。mainは変更していない。

### 実装内容
- `jp_core/welfare_followup.py`の`WelfareFollowup`を追加。08-10`WelfareCases`の既存の世界線別ケースと、その人間の判断に対して、**管理者が明示承認した**対応担当者、ゲーム日付での期限、対応方針を`welfare_case_followups`へ記録する。読取時はテーブル作成やセーブ更新なし。
- `schedule(case_id,assignee_id,due_date,instruction)`は正の整数の案件番号、当該世界に実在し解決前の警告、在職・生存しているInGen所属担当者、過去ではないISO形式の日付、非空で500文字以内の対応指示を必須とする。同一内容を再登録しても変更・監査イベントを増やさない。期限・担当者の変更はゲーム内`welfare_followup_scheduled`イベントに変更前期限付きで保存。世界線間隔離あり。
- `report(due_within_days=2)`は既存警告台帳と現在の担当者・ゲーム日付を再評価する**読み取り専用**の対応状況表示。個別の案件を`assignment_required`（担当なし・担当者が不在）、`due_date_required`（期限未登録）、`overdue`、`due_soon`（指定した日数以内、当日も含む）、`scheduled`、`resolved`に分類し、各件数を集計。解決済み案件は履歴のまま残す。
- **強い制約**：期限になってもAIやシミュレーションが自動で健康状態を変えたり、給餌・治療・資金支出・恐竜の移送・警告の解決を行わない。これは将来の動物飼育作業を経営者が管理するための期日・責任者の台帳機能であり、動物福祉・獣医療の安全性を認証するものではない。
- ゲーム内`executive.py`の`指示>`：`/welfare-followups [期限接近日数]`で照会、`/welfare-schedule 案件番号 担当者ID YYYY-MM-DD 対応方針`で登録。登録は明示的な`yes/はい`確認を要求し、未承認の変更なし。外部AI APIなし。

### テストと引継ぎ
`tests/test_welfare_followup.py`に新規**19件**。初期非変更、未担当案件、予定日・担当者設定、接近・当日・超過、時間進行での無処置、同一登録冪等、期限変更監査、担当者の失効、不正入力や過去期限拒否、解決案件の再予定拒否、報告非変更、世界線隔離、経営者権限、DB再起動永続化。**従来724件＋19件＝743件**の全体オフライン回帰。

```cmd
cd /d "C:\Users\suzuk\OneDrive\デスクトップ\趣味\jpsim"
git pull --ff-only
py -X utf8 -u verify_phase08_11.py
```

期待：`Ran 743 tests`、`OK`、`[PASS] Phase 08-11 acceptance: 743 tests passed.`。**08-11 Windows受入れは未実施**。合格を確認したら確認を挟まず次工程へ進む。


### Phase 08-11 正式受入れ
2026-12-14 JST、Windowsでコミット37801ceを取得し、743/743件合格（14.280秒）、失敗・エラー0。

## Phase 08-12 — 飼育区画設定・承認付き収容移送
単一種・定員・担当者を世界別に設定。既存の囲い施設のみ対象。ラプトル隔離檻は専用。土地使用権、点検・電力計画・警備、健康stable、給餌記録7日以内、餌在庫、同じ島、収容元・先の稼働を検証し、経営者の明示承認後にゲーム内個体のlocation_id/housingを原子的に更新する。研究室への帰還も承認操作で行う。収容後の条件失効は福祉警告へ反映するが、自動移送・健康変更・脱走は行わない。定員は暫定ゲーム設定、混合種・島間移送・実通電・物理安全認定・開園は未実装。20件追加、763件予定。Windows受入れ未実施。

ゲーム内CLI: /paddocks [nublar|sorna], /paddock-config 区画ID 種ID 定員 担当者ID 根拠, /paddock-transfer 個体ID 区画ID 担当者ID 根拠, /paddock-return 個体ID 研究室ID 担当者ID 根拠。

Windows: git pull --ff-only → py -X utf8 -u verify_phase08_12.py


### Phase 08-12 正式受入れ
2026-12-14 JST、Windowsで61fdb39取得後、763/763件PASS、14.661秒、失敗・エラー0。

## Phase 08-13 — 標準の恐竜生態・成長シミュレーション
ユーザーの方針変更：開発段階なので旧セーブ互換性や新機能初期OFFを必須にしない。生態処理はSimulation.advance内の標準処理。孵化時の初期化、13種の暫定成長・餌必要量プロファイル、日齢・成長・空腹・栄養・ストレス・身体状態を整数で更新。前ゲーム日の実給餌量を次の日次処理で一度だけ反映。収容条件の悪化をストレスに連動、栄養不足で成長を抑制、身体状態悪化・回復を計算。診療申告healthとは分離し、福祉警告とパドック移送条件に統合。日次会計と同一トランザクション。自動死亡・繁殖・給餌・治療は次工程。科学的数値ではなくゲームバランス仮定。/dinosaur-biologyで確認。22件追加、785件予定、Windows受入れ待ち。


### Phase 08-13 正式受入れ
ユーザーWindowsで785/785件PASS、24.029秒、失敗・エラー0。

## Phase 08-14 — 職員の日次飼育業務
標準の日次処理として飼育部門の稼働・責任者、既存のoperations配属、担当島、勤務可否・既存作業・人員枠を確認。1人4個体/日を暫定上限とし、身体状態の悪い個体を優先。既購入の餌から必要量（不足時は部分給餌）を実消費し、当日台帳に記録、次の日次生態処理で反映。現状の勤務設定が有効なら休暇・疲労・休日に従い、勤務設定OFFなら従来の可用性を使用。自動購入、治療、臨床記録変更、島間移送なし。健康確認・獣医レビュー要求を報告。職員のシフト交替・医薬品・治療は後続。ゲーム内 /staff-enroll 職員ID dept_care operations 3 → /care-staff-site 職員ID nublar|sorna → /care-staff。22件追加、807件予定、Windows受入れ未実施。


### Phase 08-14 正式受入れ
2026-12-14 JST、e442007取得後807/807件PASS、20.072秒、失敗・エラー0。

## Phase 08-15 — 飼料調達・配送・予算管理
島・餌種別の在庫目標日数、単価、承認済み残予算、配送日数を明示設定。日次需要を生存個体の必要量から推計、現物在庫と配送中数量を差し引き、物流部門責任者の勤務・他業務・人員枠を確認して1日1件発注。購入時に会計台帳へ支出し予算を減額、配送予定日以降に現物在庫へ反映。土地権失効時は配送保留。再承認まで予算自動補充なし。残予算0で新規発注停止、既払注文は配送継続。日次取引と同一トランザクション。ゲーム内 /feed-policy 島 餌種 在庫目標日数 単価セント 残予算セント 配送日数、/feed-procurement。価格・配送期間は暫定設定、輸送経路・輸送施設容量、医薬品、獣医治療、シフトは未実装。22件追加、829件予定、Windows受入れ未実施。


### Phase 08-15 回帰受入れ
2026-12-14 JST、1d31686取得後、旧verify_phase08_13.pyの全自動検出により829/829件PASS、18.346秒、失敗・エラー0。08-15専用ラベルの実行は未確認だが全829件回帰合格。

## Phase 08-16 — 獣医療・疾病圧・生存
飼育部門operations配属者を経営者がゲーム内獣医として任命、担当島・勤務・他業務・収容条件を照合。獣医は給餌担当から除外、1日3個体まで。医療資材は抽象単位を有料購入し治療で消費。低栄養・高ストレスにより疾病負荷が増え、重症で身体状態が低下。診察でhealthを更新、治療で負荷・身体状態を改善。孵化台帳にある個体が身体状態0で連続3日、または種別の暫定寿命に達すると死亡し個体数を原子的に減算。未登録の試験/輸入個体は個体数整合性が保証されないため自動死亡の対象外。実在の病原体・薬剤・診療法ではなくゲーム設定。自動医療資材発注、感染伝播、外傷、交代シフトは未実装。/vet-assign 職員ID 島、/vet-supply-buy 島 数量 単価セント 伝票番号、/veterinary。22件追加、851件予定、Windows受入れ待ち。

### 08-16 accepted
851/851 PASS, 18.761s, Windows, 2026-12-14.

## 08-17 — 想定外の自然繁殖
人工孵化は雌を標準とし、暫定遺伝特性を持つ成体の一部が低頻度で性転換。健全な同種成体の同一区画に限定して産卵・孵化。未発見個体を内部Entityとして保持し、既知個体数・通常飼育・給餌調達・診療報告から除外。職員の当日飼育記録を発見条件とし、発覚時に既知個体数を更新。未発見個体は通常給餌を受けず、死亡可能。野生採餌・詳細遺伝子・卵管理対策・完全な情報境界監査は後続。/reproduction-reports、開発者用 --json /debug-reproduction。22件追加、873件予定、Windows未確認。

### Phase 08-17 修正: 未発見個体一覧の漏洩
Windows初回受入れ873件中1件失敗（test_public_views_hide_newborn）。DinosaurLifecycle.status の一覧・ID指定双方に visible(e) を適用。発見後の表示および未発見個体ID直接指定への回帰テスト2件追加。受入れ予定875件。修正後Windows試験未実施。

### Phase 08-17 受入れ
Windowsで875/875件PASS、19.288秒（2026-12-14 JST）。

## Phase 08-18 — 恐竜の日次行動・生態系の基礎
パドック内での自律活動（休息・探索・食料探索・群れ行動）、同種成体の縄張り緊張・軽い争い、利用できない飼育施設によるストレスを決定論的に処理。未発見の自然孵化個体のみ野生採餌で栄養・空腹を補正する（有料餌の在庫・台帳を変更せず、人工飼育個体の給餌を置き換えない）。日次生態更新・獣医療の後、自然繁殖の前に処理。未発見個体の行動は職員報告・通常ログから秘匿、管理画面 /dinosaur-behavior は既知の生存パドック個体だけ表示。実際の移動、捕食による死亡、複雑な群れ階層、感染伝播は未実装。27件追加、902件予定、Windows受入れ未実施。

### Phase 08-18 修正（2026-12-14 JST）
Windows初回実行902件中1件失敗。未発見の自然個体が採餌成功した同日の縄張り判定で behavior_mode が agitated に上書きされていた。採餌成功日は縄張り判定を抑制し、栄養回復と負傷なしを回帰テスト2件で確認する設計に修正。予定904件、Windowsでの再受入れ待ち。

### Phase 08-18 受入れ済み
2026-12-14 JST Windows: 904/904 PASS (18.966 s).

## Phase 08-19 — 捕食圧・資源競争
同一パドックで異種の捕食者と被食者が同居した場合に、低頻度で非致死的な捕食接触を決定論的に処理。群れによる被害軽減、捕食圧・狩猟圧、同種個体間の資源競争、ストレスの蓄積を扱う。死亡処理・個体数は既存の獣医療システムに一元化。未発見個体は実際の相互作用に参加しても通常のイベント・ダッシュボードで公開されない。通常の種別専用パドックでは異種捕食イベントが発生しない。/ecosystem コマンド。28件追加、932件予定。現実の捕食学的モデルではなく暫定ゲームバランス。Windows受入れ待ち。

### 08-19 受入れ
2026-12-14 JST: Windows 932/932 PASS、20.973秒。

## Phase 08-20 — 個体特性・群れの序列
種別を問わず安定した個体特性（大胆さ・社交性・縄張り意識・好奇心）を生成。遺伝的レジリエンスと個体IDに依存し、日次乱数で恣意的に変わらない。パドック内の同種成体・亜成体で序列を算定し、alpha / beta / subordinate として管理する。群れは社会性がある種類に限定。序列はゲーム内設定であり、実際の科学的生態関係は主張しない。未発見の個体が群れのリーダーとなっても個体IDは通常報告に出さない。/dinosaur-personality は既知個体のみ表示する。資金・給餌・獣医療は変更しない。24件追加、956件予定。Windows受入れ待ち。

### Phase 08-20 受入れ
2026-12-14 JST Windows 956/956 PASS, 21.674秒。

## Phase 08-21 — 性格・社会序列と行動連動
日次行動、群れの序列、個体の性格を利用し、社会行動・興奮・探索・食料探索時のストレス反応を決定論的に補正。下位個体の緊張、リーダーによる軽減、低大胆性個体の資源競争負担を反映。死亡・負傷・餌購入は独立した責務のまま。未発見個体は内部のみで状態更新し、通常の /dinosaur-social 報告・イベントに漏らさない。25件追加、981件予定。Windows受入れ待ち。

### Phase 08-21 受入れ
2026-12-14 JST Windows 981/981 PASS、22.453秒。

## Phase 08-22 — 個体別職員観察と管理提案
当日 animal_care_daily で実際に担当者IDを持つ既知の生存個体のみ観察。異常ストレス・負傷・栄養・競争圧・捕食圧を段階別に記録し、医療レビュー・飼育環境レビュー・給餌記録レビューを提案（自動実行なし）。職員の雇用有効性を検証し、観察記録は1個体1日1件で重複排除。未発見個体の真実は隠蔽。/dinosaur-observations [nublar|sorna] で最新の正式観察のみ表示。追加26件、総計1007件予定。Windows受入れ待ち。

### Phase 08-22 受入れ
2026-12-14 JST Windows 1007/1007 PASS、22.658秒。

## Phase 08-23 — 職員観察→飼育対応案件
日次の実在する個体別職員観察の review / urgent_review から、未解決案件を重複せず自動起票。起票は事務作業のみ。経営者の明示判断により稼働中飼育部門の現役InGen社員を担当指定。解決には案件後の新しい正常観察が必要で、診療・給餌・移送・支出は行わない。未発見個体を非公開。/dinosaur-care-cases と /dinosaur-care-case 番号 assign|resolve 職員ID 根拠。24件追加、総数1031件予定、Windows受入れ待ち。

### Phase 08-23 受入れ
2026-12-14 JST Windows 1031/1031 PASS、20.935秒。

## Phase 08-24 — 飼育案件業務予定と職員稼働の接続
経営者の明示指示で、既存の担当済み飼育案件に対応予定日・担当職員・作業内容を記録。職員が所属島の飼育operationsに実際に配属され、部門が稼働していることを検証。同一職員・同日期限の未解決案件は2件まで。最新の人事・勤務可否・既存の仕事との競合を読取専用ダッシュボードで表示。解決済みは閉鎖として表示し、未発見個体の案件は非表示。治療や給餌などのゲーム操作は一切行わない。/dinosaur-care-workplan および /dinosaur-care-workplans。24件追加、1055件予定。Windows試験未確認。
