"""Phase 11-03: bounded offline endurance, save compatibility and malformed HTTP QA.

Every database is freshly created in TemporaryDirectory. This is a regression
and smoke-load test, not a hardware benchmark, security certification, SLA or
full multi-hour endurance test. Never use production saves, Gemini or the WAN.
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
from datetime import date,timedelta
from pathlib import Path
from urllib import error,request

from jp_core.commands import CommandGateway
from jp_core.scenario import create_scenario
from jp_core.ui_backups import backup_catalog,create_backup,_folder
from jp_core.ui_contacts import recent_history
from jp_core.ui_dashboard import overview
from jp_core.ui_executive_orders import confirm,draft
from jp_core.ui_nublar_map import nublar_reference_map
from jp_core.ui_restore import SaveTransfers
from jp_core.ui_saves import catalog,choose
from jp_core.release_diagnostics import inspect_release_world
from jp_core.world import WorldStore,SCHEMA_VERSION

ROOT=Path(__file__).resolve().parents[1]


class OfflineSaveStabilityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='jp11-03-stability-')
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'stress.db'
        self.store=WorldStore(self.path)
        self.addCleanup(self.store.close)
        self.a=create_scenario(self.store,'Stress Alpha')
        self.b=create_scenario(self.store,'Stress Beta')
        self.ga=CommandGateway(self.store,self.a)
        self.gb=CommandGateway(self.store,self.b)

    def advance(self,gateway):
        p=draft(gateway,'1日進めて')['proposal']
        self.assertEqual(p['status'],'approval_required')
        self.assertEqual(confirm(gateway,p['token'])['status'],'executed')

    def backup(self):
        result=create_backup(self.ga)
        self.assertEqual(result['status'],'created')
        return _folder(self.path.resolve())/result['backup']['filename']

    def test_old_baseline_sqlite_schema_opens_without_optional_tables(self):
        # A WorldStore+scenario file with no optional memory/AI/activity setup.
        tables={r[0] for r in self.store.connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertTrue({'worlds','entities','events'}.issubset(tables))
        self.assertNotIn('dialogue_memory',tables)
        self.assertEqual(inspect_release_world(self.ga)['diagnostic_status'],'pass')

    def test_old_baseline_save_has_empty_advisor_dialogue(self):
        result=recent_history(self.ga,'advisor')
        self.assertEqual(result['messages'],[])

    def test_legacy_base_schema_reopens_after_process_style_close(self):
        with closing(WorldStore(self.path)) as copy:
            self.assertEqual(copy.get_world(self.a)['current_date'],'1985-01-01')
            self.assertIsNotNone(copy.get_world(self.b))

    def test_schema_version_of_old_save_is_supported(self):
        self.assertEqual(self.store.get_world(self.a)['schema_version'],SCHEMA_VERSION)

    def test_unsupported_future_schema_is_flagged_by_diagnostics(self):
        self.store.connection.execute('UPDATE worlds SET schema_version=? WHERE world_id=?',(999,self.a))
        self.store.connection.commit()
        result=inspect_release_world(self.ga)
        self.assertEqual(result['diagnostic_status'],'fail')
        self.assertIn('schema_version',[i['id'] for i in result['checks'] if not i['passed']])

    def test_unparseable_game_date_is_flagged_not_repaired(self):
        self.store.connection.execute('UPDATE worlds SET "current_date"=? WHERE world_id=?',
                                      ('invalid-date',self.a))
        self.store.connection.commit()
        result=inspect_release_world(self.ga)
        self.assertEqual(result['diagnostic_status'],'fail')
        self.assertEqual(self.store.get_world(self.a)['current_date'],'invalid-date')

    def test_repeated_15_overviews_remain_readonly(self):
        before=self.store.connection.total_changes
        for _ in range(15):
            result=overview(self.ga)
            self.assertEqual(result['date'],'1985-01-01')
            self.assertFalse(result['opening_authorized'])
        self.assertEqual(self.store.connection.total_changes,before)

    def test_repeated_15_qa_diagnostics_remain_readonly(self):
        before=self.store.connection.total_changes
        for _ in range(15):
            self.assertEqual(inspect_release_world(self.ga)['diagnostic_status'],'pass')
        self.assertEqual(self.store.connection.total_changes,before)

    def test_repeated_20_catalog_reads_do_not_write(self):
        before=self.store.connection.total_changes
        for _ in range(20):
            self.assertEqual(len(catalog(self.ga)['worlds']),2)
            self.assertFalse(backup_catalog(self.ga)['can_restore'])
        self.assertEqual(self.store.connection.total_changes,before)

    def test_repeated_10_reference_maps_are_identical(self):
        before=nublar_reference_map(self.ga)
        for _ in range(10):
            self.assertEqual(nublar_reference_map(self.ga),before)

    def test_six_sequential_daily_approvals_remain_consistent(self):
        for _ in range(6):
            self.advance(self.ga)
        self.assertEqual(self.ga.context()['date'],'1985-01-07')
        self.assertEqual(self.gb.context()['date'],'1985-01-01')

    def test_alternating_world_advances_remain_isolated(self):
        for _ in range(3):
            self.advance(self.ga)
            self.advance(self.gb)
        self.assertEqual(self.ga.context()['date'],'1985-01-04')
        self.assertEqual(self.gb.context()['date'],'1985-01-04')
        self.advance(self.gb)
        self.assertEqual(self.ga.context()['date'],'1985-01-04')
        self.assertEqual(self.gb.context()['date'],'1985-01-05')

    def test_reopen_after_approved_time_advance(self):
        self.advance(self.ga)
        with closing(WorldStore(self.path)) as reopened:
            self.assertEqual(CommandGateway(reopened,self.a).context()['date'],'1985-01-02')
            self.assertEqual(CommandGateway(reopened,self.b).context()['date'],'1985-01-01')

    def test_seven_sequential_reopen_cycles_do_not_change_world(self):
        original=self.ga.fingerprint()
        for _ in range(7):
            with closing(WorldStore(self.path)) as reopened:
                self.assertEqual(CommandGateway(reopened,self.a).fingerprint(),original)
        self.assertEqual(self.ga.fingerprint(),original)

    def test_backup_after_several_day_advances_tracks_dates(self):
        for _ in range(3):
            self.advance(self.ga)
        file=self.backup()
        with closing(sqlite3.connect(file)) as db:
            stored=db.execute('SELECT "current_date" FROM worlds WHERE world_id=?',
                              (self.a,)).fetchone()[0]
            integrity=db.execute('PRAGMA integrity_check').fetchone()[0]
        self.assertEqual(stored,'1985-01-04')
        self.assertEqual(integrity,'ok')

    def test_three_backups_publish_unique_files(self):
        files=[self.backup() for _ in range(3)]
        self.assertEqual(len(set(files)),3)
        self.assertTrue(all(f.is_file() for f in files))

    def test_original_save_is_unchanged_by_three_backups(self):
        before=self.ga.fingerprint()
        total=self.store.connection.total_changes
        for _ in range(3):self.backup()
        self.assertEqual(before,self.ga.fingerprint())
        self.assertEqual(total,self.store.connection.total_changes)

    def test_backup_with_wal_mode_retains_committed_event(self):
        self.store.connection.execute('PRAGMA journal_mode=WAL').fetchone()
        self.store.record_event(self.a,'stress-wal-record',{'kind':'qa'})
        file=self.backup()
        with closing(sqlite3.connect(file)) as db:
            self.assertEqual(db.execute(
                "SELECT count(*) FROM events WHERE event_type='stress-wal-record'"
            ).fetchone()[0],1)

    def test_new_branch_reopens_independently_of_source(self):
        transfers=SaveTransfers()
        token=transfers.preview_clone(self.ga)['token']
        result=transfers.confirm(self.ga,token)
        fork=WorldStore(self.path.parent/result['relative_path'])
        try:
            self.advance(CommandGateway(fork,self.a))
            self.assertEqual(fork.get_world(self.a)['current_date'],'1985-01-02')
        finally:
            fork.close()
        self.assertEqual(self.ga.context()['date'],'1985-01-01')

    def test_new_restore_reopens_independently_of_live_world(self):
        name=self.backup().name
        self.advance(self.ga)
        transfers=SaveTransfers()
        token=transfers.preview_restore(self.ga,name)['token']
        result=transfers.confirm(self.ga,token)
        with closing(WorldStore(self.path.parent/result['relative_path'])) as copy:
            self.assertEqual(copy.get_world(self.a)['current_date'],'1985-01-01')
        self.assertEqual(self.ga.context()['date'],'1985-01-02')

    def test_repeated_world_selection_never_modifies_save(self):
        before=self.store.connection.total_changes
        for _ in range(10):
            self.assertEqual(choose(self.ga,self.b).m.world_id,self.b)
            self.assertEqual(choose(self.gb,self.a).m.world_id,self.a)
        self.assertEqual(self.store.connection.total_changes,before)

    def test_repeated_preview_then_reject_never_creates_restore_files(self):
        backup=self.backup().name
        transfers=SaveTransfers()
        for _ in range(5):
            token=transfers.preview_restore(self.ga,backup)['token']
            self.assertEqual(transfers.reject(token)['status'],'rejected')
        self.assertFalse((self.path.parent/'jp_restores').exists())


class LocalHttpRobustnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='jp11-03-http-')
        cls.path=Path(cls.tmp.name)/'http.db'
        store=WorldStore(cls.path)
        try:
            cls.wid=create_scenario(store,'HTTP stress')
        finally:
            store.close()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            cls.port=sock.getsockname()[1]
        cls.url='http://127.0.0.1:'+str(cls.port)
        cls.client=request.build_opener(request.ProxyHandler({}))
        cls.proc=subprocess.Popen(
            [sys.executable,'-X','utf8','-u',str(ROOT/'run_dashboard.py'),
             '--db',str(cls.path),'--world-id',cls.wid,'--port',str(cls.port)],
            cwd=str(ROOT),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        try:
            for _ in range(120):
                if cls.proc.poll() is not None:
                    raise RuntimeError('Local stress server exited before ready')
                try:
                    with cls.client.open(cls.url+'/api/overview',timeout=.35) as res:
                        if res.status==200:return
                except (error.URLError,OSError,TimeoutError):
                    time.sleep(.07)
            raise RuntimeError('Local stress server did not start')
        except BaseException:
            cls.proc.terminate()
            cls.proc.wait(timeout=5)
            cls.tmp.cleanup()
            raise

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:cls.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.proc.kill()
            cls.proc.wait(timeout=5)
        cls.tmp.cleanup()

    def send(self,path,body=None,raw=None,headers=None,method=None):
        hdr=dict(headers or {})
        payload=None
        if body is not None or raw is not None:
            hdr.setdefault('Content-Type','application/json')
            hdr.setdefault('X-JP-Chat','1')
            payload=(raw if raw is not None else
                     json.dumps(body,ensure_ascii=False).encode('utf-8'))
        req=request.Request(self.url+path,data=payload,headers=hdr,
                            method=method or ('POST' if payload is not None else 'GET'))
        try:
            with self.client.open(req,timeout=7) as response:
                return response.status,response.read()
        except error.HTTPError as exc:
            return exc.code,exc.read()

    def get_json(self,path,body=None,raw=None,headers=None,method=None):
        status,payload=self.send(path,body,raw,headers,method)
        return status,json.loads(payload.decode('utf-8'))

    def test_thirty_sequential_get_requests_remain_responsive(self):
        day=self.get_json('/api/overview')[1]['date']
        for _ in range(30):
            status,data=self.get_json('/api/overview')
            self.assertEqual(status,200)
            self.assertEqual(data['date'],day)

    def test_twenty_repeated_qa_reads_do_not_change_game_date(self):
        before=self.get_json('/api/overview')[1]['date']
        for _ in range(20):
            status,report=self.get_json('/api/qa/diagnostics')
            self.assertEqual(status,200)
            self.assertEqual(report['diagnostic_status'],'pass')
        self.assertEqual(self.get_json('/api/overview')[1]['date'],before)

    def test_18_mixed_readonly_requests_remain_consistent(self):
        for _ in range(3):
            for endpoint in ('/api/overview','/api/contacts','/api/worlds',
                             '/api/backups','/api/nublar-map','/api/qa/diagnostics'):
                self.assertEqual(self.get_json(endpoint)[0],200)

    def test_invalid_json_body_returns_400(self):
        self.assertEqual(self.get_json('/api/orders/propose',raw=b'{')[0],400)

    def test_duplicate_json_keys_are_rejected(self):
        raw=b'{"instruction":"one","instruction":"two"}'
        self.assertEqual(self.get_json('/api/orders/propose',raw=raw)[0],400)

    def test_non_object_json_is_rejected(self):
        self.assertEqual(self.get_json('/api/orders/propose',raw=b'[]')[0],400)

    def test_invalid_utf8_is_rejected(self):
        self.assertEqual(self.get_json('/api/orders/propose',raw=b'\xff')[0],400)

    def test_empty_json_object_cannot_be_an_order(self):
        self.assertEqual(self.get_json('/api/orders/propose',body={})[0],400)

    def test_oversize_json_request_is_bounded(self):
        self.assertEqual(self.get_json('/api/orders/propose',raw=b'x'*12001)[0],400)

    def test_unsupported_command_preserves_game_date(self):
        before=self.get_json('/api/overview')[1]['date']
        status,result=self.get_json('/api/orders/propose',
                                    body={'instruction':'公園を正式開園して'})
        self.assertEqual(status,200)
        self.assertEqual(result['proposal']['status'],'unsupported')
        self.assertEqual(before,self.get_json('/api/overview')[1]['date'])

    def test_empty_approval_token_rejected(self):
        self.assertEqual(self.get_json('/api/orders/confirm',body={'token':''})[0],400)

    def test_unrecognized_world_does_not_change_selection(self):
        before=self.get_json('/api/worlds')[1]['selected_world_id']
        self.assertEqual(self.get_json('/api/worlds/select',
                                      body={'world_id':'does-not-exist'})[0],400)
        self.assertEqual(self.get_json('/api/worlds')[1]['selected_world_id'],before)

    def test_bad_contact_speaker_is_refused(self):
        self.assertEqual(self.get_json('/api/history?speaker_id=not-employed')[0],400)

    def test_missing_speaker_query_is_refused(self):
        self.assertEqual(self.get_json('/api/history')[0],400)

    def test_wrong_content_type_is_forbidden(self):
        self.assertEqual(self.get_json('/api/orders/propose',body={'instruction':'1日進めて'},
            headers={'Content-Type':'text/plain'})[0],403)

    def test_wrong_custom_header_is_forbidden(self):
        self.assertEqual(self.get_json('/api/backups/create',body={},
            headers={'X-JP-Chat':'0'})[0],403)

    def test_wrong_origin_is_forbidden(self):
        self.assertEqual(self.get_json('/api/backups/create',body={},
            headers={'Origin':'https://outside.invalid'})[0],403)

    def test_wrong_host_is_forbidden(self):
        self.assertEqual(self.get_json('/api/overview',
            headers={'Host':'outside.invalid'})[0],403)

    def test_get_cannot_trigger_post_mutations(self):
        for path in ('/api/backups/create','/api/orders/confirm',
                     '/api/saves/transfer/confirm'):
            with self.subTest(path=path):
                self.assertEqual(self.get_json(path)[0],404)

    def test_post_to_readonly_endpoint_is_denied(self):
        self.assertEqual(self.get_json('/api/qa/diagnostics',body={})[0],405)

    def test_delete_method_is_denied(self):
        self.assertEqual(self.get_json('/api/worlds',method='DELETE')[0],405)

    def test_put_method_is_denied(self):
        self.assertEqual(self.get_json('/api/worlds',method='PUT')[0],405)

    def test_nonexistent_action_is_denied(self):
        self.assertEqual(self.get_json('/api/unrecognized_action',body={})[0],405)

    def test_server_still_healthy_after_bad_inputs(self):
        self.assertEqual(self.get_json('/api/overview')[0],200)
        self.assertIsNone(self.proc.poll())

    def test_duplicate_backups_are_valid_independent_files(self):
        backups=[]
        for _ in range(2):
            status,result=self.get_json('/api/backups/create',body={})
            self.assertEqual(status,200)
            backups.append(result['backup']['filename'])
        self.assertEqual(len(set(backups)),2)
        listing=self.get_json('/api/backups')[1]['backups']
        self.assertTrue(all(any(x['filename']==f for x in listing) for f in backups))
