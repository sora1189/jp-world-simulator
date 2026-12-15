"""Phase 10-03 InGen console: approved orders, safe backups and isolated restores.

No cloud model is invoked until the user explicitly passes --gemini-model and
sends a chat message. Separate orders require browser preview, explicit
confirmation and authoritative CommandGateway approval. Chat remains read-only.\nSwitching between already opened SQLite worlds is session-only.
"""
import argparse
import json
import sqlite3
from tempfile import TemporaryDirectory
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
from urllib.parse import urlsplit,parse_qs
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.ui_dashboard import overview,page_html as legacy_html
from jp_core.ui_control_room import page_html as control_room_html
from jp_core.ui_v02_reference import page_html as prototype_v02_html
from jp_core.ui_contacts import directory,recent_history,chat
from jp_core.gemini import GeminiError
from jp_core.ui_nublar_map import nublar_reference_map
from jp_core.ui_executive_orders import draft,confirm,cancel
from jp_core.ui_saves import catalog,choose
from jp_core.ui_backups import backup_catalog,create_backup
from jp_core.ui_restore import SaveTransfers
from jp_core.release_diagnostics import inspect_release_world
from jp_core.park_opening import ParkOpening


def make_handler(gateway,parser=None,memory=None,temporary_backup_demo=False):
    # The HTTPServer handles requests sequentially; a switch is session-wide.
    # Each selection makes a fresh CommandGateway so old approval tokens expire.
    session={'gateway':gateway}
    transfers=SaveTransfers()
    def current():
        return session['gateway']

    class Handler(BaseHTTPRequestHandler):
        def _allowed_host(self):
            host=self.headers.get('Host','')
            return host.split(':',1)[0].lower() in ('127.0.0.1','localhost')

        def _json(self,status,obj):
            body=json.dumps(obj,ensure_ascii=False).encode('utf-8')
            self._send(status,'application/json; charset=utf-8',body)

        def _send(self,status,mime,body):
            self.send_response(status)
            self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',
                "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; object-src 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if not self._allowed_host():
                self._json(403,{'error':'Loopback host required'})
                return
            url=urlsplit(self.path)
            try:
                if url.path=='/':
                    self._send(200,'text/html; charset=utf-8',control_room_html().encode('utf-8'))
                elif url.path=='/ui-v02':
                    self._send(200,'text/html; charset=utf-8',prototype_v02_html().encode('utf-8'))
                elif url.path=='/legacy-dashboard':
                    self._send(200,'text/html; charset=utf-8',legacy_html().encode('utf-8'))
                elif url.path=='/api/worlds':
                    self._json(200,catalog(current()))
                elif url.path=='/api/backups':
                    b=backup_catalog(current())
                    if temporary_backup_demo:
                        b['reason']='一時ファイル版デモ。終了時にバックアップごと自動削除します。'
                        b['temporary_demo']=True
                    self._json(200,b)
                elif url.path=='/api/qa/diagnostics':
                    self._json(200,inspect_release_world(current()))
                elif url.path=='/api/park/opening':
                    self._json(200,ParkOpening(current()).review())
                elif url.path=='/api/overview':
                    self._json(200,overview(current()))
                elif url.path=='/api/nublar-map':
                    self._json(200,nublar_reference_map(current()))
                elif url.path=='/api/contacts':
                    data=directory(current())
                    data['gemini_enabled']=parser is not None
                    self._json(200,data)
                elif url.path=='/api/history':
                    qs=parse_qs(url.query)
                    if set(qs)!={'speaker_id'} or len(qs['speaker_id'])!=1:
                        raise ValueError('speaker_idを指定してください。')
                    self._json(200,recent_history(current(),qs['speaker_id'][0]))
                else:
                    self._json(404,{'error':'Not found'})
            except (ValueError,KeyError,TypeError) as exc:
                self._json(400,{'error':str(exc)})

        def do_POST(self):
            if not self._allowed_host():
                self._json(403,{'error':'Loopback host required'})
                return
            path=urlsplit(self.path).path
            if path not in ('/api/chat','/api/orders/propose',
                            '/api/orders/confirm','/api/orders/reject',
                            '/api/worlds/select','/api/backups/create',
                            '/api/saves/restore/preview','/api/saves/clone/preview',
                            '/api/saves/transfer/confirm','/api/saves/transfer/reject'):
                self._json(405,{'error':'No such action'})
                return
            if path=='/api/chat' and parser is None:
                self._json(503,{'error':'Geminiが未設定です。明示的に--gemini-modelで起動してください。'})
                return
            # Explicit same-origin request, not an HTML form or 3rd-party site.
            host=self.headers.get('Host','')
            origin=self.headers.get('Origin')
            if (origin is not None and origin!='http://'+host or
                self.headers.get('X-JP-Chat')!='1' or
                self.headers.get('Content-Type','').split(';')[0].lower()!='application/json'):
                self._json(403,{'error':'Same-origin JSON request only'})
                return
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 1<=n<=12000:
                    raise ValueError('送信データが長すぎます。')
                raw=self.rfile.read(n)
                def no_duplicates(pairs):
                    obj={}
                    for key,value in pairs:
                        if key in obj:
                            raise ValueError('重複したJSONキーです。')
                        obj[key]=value
                    return obj
                body=json.loads(raw.decode('utf-8'),object_pairs_hook=no_duplicates)
                if type(body) is not dict:
                    raise ValueError('JSONオブジェクトが必要です。')
                if path=='/api/chat':
                    if set(body)!={'speaker_id','message'}:
                        raise ValueError('speaker_idとmessageが必要です。')
                    result=chat(current(),parser,body['speaker_id'],body['message'],memory)
                elif path=='/api/orders/propose':
                    if set(body)!={'instruction'}:
                        raise ValueError('instructionだけを指定してください。')
                    # Deliberately use offline deterministic parser for UI
                    # commands; a chat response cannot become executable.
                    result=draft(current(),body['instruction'])
                elif path=='/api/orders/confirm':
                    if set(body)!={'token'}:
                        raise ValueError('tokenだけを指定してください。')
                    result=confirm(current(),body['token'])
                elif path=='/api/worlds/select':
                    if set(body)!={'world_id'}:
                        raise ValueError('world_idだけを指定してください。')
                    selected=choose(current(),body['world_id'])
                    session['gateway']=selected
                    transfers.pending.clear()
                    result={'status':'selected','world_id':selected.m.world_id,
                            'session_only':True,'expired_previous_approvals':True}
                elif path=='/api/backups/create':
                    # No client-side path, filename or overwrite arguments.
                    if body:
                        raise ValueError('バックアップ作成に引数は不要です。')
                    result=create_backup(current())
                    if temporary_backup_demo:
                        result['temporary_demo']=True
                elif path=='/api/saves/restore/preview':
                    if set(body)!={'filename'}:
                        raise ValueError('filenameだけを指定してください。')
                    result=transfers.preview_restore(current(),body['filename'])
                elif path=='/api/saves/clone/preview':
                    if body:
                        raise ValueError('世界線複製のプレビューに引数は不要です。')
                    result=transfers.preview_clone(current())
                elif path=='/api/saves/transfer/confirm':
                    if set(body)!={'token'}:
                        raise ValueError('tokenだけを指定してください。')
                    result=transfers.confirm(current(),body['token'])
                elif path=='/api/saves/transfer/reject':
                    if set(body)!={'token'}:
                        raise ValueError('tokenだけを指定してください。')
                    result=transfers.reject(body['token'])
                else:
                    if set(body)!={'token'}:
                        raise ValueError('tokenだけを指定してください。')
                    result=cancel(current(),body['token'])
                self._json(200,result)
            except (ValueError,TypeError,KeyError,UnicodeError) as exc:
                self._json(400,{'error':str(exc)})
            except GeminiError:
                self._json(502,{'error':'Geminiとの通信に失敗しました。モデル・通信・利用枠を確認してください。'})
            except (OSError,RuntimeError,sqlite3.Error):
                self._json(500,{'error':'ゲームの状態更新に失敗しました。世界データとログを確認してください。'})

        def do_PUT(self):
            self._json(405,{'error':'No world mutation API'})
        def do_DELETE(self):
            self._json(405,{'error':'No world mutation API'})
    return Handler


