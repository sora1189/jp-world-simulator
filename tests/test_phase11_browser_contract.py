"""Phase 11-02: browser HTML and real local HTTP user-journey contracts.

Tests verify the served UI structure and HTTP interactions. They do NOT
simulate a real user's mouse/keyboard or visual rendering in Chrome/Edge.
Those require the separate manual Windows checklist.
"""
import json
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing
from html.parser import HTMLParser
from pathlib import Path
from urllib import error,request

from jp_core.ui_control_room import page_html
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario

ROOT=Path(__file__).resolve().parents[1]


class DocumentStructure(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids={}
        self.elements=[]
        self.external_scripts=[]
    def handle_starttag(self,tag,attributes):
        attrs=dict(attributes)
        self.elements.append((tag,attrs))
        if attrs.get('id'):
            self.ids.setdefault(attrs['id'],[]).append((tag,attrs))
        if tag=='script' and attrs.get('src'):
            self.external_scripts.append(attrs['src'])


class BrowserDocumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html=page_html()
        cls.doc=DocumentStructure()
        cls.doc.feed(cls.html)

    def first(self,identifier):
        self.assertIn(identifier,self.doc.ids)
        self.assertEqual(len(self.doc.ids[identifier]),1)
        return self.doc.ids[identifier][0]

    def test_all_element_ids_are_unique(self):
        self.assertFalse([key for key,val in self.doc.ids.items() if len(val)>1])

    def test_language_is_japanese(self):
        self.assertIn(('html',{'lang':'ja'}),self.doc.elements)

    def test_view_switch_is_keyboard_accessible(self):
        for button in ('view-chat','view-map'):
            tag,attrs=self.first(button)
            self.assertEqual(tag,'button')
            self.assertEqual(attrs.get('type'),'button')
            self.assertIn(attrs.get('aria-pressed'),('true','false'))
            self.assertIn(attrs.get('aria-controls'),('messages','map-panel'))

    def test_chat_input_has_accessible_name(self):
        tag,attrs=self.first('chat-message')
        self.assertEqual(tag,'textarea')
        self.assertTrue(attrs.get('aria-label'))

    def test_order_input_has_accessible_name(self):
        tag,attrs=self.first('order-input')
        self.assertEqual(tag,'input')
        self.assertTrue(attrs.get('aria-label'))

    def test_order_confirmation_starts_hidden(self):
        for name in ('order-approve','order-reject'):
            tag,attrs=self.first(name)
            self.assertEqual(tag,'button')
            self.assertIn('hidden',attrs)

    def test_restore_confirmation_starts_hidden(self):
        for name in ('transfer-confirm','transfer-reject'):
            tag,attrs=self.first(name)
            self.assertEqual(tag,'button')
            self.assertIn('hidden',attrs)

    def test_backup_and_restore_are_disabled_initially(self):
        for name in ('backup-create','restore-preview','branch-preview','restore-picker'):
            _,attrs=self.first(name)
            self.assertIn('disabled',attrs)

    def test_order_preview_announces_changes(self):
        _,attrs=self.first('order-preview')
        self.assertEqual(attrs.get('role'),'status')
        self.assertEqual(attrs.get('aria-live'),'polite')

    def test_qa_results_have_status_region(self):
        _,attrs=self.first('qa-status')
        self.assertEqual(attrs.get('id'),'qa-status')

    def test_map_has_accessible_svg_name(self):
        tag,attrs=self.first('map-svg')
        self.assertEqual(tag,'svg')
        self.assertTrue(attrs.get('aria-label'))
        self.assertEqual(attrs.get('role'),'img')

    def test_map_keys_include_enter_and_space(self):
        self.assertIn("e.key==='Enter'||e.key===' '",self.html)
        self.assertIn('e.preventDefault();label();',self.html)

    def test_focus_indicator_defined_for_keyboard(self):
        self.assertIn(':focus-visible',self.html)
        self.assertIn('outline:',self.html)

    def test_map_is_hidden_before_opening(self):
        _,attrs=self.first('map-panel')
        self.assertIn('hidden',attrs)

    def test_world_select_is_labelled(self):
        _,attrs=self.first('world-select')
        self.assertTrue(attrs.get('aria-label'))

    def test_no_external_javascript_dependencies(self):
        self.assertEqual(self.doc.external_scripts,[])

    def test_incoming_messages_are_not_inner_html(self):
        self.assertIn('n.textContent=String(text)',self.html)
        self.assertNotIn('.innerHTML=',self.html)

    def test_accessibility_does_not_claim_opening(self):
        self.assertIn('開園未承認',self.html)
        self.assertIn('一般公開の準備が完了したわけではありません',self.html)

    def test_change_of_backup_discards_old_preview(self):
        self.assertIn("id('restore-picker').addEventListener('change'",self.html)
        self.assertIn('候補をもう一度検査してください',self.html)

    def test_world_switch_invalidates_pending_previews(self):
        self.assertIn("selectedOrder=null;",self.html)
        self.assertIn("clearTransfer('世界の切替",self.html)

    def test_mobile_layout_breakpoint(self):
        self.assertIn('@media(max-width:630px)',self.html)
        self.assertIn('@media(max-width:960px)',self.html)

    def test_local_demo_warns_gemini_not_configured(self):
        self.assertIn('Geminiを明示的に設定した場合だけ',self.html)


class BrowserJourneyHttpTests(unittest.TestCase):
    """Runs actual code via localhost on a disposable file-backed save."""
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='jp11-02-ui-')
        cls.path=Path(cls.temp.name)/'ui.db'
        store=WorldStore(cls.path)
        try:
            cls.world=create_scenario(store,'User journey')
        finally:
            store.close()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            cls.port=sock.getsockname()[1]
        cls.base='http://127.0.0.1:'+str(cls.port)
        cls.client=request.build_opener(request.ProxyHandler({}))
        cls.proc=subprocess.Popen(
            [sys.executable,'-X','utf8','-u',str(ROOT/'run_dashboard.py'),
             '--db',str(cls.path),'--world-id',cls.world,'--port',str(cls.port)],
            cwd=str(ROOT),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if cls.proc.poll() is not None:
                    raise RuntimeError('Temporary browser QA server stopped')
                try:
                    with cls.client.open(cls.base+'/api/overview',timeout=.4) as response:
                        if response.status==200:return
                except (error.URLError,TimeoutError,OSError):
                    time.sleep(.07)
            raise RuntimeError('Temporary browser QA server not ready')
        except BaseException:
            cls.proc.terminate()
            cls.proc.wait(timeout=5)
            cls.temp.cleanup()
            raise

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.proc.kill()
            cls.proc.wait(timeout=5)
        cls.temp.cleanup()

    def call(self,path,body=None,headers=None,method=None):
        hdr=dict(headers or {})
        payload=None
        if body is not None:
            hdr.setdefault('Content-Type','application/json')
            hdr.setdefault('X-JP-Chat','1')
            payload=json.dumps(body,ensure_ascii=False).encode('utf-8')
        req=request.Request(self.base+path,data=payload,headers=hdr,
                            method=method or ('POST' if body is not None else 'GET'))
        try:
            with self.client.open(req,timeout=6) as response:
                return response.status,response.read(),response.headers
        except error.HTTPError as response:
            # Explicitly close the urllib response on Python 3.14/Windows.
            # Without this, a successful HTTP rejection may emit ResourceWarning.
            try:
                return response.code,response.read(),response.headers
            finally:
                response.close()

    def json(self,path,body=None,headers=None,method=None):
        status,raw,hdr=self.call(path,body,headers,method)
        return status,json.loads(raw.decode('utf-8'))

    def test_served_page_has_security_headers(self):
        status,body,headers=self.call('/')
        self.assertEqual(status,200)
        self.assertIn('nosniff',headers.get('X-Content-Type-Options',''))
        self.assertIn("default-src 'self'",headers.get('Content-Security-Policy',''))
        self.assertIn('no-store',headers.get('Cache-Control',''))
        self.assertIn(b'WORLD / SAVE',body)

    def test_first_load_has_authoritative_status(self):
        status,data=self.json('/api/overview')
        self.assertEqual(status,200)
        self.assertEqual(data['company'],'InGen')
        self.assertFalse(data['opening_authorized'])

    def test_first_load_has_contact_and_history(self):
        self.assertEqual(self.json('/api/contacts')[0],200)
        status,hist=self.json('/api/history?speaker_id=advisor')
        self.assertEqual(status,200)
        self.assertEqual(hist['speaker_id'],'advisor')

    def test_reference_map_uses_16_uncertified_points(self):
        status,data=self.json('/api/nublar-map')
        self.assertEqual(status,200)
        self.assertEqual(len(data['areas']),16)
        self.assertFalse(data['gps_coordinates'])
        self.assertFalse(data['site_b_map_available'])

    def test_readonly_qa_is_not_release_authorization(self):
        status,result=self.json('/api/qa/diagnostics')
        self.assertEqual(status,200)
        self.assertEqual(result['diagnostic_status'],'pass')
        self.assertFalse(result['public_release_ready'])

    def test_order_preview_then_reject_never_advances(self):
        original=self.json('/api/overview')[1]['date']
        status,result=self.json('/api/orders/propose',{'instruction':'1日進めて'})
        self.assertEqual(status,200)
        token=result['proposal']['token']
        self.assertEqual(self.json('/api/overview')[1]['date'],original)
        status,result=self.json('/api/orders/reject',{'token':token})
        self.assertEqual(status,200)
        self.assertFalse(result['action_executed'])
        self.assertEqual(self.json('/api/overview')[1]['date'],original)

    def test_order_confirm_advances_exactly_one_day(self):
        original=self.json('/api/overview')[1]['date']
        status,candidate=self.json('/api/orders/propose',{'instruction':'1日進めて'})
        self.assertEqual(status,200)
        status,approved=self.json('/api/orders/confirm',
                                   {'token':candidate['proposal']['token']})
        self.assertEqual(status,200)
        self.assertEqual(approved['status'],'executed')
        self.assertEqual((__import__('datetime').date.fromisoformat(original)+
                          __import__('datetime').timedelta(days=1)).isoformat(),
                          self.json('/api/overview')[1]['date'])

    def test_backup_and_restore_journey_creates_independent_file(self):
        before=self.json('/api/overview')[1]['date']
        status,created=self.json('/api/backups/create',{})
        self.assertEqual(status,200)
        self.assertEqual(created['status'],'created')
        status,preview=self.json('/api/saves/restore/preview',
                                  {'filename':created['backup']['filename']})
        self.assertEqual(status,200)
        self.assertEqual(preview['status'],'confirmation_required')
        status,done=self.json('/api/saves/transfer/confirm',
                              {'token':preview['token']})
        self.assertEqual(status,200)
        output=self.path.parent/done['relative_path']
        self.assertTrue(output.is_file())
        with closing(sqlite3.connect(output)) as connection:
            self.assertEqual(connection.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        self.assertEqual(self.json('/api/overview')[1]['date'],before)

    def test_branch_journey_creates_one_world_without_switch(self):
        status,p=self.json('/api/saves/clone/preview',{})
        self.assertEqual(status,200)
        status,done=self.json('/api/saves/transfer/confirm',{'token':p['token']})
        self.assertEqual(status,200)
        file=self.path.parent/done['relative_path']
        with closing(sqlite3.connect(file)) as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM worlds').fetchone()[0],1)
        self.assertEqual(self.json('/api/worlds')[1]['selected_world_id'],self.world)

    def test_unsupported_external_chat_returns_service_unavailable(self):
        status,data=self.json('/api/chat',{'speaker_id':'advisor','message':'質問'})
        self.assertEqual(status,503)
        self.assertIn('Gemini',data['error'])

    def test_wrong_host_rejected(self):
        self.assertEqual(self.json('/api/overview',headers={'Host':'other.invalid'})[0],403)

    def test_wrong_origin_rejected_before_action(self):
        # The server rejects foreign Origin before reading a POST body.
        # Windows can reset a connection closed with unread request bytes
        # (WinError 10053), obscuring the intended HTTP 403 assertion.
        # Use a genuine POST with a zero-length body to isolate the Origin
        # rule; test_phase11_stability separately covers JSON-body rejection.
        before=self.json('/api/backups')[1]['backups']
        status,raw,headers=self.call(
            '/api/backups/create',method='POST',
            headers={'Origin':'https://other.invalid',
                     'Content-Type':'application/json','X-JP-Chat':'1'})
        self.assertEqual(status,403)
        self.assertIn('application/json',headers.get('Content-Type',''))
        self.assertIn('Same-origin',json.loads(raw.decode('utf-8'))['error'])
        self.assertEqual(self.json('/api/backups')[1]['backups'],before)
        self.assertIsNone(self.proc.poll())

    def test_unknown_action_route_disabled(self):
        status,_=self.json('/api/saves/restore/inplace',
                           {'filename':'any'})
        self.assertEqual(status,405)

    def test_no_public_mutations_via_get(self):
        for path in ('/api/orders/confirm','/api/backups/create',
                     '/api/saves/transfer/confirm'):
            with self.subTest(path=path):
                self.assertEqual(self.call(path)[0],404)
