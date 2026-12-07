"""Interactive executive CLI: model can propose, only user can approve."""
import argparse
import json
from jp_core.world import WorldStore
from jp_core.commands import CommandGateway
from jp_core.ai import OfflineParser
from jp_core.gemini import GeminiParser, Usage, GeminiError


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--db', default='jp_new_phase02.db')
    p.add_argument('world_id')
    p.add_argument('--gemini-model', help='Exact free-tier model ID confirmed in AI Studio')
    p.add_argument('--rpm', type=int, default=12)
    p.add_argument('--rpd', type=int, default=450)
    args = p.parse_args()
    store = WorldStore(args.db)
    try:
        gateway = CommandGateway(store, args.world_id)
        parser = GeminiParser(args.gemini_model, Usage(), rpm=args.rpm, rpd=args.rpd) if args.gemini_model else OfflineParser()
        print('InGen executive CLI / 終了: exit')
        while True:
            try:
                text = input('指示> ').strip()
                if text == 'exit':
                    break
                if len(text) > 2000:
                    raise ValueError('Instruction too long')
                try:
                    raw = parser.parse(text, gateway.context())
                except Exception as exc:
                    print('AI接続失敗。限定的なオフライン操作に切替: '+(str(exc) if isinstance(exc,GeminiError) else type(exc).__name__))
                    raw = OfflineParser().parse(text, gateway.context())
                result = gateway.propose(raw)
                print(json.dumps(result, ensure_ascii=False, indent=2))
                if result['status'] == 'approval_required':
                    token = result['token']
                    if input('実行を承認しますか？ (yes/no)> ').strip() == 'yes':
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
