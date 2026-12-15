"""Reference UI v0.2 is an opt-in alternate skin, not a fake game engine.

The real JSON API remains authoritative; live HTTP tests use a disposable
in-memory demo. No browser automation, Gemini tokens or production saves.
"""
import socket
import subprocess
import sys
import time
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib import error,request

from jp_core.ui_control_room import page_html as original_html
from jp_core.ui_v02_reference import page_html as reference_html

ROOT=Path(__file__).resolve().parents[1]


class HtmlIds(HTMLParser):
    def __init__(self):
        super().__init__()
        self.all_ids=[]
        self.tags=[]
    def handle_starttag(self,tag,attrs):
        values=dict(attrs)
        self.tags.append((tag,values))
        if 'id' in values:self.all_ids.append(values['id'])


class ReferenceUiDocumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html=reference_html()
        cls.dom=HtmlIds()
        cls.dom.feed(cls.html)

    def test_is_japanese_document(self):
        self.assertIn('<html lang="ja">',self.html)

    def test_all_ids_are_unique(self):
        self.assertEqual(len(self.dom.all_ids),len(set(self.dom.all_ids)))

    def test_three_column_layout_is_explicit(self):
        self.assertIn('grid-template-columns:minmax(270px,32fr)',self.html)
        self.assertIn('minmax(330px,42fr)',self.html)
        self.assertIn('minmax(260px,26fr)',self.html)

    def test_left_reference_map_exists(self):
        self.assertIn('id="v-map"',self.html)
        self.assertIn('id="v-mapwrap"',self.html)

    def test_map_pan_and_zoom_controls(self):
        for name in ('v-zoom-in','v-zoom-out','v-zoom-reset'):
            self.assertIn('id="'+name+'"',self.html)
        self.assertIn('setPointerCapture',self.html)

    def test_map_reference_is_distinct_from_actual_facility(self):
        self.assertIn('未建設・フェンス安全未確認',self.html)
        self.assertIn('実施設の位置ではありません',self.html)

    def test_reference_pins_start_opt_in(self):
        self.assertIn('id="v-show-reference"',self.html)
        self.assertIn('let mapData=null,showCandidates=false',self.html)

    def test_center_has_five_reference_tabs(self):
        for tab in ('story','overview','research','events','history'):
            self.assertIn('data-tab="'+tab+'"',self.html)

    def test_footer_preserves_worldline_entry(self):
        self.assertIn('id="v-footer-world"',self.html)
        self.assertIn('id="v-save-drawer"',self.html)

    def test_right_column_has_real_contacts_view(self):
        self.assertIn('id="v-people"',self.html)
        self.assertIn("api('/api/contacts')",self.html)
        self.assertIn('v-chat-back',self.html)

    def test_chat_never_enabled_without_gemini(self):
        self.assertIn("gemini=!!c.gemini_enabled",self.html)
        self.assertIn("V('v-chat-input').disabled=!gemini",self.html)

    def test_has_no_fictitious_economy_loop(self):
        self.assertNotIn('day*3000',self.html)
        self.assertNotIn('10000000-day',self.html)
        self.assertIn("api('/api/overview')",self.html)

    def test_quick_day_buttons_generate_proposal_not_execution(self):
        self.assertIn("V('v-order-form').requestSubmit()",self.html)
        self.assertIn("post('/api/orders/propose'",self.html)
        self.assertIn("post('/api/orders/confirm'",self.html)
        self.assertIn("window.confirm('この指示を実行して世界データを変更しますか？')",self.html)

    def test_command_rejection_available(self):
        self.assertIn("post('/api/orders/reject'",self.html)
        self.assertIn('id="v-order-reject" hidden',self.html)

    def test_backup_and_branch_use_existing_safe_endpoints(self):
        for uri in ('/api/backups/create','/api/saves/restore/preview',
                    '/api/saves/clone/preview','/api/saves/transfer/confirm',
                    '/api/saves/transfer/reject'):
            self.assertIn(uri,self.html)

    def test_saved_world_switch_is_explicit_and_resets_unapproved_operations(self):
        self.assertIn("post('/api/worlds/select'",self.html)
        self.assertIn('resetApproval();clearTransfer(',self.html)

    def test_untrusted_api_strings_are_added_as_text(self):
        self.assertIn('n.textContent=String(value)',self.html)
        self.assertNotIn('.innerHTML',self.html)
        self.assertNotIn('eval(',self.html)

    def test_no_external_javascript_libraries(self):
        self.assertNotIn('<script src=',self.html)
        self.assertNotIn('https://',self.html)

    def test_disposable_local_preview_not_public_claim(self):
        self.assertIn('開園未承認',self.html)
        self.assertIn('未開通',self.html)
        self.assertIn('実施設ではない',self.html)

    def test_accessible_focus_state(self):
        self.assertIn(':focus-visible',self.html)
        self.assertIn('aria-live="polite"',self.html)

    def test_original_ui_kept_separate(self):
        self.assertIn('INGEN / OPERATIONS CONSOLE',original_html())
        self.assertNotEqual(original_html(),self.html)



