# JP World Simulator — v0.0.1
非公式のAI世界・物語・企業経営シミュレーター。Python 3.10+、標準ライブラリのみ。

## Run
```sh
python main.py create
python main.py list
python main.py show WORLD_ID --type organization
python -m unittest discover -s tests -v
```
WORLD_ID は create/list の world_id。--db はサブコマンドの前に指定。旧JPの保存形式とは独立。

## Phase 02
SQLite世界線・定義/状態・出典・イベント、53件の初期データ。地図座標と16区画は権利確認まで公開保留。ローカル完全版とは異なる。初期資金などは暫定。詳細は docs/phase01.md と CHANGELOG.md。
AI、時間計算、GUI、クラウド保存は未実装。次はPhase 03。

非公式ファンプロジェクト。作品名等は各権利者に帰属。ライセンス未設定。APIキー、セーブDB、第三者画像・地図は登録しない。
