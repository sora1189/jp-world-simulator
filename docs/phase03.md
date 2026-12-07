# Phase 03 / v0.0.2 development prototype
日次進行、整数セント、月次給与の日割り、稼働施設の維持費、研究・建設の日次費用・進捗・完了、技術前提・人員・土地権利チェック、資金不足と完了時の停止、世界線単位のトランザクション。
暫定単価: 年俸60000 USD/人、稼働施設1000 USD/日。研究費・工期・担当人数はCLI指定の試験値。プレイヤーを人員枠から除外する。歴史的実額ではない。
```sh
python main.py create
python simulate.py start WORLD_ID research_specimen --days 10 --daily-cost-cents 500000 --staff 3
python simulate.py advance WORLD_ID --weeks 2
python main.py show WORLD_ID
python -m unittest discover -s tests -v
```
10日で研究が完了し停止する想定。30日単位は暦月ではない。日単位でコミットするため、途中までの進行は保存される。
未実装: 採用・任命・土地取得交渉・売上・資源在庫・契約・研究失敗・詳細な権限検証・AI。建設は土地権利が確立したテスト状態でのみ開始できる。テストは登録したが、実行確認前。mainへの統合は検証後。