def main():
    p=argparse.ArgumentParser(description='InGen local control room')
    p.add_argument('--demo',action='store_true',help='Disposable in-memory 1985 world')
    p.add_argument('--demo-backup',action='store_true',
                   help='Disposable file-backed 1985 world; all backups deleted on exit')
    p.add_argument('--db',help='Existing SQLite world database')
    p.add_argument('--world-id',help='Existing world ID')
    p.add_argument('--port',type=int,default=8765)
    p.add_argument('--gemini-model',help='Explicitly enable Gemini read-only chat using GEMINI_API_KEY')
    p.add_argument('--no-memory',action='store_true',help='Do not persist chat history')
    p.add_argument('--rpm',type=int,default=12)
    p.add_argument('--rpd',type=int,default=450)
    p.add_argument('--usage-db',default='gemini_usage.db')
    args=p.parse_args()
    if not 1<=args.port<=65535:
        p.error('port must be 1..65535')
    ephemeral_demo=None
    if args.demo or args.demo_backup:
        if args.db or args.world_id or (args.demo and args.demo_backup):
            p.error('Choose exactly one of --demo, --demo-backup, or existing world')
        if args.demo_backup:
            ephemeral_demo=TemporaryDirectory(prefix='jp-world-backup-demo-')
            store=WorldStore(Path(ephemeral_demo.name)/'demo-world.db')
        else:
            store=WorldStore(':memory:')
        wid=create_scenario(store,'UI disposable demo')
    else:
        if not args.db or not args.world_id or not Path(args.db).is_file():
            p.error('Provide existing --db and --world-id')
        store=WorldStore(args.db)
        wid=args.world_id
        if store.get_world(wid) is None:
            p.error('World not found')
    gateway=CommandGateway(store,wid)
    gateway.context()
    parser=None
    memory=None
    if args.gemini_model:
        from jp_core.gemini import GeminiParser,Usage
        parser=GeminiParser(args.gemini_model,Usage(args.usage_db),
                            rpm=args.rpm,rpd=args.rpd)
        if not args.no_memory:
            from jp_core.memory import MemoryStore
            memory=MemoryStore(store)
    server=HTTPServer(('127.0.0.1',args.port),
                      make_handler(gateway,parser,memory,
                                   temporary_backup_demo=args.demo_backup))
    print('JP Control Room: http://127.0.0.1:'+str(args.port),flush=True)
    print('Gemini chat: '+('ENABLED (messages sent only on click)'
         if parser else 'DISABLED (UI preview)'),flush=True)
    print('Game commands: proposal and explicit confirmation only; Ctrl+C to exit.',flush=True)
    if args.demo_backup:
        print('Temporary save and backups will be deleted when this server exits.',flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        store.close()
        if ephemeral_demo is not None:
            ephemeral_demo.cleanup()


if __name__=='__main__':
    main()
