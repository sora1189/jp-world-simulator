"""Phase 09 read-only dashboard. Bound to localhost, no AI or write API."""
import argparse
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
from urllib.parse import urlsplit
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.ui_dashboard import overview,page_html

def make_handler(gateway):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path=urlsplit(self.path).path
            if path=='/':
                body=page_html().encode('utf-8')
                mime='text/html; charset=utf-8'
            elif path=='/api/overview':
                try:
                    body=json.dumps(overview(gateway),ensure_ascii=False).encode('utf-8')
                except (ValueError,KeyError):
                    self.send_error(403,'Not accessible')
                    return
                mime='application/json; charset=utf-8'
            else:
                self.send_error(404,'Not found')
                return
            self.send_response(200)
            self.send_header('Content-Type',mime)
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; object-src 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(body)
        def do_POST(self): self.send_error(405,'Read-only')
        def do_PUT(self): self.send_error(405,'Read-only')
        def do_DELETE(self): self.send_error(405,'Read-only')
    return Handler

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--demo',action='store_true',help='Disposable in-memory 1985 scenario')
    p.add_argument('--db',help='Existing SQLite world database')
    p.add_argument('--world-id',help='Existing world ID')
    p.add_argument('--port',type=int,default=8765)
    args=p.parse_args()
    if not 1<=args.port<=65535:p.error('port must be 1..65535')
    if args.demo:
        if args.db or args.world_id:p.error('Choose demo OR existing world')
        store=WorldStore(':memory:')
        wid=create_scenario(store,'UI demo')
    else:
        if not args.db or not args.world_id or not Path(args.db).is_file():
            p.error('Provide existing --db and --world-id')
        store=WorldStore(args.db)
        wid=args.world_id
        if store.get_world(wid) is None:p.error('World not found')
    gateway=CommandGateway(store,wid)
    gateway.context()
    server=HTTPServer(('127.0.0.1',args.port),make_handler(gateway))
    print('JP Dashboard: http://127.0.0.1:'+str(args.port),flush=True)
    print('Read-only schematic preview; Ctrl+C to exit.',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close();store.close()

if __name__=='__main__':
    main()
