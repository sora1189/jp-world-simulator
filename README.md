# JP World Simulator — v0.0.2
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
外部合意・入金記録は試験用の信頼済み入力であり、AIや一般プレイヤーに無条件で公開する命令ではない。自動交渉・自動売上・AI・GUI・クラウドは未実装。詳細は docs/phase03.md と CHANGELOG.md。
非公式ファンプロジェクト。作品名等は各権利者に帰属。ライセンス未設定。APIキー、セーブDB、第三者画像・地図は登録しない。
