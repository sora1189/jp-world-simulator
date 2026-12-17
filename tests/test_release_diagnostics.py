"""Phase 11-01: read-only internal QA and release gate smoke tests.

All tests use disposable in-memory worlds or a loopback-only demo server.
They do not call Gemini, access a production save, or certify park opening.
"""
import json
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path
from urllib import error,request

from jp_core.commands import CommandGateway
from jp_core.scenario import create_scenario
from jp_core.world import WorldStore,SCHEMA_VERSION
from jp_core.release_diagnostics import RELEASE_GATES,inspect_release_world
from jp_core.ui_control_room import page_html
from jp_core.ui_executive_orders import draft,confirm

ROOT=Path(__file__).resolve().parents[1]


class ReleaseDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.wid=create_scenario(self.store,'release QA demo')
        self.g=CommandGateway(self.store,self.wid)

    def audit(self):
        return inspect_release_world(self.g)

    def test_initial_world_qa_passes(self):
        self.assertEqual(self.audit()['diagnostic_status'],'pass')

    def test_all_structural_checks_pass(self):
        report=self.audit()
        self.assertEqual(report['passed_count'],len(report['checks']))
        self.assertEqual(report['failed_count'],0)
        self.assertEqual(len(report['checks']),11)

    def test_world_id_and_name_are_from_save(self):
        report=self.audit()
        self.assertEqual(report['world_id'],self.wid)
        self.assertEqual(report['world_name'],'release QA demo')

    def test_storage_is_in_memory(self):
        self.assertEqual(self.audit()['storage'],'in_memory')

    def test_game_date_is_authoritative(self):
        self.assertEqual(self.audit()['game_date'],
                         self.store.get_world(self.wid)['current_date'])

    def test_schema_version_grounded(self):
        self.assertEqual(self.audit()['schema_version'],SCHEMA_VERSION)

    def test_diagnostics_do_not_change_world(self):
        changes=self.store.connection.total_changes
        before=self.g.fingerprint()
        report=self.audit()
        self.assertFalse(report['data_modified'])
        self.assertEqual(self.store.connection.total_changes,changes)
        self.assertEqual(self.g.fingerprint(),before)

    def test_diagnostics_make_zero_external_api_calls(self):
        self.assertEqual(self.audit()['api_calls'],0)

    def test_public_release_is_explicitly_not_approved(self):
        report=self.audit()
        self.assertFalse(report['public_release_ready'])
        self.assertFalse(report['manual_validation_complete'])
        self.assertEqual(report['qa_scope'],'internal_offline_diagnostics')

    def test_missing_park_features_are_not_claimed_complete(self):
        gates={g['id']:g['status'] for g in self.audit()['release_gates']}
        self.assertEqual(gates['park_opening'],'not_implemented')
        self.assertEqual(gates['safety_incident_chain'],'not_implemented')

    def test_unverified_gemini_and_browser_are_flagged(self):
        gates={g['id']:g['status'] for g in self.audit()['release_gates']}
        self.assertEqual(gates['gemini_live'],'not_verified')
        self.assertEqual(gates['manual_browser_journey'],'not_verified')
        self.assertEqual(gates['real_save_migration'],'not_verified')

    def test_sorna_remote_and_reference_map_not_certified(self):
        gates={g['id']:g['status'] for g in self.audit()['release_gates']}
        self.assertEqual(gates['isla_sorna_remote'],'not_implemented')
        self.assertEqual(gates['nublar_map_geometry'],'reference_only')

    def test_release_gate_ids_are_unique(self):
        self.assertEqual(len(RELEASE_GATES),len({row[0] for row in RELEASE_GATES}))

    def test_after_approved_time_change_diagnostic_still_passes(self):
        token=draft(self.g,'1日進めて')['proposal']['token']
        confirm(self.g,token)
        self.assertEqual(self.audit()['diagnostic_status'],'pass')
        self.assertEqual(self.audit()['game_date'],'1985-01-02')

    def test_another_world_gets_its_own_report(self):
        second=create_scenario(self.store,'other branch')
        other=CommandGateway(self.store,second)
        token=draft(self.g,'1日進めて')['proposal']['token']
        confirm(self.g,token)
        self.assertEqual(inspect_release_world(other)['game_date'],'1985-01-01')
        self.assertEqual(self.audit()['game_date'],'1985-01-02')
        self.assertEqual(inspect_release_world(other)['world_id'],second)

    def test_foreign_key_violation_fails_qa_without_repair(self):
        conn=self.store.connection
        conn.execute('PRAGMA foreign_keys=OFF')
        try:
            conn.execute("""INSERT INTO events(world_id,game_date,event_type,payload_json)
                VALUES(?,?,?,?)""",('nonexistent-world','1985-01-01','broken','{}'))
            conn.commit()
            changes=conn.total_changes
            report=self.audit()
            self.assertEqual(report['diagnostic_status'],'fail')
            self.assertGreater(report['foreign_key_violation_count'],0)
            self.assertIn('foreign_key_integrity',
                          [x['id'] for x in report['checks'] if not x['passed']])
            self.assertEqual(changes,conn.total_changes)
        finally:
            conn.execute('PRAGMA foreign_keys=ON')

    def test_invalid_executive_denied(self):
        with self.g.m.transaction():
            _,es=self.g.m.snapshot()
            player=es['player']
            player['state']['alive']=False
            self.g.m.save(player)
        with self.assertRaises(ValueError):
            self.audit()

    def test_report_does_not_expose_filesystem_paths(self):
        report=json.dumps(self.audit(),ensure_ascii=False)
        self.assertNotIn('db_path',report)
        self.assertNotIn('source_path',report)
        self.assertNotIn('GEMINI_API_KEY',report)

    def test_ui_has_diagnostics_control(self):
        html=page_html()
        self.assertIn('id="qa-run"',html)
        self.assertIn('id="qa-status"',html)

    def test_ui_diagnostics_are_read_only_get(self):
        html=page_html()
        self.assertIn("getJson('/api/qa/diagnostics')",html)
        self.assertIn('一般公開の準備が完了したわけではありません',html)

    def test_switching_world_clears_prior_qa_status(self):
        self.assertIn('世界を変更したため、再診断が必要です',page_html())


class ReleaseHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            cls.port=sock.getsockname()[1]
        cls.url='http://127.0.0.1:'+str(cls.port)
        cls.client=request.build_opener(request.ProxyHandler({}))
        cls.proc=subprocess.Popen(
            [sys.executable,'-X','utf8','-u',str(ROOT/'run_dashboard.py'),
             '--demo','--port',str(cls.port)],
            cwd=str(ROOT),stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if cls.proc.poll() is not None:
                    raise RuntimeError('QA demo server stopped')
                try:
                    with cls.client.open(cls.url+'/api/overview',timeout=.3) as resp:
                        if resp.status==200:return
                except (error.URLError,TimeoutError,OSError):
                    time.sleep(.07)
            raise RuntimeError('QA demo server unavailable')
        except BaseException:
            cls.proc.terminate()
            cls.proc.wait(timeout=5)
            raise

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.proc.kill()
            cls.proc.wait(timeout=5)

    def ask(self,path,method='GET',headers=None):
        req=request.Request(self.url+path,headers=headers or {},method=method)
        try:
            with self.client.open(req,timeout=5) as resp:
                return resp.status,json.load(resp)
        except error.HTTPError as exc:
            return exc.code,json.load(exc)

    def test_http_qa_passes_in_disposable_demo(self):
        status,report=self.ask('/api/qa/diagnostics')
        self.assertEqual(status,200)
        self.assertEqual(report['diagnostic_status'],'pass')
        self.assertEqual(report['failed_count'],0)

    def test_http_qa_does_not_advance_time(self):
        initial=self.ask('/api/overview')[1]['date']
        self.ask('/api/qa/diagnostics')
        self.assertEqual(self.ask('/api/overview')[1]['date'],initial)

    def test_http_public_release_remains_blocked(self):
        _,report=self.ask('/api/qa/diagnostics')
        self.assertFalse(report['public_release_ready'])
        self.assertGreater(len(report['release_gates']),0)

    def test_http_qa_cannot_be_invoked_as_write(self):
        self.assertEqual(self.ask('/api/qa/diagnostics',method='POST')[0],405)

    def test_http_other_host_is_denied(self):
        self.assertEqual(self.ask('/api/qa/diagnostics',
                         headers={'Host':'outside.invalid'})[0],403)

    def test_http_gemini_still_disabled(self):
        _,contacts=self.ask('/api/contacts')
        self.assertFalse(contacts['gemini_enabled'])