class ReferenceUiNarrationContractTests(unittest.TestCase):
    """UI prose is display-only; backend values remain authoritative."""
    @classmethod
    def setUpClass(cls):
        cls.html=reference_html()

    def test_execution_result_is_in_natural_language(self):
        self.assertIn("function narrateOrder(data,before,after)",self.html)
        self.assertIn("経営補佐より、",self.html)
        self.assertIn("日分の時間が経過しました",self.html)

    def test_result_is_not_directly_dumped_in_story(self):
        self.assertNotIn("recordAction('承認して実行',JSON.stringify(response))",self.html)
        self.assertIn("recordAction(response.action==='advance'?'経営補佐 — 日次報告'",self.html)

    def test_story_is_built_after_authoritative_refresh(self):
        self.assertIn("const token=currentToken,before=overviewData",self.html)
        self.assertIn("await refreshAll();",self.html)
        self.assertIn("narrateOrder(response,before,overviewData)",self.html)

    def test_current_report_is_visible_in_story_feed(self):
        self.assertIn("changeTab('story');",self.html)
        self.assertIn("V('v-feed').scrollTop=V('v-feed').scrollHeight;",self.html)

    def test_report_mentions_financial_change_without_fake_costs(self):
        self.assertIn("const delta=after.cash_cents-before.cash_cents",self.html)
        self.assertIn("直前から",self.html)
        self.assertNotIn("day*3000",self.html)

    def test_stopped_advance_is_reported_without_claiming_completion(self):
        self.assertIn("insufficient_resources:",self.html)
        self.assertIn("insufficient_funds:",self.html)
        self.assertIn("project_completed:",self.html)
        self.assertIn("処理できたのは",self.html)

    def test_japanese_game_date_used_in_narrative(self):
        self.assertIn("function japaneseDate(value)",self.html)
        self.assertIn("japaneseDate(after?.date||result.date||r.current_date)",self.html)

    def test_raw_json_is_optional_collapsed_diagnostic(self):
        self.assertIn('id="v-order-raw" hidden',self.html)
        self.assertIn("details.open=false;",self.html)
        self.assertIn("V('v-order-json').textContent=JSON.stringify(data,null,2)",self.html)
        self.assertNotIn("V('v-order-text').textContent=JSON.stringify(data,null,2)",self.html)


class ReferenceUiHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            cls.port=sock.getsockname()[1]
        cls.base='http://127.0.0.1:'+str(cls.port)
        cls.client=request.build_opener(request.ProxyHandler({}))
        cls.proc=subprocess.Popen(
            [sys.executable,'-X','utf8','-u',str(ROOT/'run_dashboard.py'),
             '--demo','--port',str(cls.port)],cwd=str(ROOT),
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if cls.proc.poll() is not None:
                    raise RuntimeError('UI reference demo server stopped')
                try:
                    with cls.client.open(cls.base+'/api/overview',timeout=.3) as r:
                        if r.status==200:return
                except (error.URLError,TimeoutError,OSError):
                    time.sleep(.07)
            raise RuntimeError('UI reference demo server did not respond')
        except BaseException:
            cls.proc.terminate()
            cls.proc.wait(timeout=5)
            raise

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:cls.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.proc.kill();cls.proc.wait(timeout=5)

    def open(self,path,headers=None):
        req=request.Request(self.base+path,headers=headers or {})
        try:
            with self.client.open(req,timeout=5) as resp:
                return resp.status,resp.read(),resp.headers
        except error.HTTPError as e:
            return e.code,e.read(),e.headers

    def test_reference_route_returns_html(self):
        status,body,headers=self.open('/ui-v02')
        self.assertEqual(status,200)
        self.assertIn('text/html',headers.get('Content-Type',''))
        self.assertIn('ジュラシック・パーク経営シミュレーター'.encode('utf-8'),body)

    def test_default_route_is_unchanged(self):
        status,body,_=self.open('/')
        self.assertEqual(status,200)
        self.assertIn(b'INGEN / OPERATIONS CONSOLE',body)

    def test_reference_route_is_not_cached(self):
        _,_,headers=self.open('/ui-v02')
        self.assertIn('no-store',headers.get('Cache-Control',''))

    def test_reference_route_rejects_foreign_host(self):
        status,_,_=self.open('/ui-v02',{'Host':'other.invalid'})
        self.assertEqual(status,403)

    def test_reference_route_is_readonly_and_does_not_advance_date(self):
        import json
        before=json.loads(self.open('/api/overview')[1])['date']
        for _ in range(3):
            self.assertEqual(self.open('/ui-v02')[0],200)
        after=json.loads(self.open('/api/overview')[1])['date']
        self.assertEqual(before,after)
