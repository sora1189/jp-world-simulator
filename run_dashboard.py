"""09-02 InGen local console: contacts, optional read-only Gemini chat.

No cloud model is invoked until the user explicitly passes --gemini-model and
sends a chat message. No world action/approval endpoint exists. Chat history
can be recorded in the selected world when Gemini is explicitly enabled.
"""
import argparse
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
from urllib.parse import urlsplit,parse_qs
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.ui_dashboard import overview,page_html as legacy_html
from jp_core.ui_control_room import page_html as control_room_html
from jp_core.ui_contacts import directory,recent_history,chat
from jp_core.gemini import GeminiError


def make_handler(gateway,parser=None,memory=None):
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
                elif url.path=='/legacy-dashboard':
                    self._send(200,'text/html; charset=utf-8',legacy_html().encode('utf-8'))
                elif url.path=='/api/overview':
                    self._json(200,overview(gateway))
                elif url.path=='/api/contacts':
                    data=directory(gateway)
                    data['gemini_enabled']=parser is not None
                    self._json(200,data)
                elif url.path=='/api/history':
                    qs=parse_qs(url.query)
                    if set(qs)!={'speaker_id'} or len(qs['speaker_id'])!=1:
                        raise ValueError('speaker_idを指定してください。')
                    self._json(200,recent_history(gateway,qs['speaker_id'][0]))
                else:
                    self._json(404,{'error':'Not found'})
            except (ValueError,KeyError,TypeError) as exc:
                self._json(400,{'error':str(exc)})

        def do_POST(self):
            if not self._allowed_host():
                self._json(403,{'error':'Loopback host required'})
                return
            if urlsplit(self.path).path!='/api/chat':
                self._json(405,{'error':'This endpoint is read-only'})
                return
            if parser is None:
                self._json(503,{'error':'Geminiが未設定です。明示的に--gemini-modelで起動してください。'})
                return
            # Custom header and strict same-origin validation prevent form CSRF
            # or browser cross-origin writes to the local dialogue memory.
            host=self.headers.get('Host','')
            origin=self.headers.get('Origin')
            if (origin is not None and origin!='http://'+host or
                self.headers.get('X-JP-Chat')!='1' or
                self.headers.get('Content-Type','').split(';')[0].lower()!='application/json'):
                self._json(403,{'error':'Same-origin JSON chat only'})
                return
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 1<=n<=12000:
                    raise ValueError('送信データが長すぎます。')
                raw=self.rfile.read(n)
                def no_duplicates(pairs):
                    obj={}
                    for key,value in pairs:
                        if key in obj:raise ValueError('重複したJSONキーです。')
                        obj[key]=value
                    return obj
                body=json.loads(raw.decode('utf-8'),object_pairs_hook=no_duplicates)
                if type(body) is not dict or set(body)!={'speaker_id','message'}:
                    raise ValueError('speaker_idとmessageが必要です。')
                result=chat(gateway,parser,body['speaker_id'],body['message'],memory)
                self._json(200,result)
            except (ValueError,TypeError,KeyError,UnicodeError) as exc:
                self._json(400,{'error':str(exc)})
            except GeminiError:
                self._json(502,{'error':'Geminiとの通信に失敗しました。モデル・通信・利用枠を確認してください。'})

        def do_PUT(self):
            self._json(405,{'error':'No world mutation API'})
        def do_DELETE(self):
            self._json(405,{'error':'No world mutation API'})
    return Handler


def main():
    p=argparse.ArgumentParser(description='InGen local control room')
    p.add_argument('--demo',action='store_true',help='Disposable 1985 world')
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
    if args.demo:
        if args.db or args.world_id:
            p.error('Choose demo OR existing world')
        store=WorldStore(':memory:')
        wid=create_scenario(store,'UI demo')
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
    server=HTTPServer(('127.0.0.1',args.port),make_handler(gateway,parser,memory))
    print('JP Control Room: http://127.0.0.1:'+str(args.port),flush=True)
    print('Gemini chat: '+('ENABLED (messages sent only on click)'
         if parser else 'DISABLED (UI preview)'),flush=True)
    print('Read-only game actions; Ctrl+C to exit.',flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        store.close()


if __name__=='__main__':
    main()
