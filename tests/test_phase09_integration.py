"""Phase 09-04: real local HTTP flow, authorization, persistence and isolation.

A disposable subprocess starts --demo with Gemini disabled. Every test calls
loopback only and the remaining file-based tests use TemporaryDirectory.
No user save, internet service, or AI API is accessed.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import date, timedelta
from pathlib import Path
from urllib import error, request

from jp_core.commands import CommandGateway
from jp_core.dinosaur_biology import initial_state
from jp_core.reproduction import founder
from jp_core.scenario import create_scenario
from jp_core.memory import MemoryStore
from jp_core.ui_contacts import directory, chat, recent_history
from jp_core.ui_dashboard import overview
from jp_core.ui_executive_orders import cancel, confirm, draft
from jp_core.ui_nublar_map import nublar_reference_map
from jp_core.world import WorldStore

ROOT = Path(__file__).resolve().parents[1]


class BrowserIntegrationTests(unittest.TestCase):
    """Production HTTP handler exercised through actual local TCP requests."""

    @classmethod
    def setUpClass(cls):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            cls.port = sock.getsockname()[1]
        cls.base = 'http://127.0.0.1:' + str(cls.port)
        cls.client = request.build_opener(request.ProxyHandler({}))
        cls.process = subprocess.Popen(
            [sys.executable, '-X', 'utf8', '-u', str(ROOT / 'run_dashboard.py'),
             '--demo', '--port', str(cls.port)],
            cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL)
        try:
            for attempt in range(100):
                if cls.process.poll() is not None:
                    raise RuntimeError('Dashboard process stopped at startup')
                try:
                    with cls.client.open(cls.base + '/api/overview', timeout=.3) as r:
                        if r.status == 200:
                            return
                except (error.URLError, TimeoutError, OSError):
                    time.sleep(.07)
            raise RuntimeError('Dashboard failed to start on loopback')
        except BaseException:
            cls.process.terminate()
            cls.process.wait(timeout=5)
            raise

    @classmethod
    def tearDownClass(cls):
        cls.process.terminate()
        try:
            cls.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.process.kill()
            cls.process.wait(timeout=5)

    def http(self, path, body=None, headers=None, method=None):
        hdr = dict(headers or {})
        payload = None
        if body is not None:
            payload = json.dumps(body, ensure_ascii=False).encode('utf-8')
            hdr.setdefault('Content-Type', 'application/json')
            hdr.setdefault('X-JP-Chat', '1')
        req = request.Request(
            self.base + path, data=payload, headers=hdr,
            method=method or ('POST' if body is not None else 'GET'))
        try:
            with self.client.open(req, timeout=5) as response:
                return response.status, response.read(), response.headers
        except error.HTTPError as response:
            return response.code, response.read(), response.headers

    def json(self, path, body=None, headers=None, method=None):
        status, raw, hdr = self.http(path, body, headers, method)
        return status, json.loads(raw.decode('utf-8'))

    def test_home_renders_control_room(self):
        status, body, headers = self.http('/')
        self.assertEqual(status, 200)
        self.assertIn(b'CENTRAL CONTROL ROOM', body)
        self.assertIn('no-store', headers['Cache-Control'])

    def test_legacy_dashboard_is_retained(self):
        status, body, _ = self.http('/legacy-dashboard')
        self.assertEqual(status, 200)
        self.assertIn(b'OPERATIONS CONSOLE', body)

    def test_contacts_explicitly_non_gemini(self):
        status, data = self.json('/api/contacts')
        self.assertEqual(status, 200)
        self.assertFalse(data['gemini_enabled'])
        self.assertTrue(data['desk']['contactable'])

    def test_candidate_not_an_imaginary_manager(self):
        status, data = self.json('/api/contacts')
        self.assertEqual(status, 200)
        self.assertFalse(any(d['contactable'] for d in data['departments']))
        self.assertIn('wu', [p['speaker_id'] for p in data['candidates']])

    def test_advisor_history_reads(self):
        status, data = self.json('/api/history?speaker_id=advisor')
        self.assertEqual(status, 200)
        self.assertEqual(data['messages'], [])

    def test_candidate_history_denied(self):
        status, _ = self.json('/api/history?speaker_id=wu')
        self.assertEqual(status, 400)

    def test_nublar_reference_map_is_read_only(self):
        status, data = self.json('/api/nublar-map')
        self.assertEqual(status, 200)
        self.assertEqual(len(data['areas']), 16)
        self.assertFalse(data['gps_coordinates'])
        self.assertFalse(data['site_b_map_available'])

    def test_nublar_map_no_unknown_dinosaurs(self):
        status, data = self.json('/api/nublar-map')
        self.assertEqual(status, 200)
        self.assertNotIn('dinosaurs', data)
        self.assertTrue(all(not f['position_verified']
                            for f in data['game_facilities']))

    def test_sorna_exists_only_as_report_target(self):
        status, data = self.json('/api/contacts')
        self.assertEqual(status, 200)
        self.assertEqual(data['site_b']['mode'], 'remote_reports_only')
        self.assertFalse(data['site_b']['map_available'])
        self.assertFalse(data['site_b']['contactable'])

    def test_gemini_not_called_in_demo(self):
        status, data = self.json('/api/chat', {'speaker_id': 'advisor', 'message': 'こんにちは'})
        self.assertEqual(status, 503)
        self.assertIn('Gemini', data['error'])

    def test_unauthorized_origin_cannot_propose(self):
        before = self.json('/api/overview')[1]['date']
        status, _ = self.json('/api/orders/propose', {'instruction': '1日進めて'},
                              {'Origin': 'https://example.invalid'})
        self.assertEqual(status, 403)
        self.assertEqual(before, self.json('/api/overview')[1]['date'])

    def test_cross_site_host_is_denied(self):
        status, _ = self.json('/api/contacts', headers={'Host': 'somewhere.invalid'})
        self.assertEqual(status, 403)

    def test_missing_custom_header_rejected(self):
        status, _ = self.json('/api/orders/propose', {'instruction':'1日進めて'},
                              {'X-JP-Chat':'wrong'})
        self.assertEqual(status, 403)

    def test_invalid_json_rejected(self):
        req = request.Request(self.base + '/api/orders/propose', data=b'{invalid',
                              headers={'Content-Type':'application/json',
                                       'X-JP-Chat':'1'}, method='POST')
        with self.assertRaises(error.HTTPError) as caught:
            self.client.open(req, timeout=5)
        self.assertEqual(caught.exception.code, 400)

    def test_preview_does_not_advance(self):
        before = self.json('/api/overview')[1]['date']
        status, data = self.json('/api/orders/propose', {'instruction': '1日進めて'})
        self.assertEqual(status, 200)
        self.assertEqual(data['proposal']['status'], 'approval_required')
        self.assertEqual(before, self.json('/api/overview')[1]['date'])
        token = data['proposal']['token']
        status, result = self.json('/api/orders/reject', {'token': token})
        self.assertEqual(status, 200)
        self.assertFalse(result['action_executed'])

    def test_approved_action_updates_overview(self):
        before = self.json('/api/overview')[1]['date']
        status, data = self.json('/api/orders/propose', {'instruction': '1日進めて'})
        self.assertEqual(status, 200)
        status, result = self.json('/api/orders/confirm',
                                   {'token': data['proposal']['token']})
        self.assertEqual(status, 200)
        self.assertEqual(result['status'], 'executed')
        after = self.json('/api/overview')[1]['date']
        expected = (date.fromisoformat(before) + timedelta(days=1)).isoformat()
        self.assertEqual(after, expected)

    def test_duplicate_approval_rejected_by_real_http(self):
        status, data = self.json('/api/orders/propose', {'instruction':'1日進めて'})
        self.assertEqual(status, 200)
        token=data['proposal']['token']
        status, _=self.json('/api/orders/confirm', {'token':token})
        self.assertEqual(status, 200)
        before=self.json('/api/overview')[1]['date']
        status, _=self.json('/api/orders/confirm', {'token':token})
        self.assertEqual(status, 400)
        self.assertEqual(before,self.json('/api/overview')[1]['date'])

    def test_invalid_confirm_token_rejected(self):
        status, _=self.json('/api/orders/confirm', {'token':'wrong'})
        self.assertEqual(status, 400)

    def test_unsupported_order_does_not_change_world(self):
        before=self.json('/api/overview')[1]['date']
        status, data=self.json('/api/orders/propose', {'instruction':'映画を撮影して'})
        self.assertEqual(status, 200)
        self.assertEqual(data['proposal']['status'],'unsupported')
        self.assertEqual(before,self.json('/api/overview')[1]['date'])

    def test_no_other_post_routes(self):
        status, _=self.json('/api/secret-action', {'instruction':'1日進めて'})
        self.assertEqual(status, 405)

    def test_put_and_delete_are_disabled(self):
        self.assertEqual(self.http('/api/orders/propose', method='PUT')[0],405)
        self.assertEqual(self.http('/api/orders/propose', method='DELETE')[0],405)


class SaveAndIsolationIntegrationTests(unittest.TestCase):
    """File-backed worlds survive restart; tokens remain session-only."""

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name) / 'test_world.db'
        self.store=WorldStore(self.path)
        self.addCleanup(self._close)
        self.world=create_scenario(self.store,'integration-a')
        self.other=create_scenario(self.store,'integration-b')
        self.g=CommandGateway(self.store,self.world)
        self.other_g=CommandGateway(self.store,self.other)

    def _close(self):
        if self.store is not None:
            self.store.close()
            self.store=None

    def reopen(self):
        self._close()
        self.store=WorldStore(self.path)
        self.g=CommandGateway(self.store,self.world)
        self.other_g=CommandGateway(self.store,self.other)

    def test_approved_advance_persists_after_restart(self):
        token=draft(self.g,'1日進めて')['proposal']['token']
        confirm(self.g,token)
        self.reopen()
        self.assertEqual(self.g.context()['date'],'1985-01-02')
        self.assertEqual(self.other_g.context()['date'],'1985-01-01')

    def test_approval_token_expires_on_restart(self):
        token=draft(self.g,'1日進めて')['proposal']['token']
        self.reopen()
        with self.assertRaises(ValueError):
            confirm(self.g,token)
        self.assertEqual(self.g.context()['date'],'1985-01-01')

    def test_purchase_persists_with_cash_ledger(self):
        initial=self.g.context()['cash_cents']
        token=draft(self.g,'研究用資材を2個購入して')['proposal']['token']
        result=confirm(self.g,token)
        self.assertEqual(result['status'],'executed')
        self.reopen()
        self.assertEqual(self.g.context()['inventory']['lab_supplies'],2)
        self.assertEqual(self.g.context()['cash_cents'],initial-20000)
        self.assertEqual(self.other_g.context()['cash_cents'],initial)
        self.assertEqual(self.other_g.context()['inventory'].get('lab_supplies',0),0)
        self.assertTrue(any(e['event_type']=='cash_transaction'
                            for e in self.store.get_events(self.world)))

    def test_cancelling_draft_never_changes_save(self):
        original=self.g.fingerprint()
        token=draft(self.g,'1日進めて')['proposal']['token']
        cancel(self.g,token)
        self.reopen()
        self.assertEqual(self.g.fingerprint(),original)

    def test_hidden_dinosaur_not_disclosed_across_screen_projections(self):
        s=initial_state(self.g.context()['date'])
        s.update(founder('secret-001'))
        s.update(site_id='nublar',alive=True,discovered=False)
        self.store.add_entity(self.world,'secret-001','dinosaur','Secret',
                              definition={'species_id':'velociraptor'},state=s)
        public=json.dumps(overview(self.g),ensure_ascii=False)
        self.assertNotIn('secret-001',public)
        self.assertNotIn('secret-001',json.dumps(nublar_reference_map(self.g),
                                              ensure_ascii=False))
        self.assertNotIn('secret-001',json.dumps(directory(self.g),
                                              ensure_ascii=False))
        self.assertNotIn('secret-001',json.dumps(overview(self.other_g),
                                              ensure_ascii=False))

    def test_offline_stub_chat_persists_without_api(self):
        class StubDialogue:
            last_model='offline-integration-stub'
            def generate(self, question, context, system, validator):
                return json.dumps({'reply':'保存された模擬返信です。'}, ensure_ascii=False)
        memory=MemoryStore(self.store)
        before=self.g.fingerprint()
        output=chat(self.g,StubDialogue(),'advisor','この世界の状態を確認',memory)
        self.assertIn('模擬返信',output['reply'])
        self.assertEqual(before,self.g.fingerprint())
        self.reopen()
        history=recent_history(self.g,'advisor')['messages']
        self.assertEqual(len(history),2)
        self.assertEqual(history[0]['text'],'この世界の状態を確認')
        self.assertIn('模擬返信',history[1]['text'])
        self.assertEqual(recent_history(self.other_g,'advisor')['messages'],[])

    def test_game_facility_changes_do_not_create_false_map_positions(self):
        self.assertFalse(any(f['position_verified'] for f in
                             nublar_reference_map(self.g)['game_facilities']))
        token=draft(self.g,'1日進めて')['proposal']['token']
        confirm(self.g,token)
        self.assertFalse(any(f['position_verified'] for f in
                             nublar_reference_map(self.g)['game_facilities']))

    def test_initial_research_flow_is_real_and_persistent(self):
        original_cash=self.g.context()['cash_cents']
        for instruction in ('研究用資材を3個購入して',
                            '標本調査を開始して',
                            '1日進めて'):
            proposal=draft(self.g,instruction)['proposal']
            self.assertEqual(proposal['status'],'approval_required')
            confirm(self.g,proposal['token'])
        self.reopen()
        _,entities=self.g.m.snapshot()
        research=entities['research_specimen']['state']
        self.assertEqual(research['status'],'running')
        self.assertGreater(research['progress'],0)
        self.assertEqual(self.g.context()['date'],'1985-01-02')
        self.assertEqual(self.g.context()['inventory']['lab_supplies'],1)
        self.assertLess(self.g.context()['cash_cents'],original_cash)
        self.assertEqual(self.other_g.context()['date'],'1985-01-01')
        event_types={ev['event_type'] for ev in self.store.get_events(self.world)}
        self.assertIn('project_started',event_types)
        self.assertIn('daily_accounting',event_types)

    def test_appointing_staff_changes_current_ai_contacts(self):
        self.g.m.hire('wu',0,'ui-integration-employment')
        before=next(x for x in directory(self.g)['departments']
                    if x['department_id']=='dept_research')
        self.assertFalse(before['contactable'])
        proposal=draft(self.g,'ヘンリー・ウーを研究責任者に任命して')['proposal']
        self.assertEqual(proposal['status'],'approval_required')
        confirm(self.g,proposal['token'])
        self.reopen()
        after=next(x for x in directory(self.g)['departments']
                   if x['department_id']=='dept_research')
        self.assertTrue(after['contactable'])
        self.assertEqual(after['speaker_id'],'wu')
        self.assertFalse(any(x['contactable'] for x in
                             directory(self.other_g)['departments']))

    def test_world_authority_is_scoped(self):
        token=draft(self.g,'1日進めて')['proposal']['token']
        with self.assertRaises(ValueError):
            confirm(self.other_g,token)
        self.assertEqual(self.other_g.context()['date'],'1985-01-01')


if __name__ == '__main__':
    unittest.main()
