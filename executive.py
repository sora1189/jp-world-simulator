"""Interactive executive CLI: model can propose, only user can approve."""
import argparse
import json
import time
from jp_core.reporting import render
from jp_core.world import WorldStore
from jp_core.commands import CommandGateway
from jp_core.ai import OfflineParser
from jp_core.gemini import GeminiParser, Usage, GeminiError
from jp_core.recovery import ResilientParser


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--db', default='jp_new_phase02.db')
    p.add_argument('world_id')
    p.add_argument('--gemini-model', help='Exact free-tier model ID confirmed in AI Studio')
    p.add_argument('--rpm', type=int, default=12)
    p.add_argument('--rpd', type=int, default=450)
    p.add_argument('--backup-model', choices=['gemini-3.1-flash-lite'])
    p.add_argument('--json', action='store_true', help='Raw report output for debugging')
    args = p.parse_args()
    if args.backup_model and (args.gemini_model != 'gemini-3.5-flash-lite'):
        p.error('Backup supported only with confirmed Flash Lite primary')
    store = WorldStore(args.db)
    try:
        gateway = CommandGateway(store, args.world_id)
        parser = OfflineParser()
        if args.gemini_model:
            usage = Usage()
            primary = GeminiParser(args.gemini_model, usage, rpm=args.rpm, rpd=args.rpd)
            backup = GeminiParser(args.backup_model, usage, rpm=args.rpm, rpd=args.rpd) if args.backup_model else None
            parser = ResilientParser(primary, backup)
        print('InGen executive CLI / 終了: exit')
        while True:
            try:
                text = input('指示> ').strip()
                if text == 'exit':
                    break
                if text == '/reconnect':
                    if isinstance(parser, ResilientParser):
                        parser.reconnect()
                        print('一時停止を解除。次の指示で接続確認します。')
                    else:
                        print('オフラインモードです。')
                    continue
                if len(text) > 2000:
                    raise ValueError('Instruction too long')
                started = time.monotonic()
                try:
                    raw = parser.parse(text, gateway.context())
                    if isinstance(parser, ResilientParser):
                        print('AI: '+parser.last_model)
                except Exception as exc:
                    print('AI接続失敗。限定的なオフライン操作に切替: '+(str(exc) if isinstance(exc,GeminiError) else type(exc).__name__))
                    raw = OfflineParser().parse(text, gateway.context())
                result = gateway.propose(raw)
                print(render(result,args.json))
                print(f'応答処理時間: {time.monotonic()-started:.2f}秒')
                if result['status'] == 'approval_required':
                    token = result['token']
                    while True:
                        answer = input('実行を承認しますか？ (yes/no/はい/いいえ)> ').strip().lower()
                        if answer in ('yes','はい','no','いいえ','取消','exit'):
                            break
                        print('yes / no / はい / いいえ を入力してください。')
                    if answer in ('yes','はい'):
                        print(json.dumps(gateway.approve(token), ensure_ascii=False, indent=2))
                    else:
                        gateway.reject(token)
                        print('取消。状態変更なし。')
            except (ValueError, KeyError, TypeError) as exc:
                print('拒否: '+str(exc))
            except (EOFError, KeyboardInterrupt):
                break
    finally:
        store.close()

if __name__ == '__main__':
    main()
