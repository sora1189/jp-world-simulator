"""Phase 10-04: full offline save/restore/fork life-cycle integration tests.

All state changes happen in disposable SQLite worlds or a temporary local HTTP
server. Tests never touch production saves or invoke Gemini.
"""
import hashlib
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
from jp_core.memory import MemoryStore
from jp_core.scenario import create_scenario
from jp_core.ui_backups import backup_catalog,create_backup,_folder
from jp_core.ui_contacts import directory,recent_history
from jp_core.ui_executive_orders import confirm,draft
from jp_core.ui_restore import SaveTransfers,RESTORE_DIR
from jp_core.ui_saves import catalog,choose
from jp_core.world import WorldStore

ROOT=Path(__file__).resolve().parents[1]


def sha256(path):
    digest=hashlib.sha256()
    with open(path,'rb') as file:
        while True:
            block=file.read(1024*1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


class CompleteSaveJourneyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='jp10-04-')
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'worlds.db'
        self.store=WorldStore(self.path)
        self.addCleanup(self.store.close)
        self.a=create_scenario(self.store,'Nublar branch A')
        self.b=create_scenario(self.store,'Nublar branch B')
        self.ga=CommandGateway(self.store,self.a)
        self.gb=CommandGateway(self.store,self.b)
        self.transfers=SaveTransfers()

    def order(self,gateway,instruction):
        proposal=draft(gateway,instruction)['proposal']
        self.assertEqual(proposal['status'],'approval_required',instruction)
        self.assertEqual(confirm(gateway,proposal['token'])['status'],'executed')

    def backup(self):
        result=create_backup(self.ga)
        self.assertEqual(result['status'],'created')
        return result['backup']['filename']

    def restore(self,filename):
        candidate=self.transfers.preview_restore(self.ga,filename)
        self.assertEqual(candidate['status'],'confirmation_required')
        return self.transfers.confirm(self.ga,candidate['token'])

    def fork(self):
        candidate=self.transfers.preview_clone(self.ga)
        self.assertEqual(candidate['status'],'confirmation_required')
        return self.transfers.confirm(self.ga,candidate['token'])

    def result_path(self,result):
        path=self.path.parent/result['relative_path']
        self.assertTrue(path.is_file())
        self.assertNotEqual(path.resolve(),self.path.resolve())
        self.assertTrue(path.resolve().is_relative_to(self.path.parent.resolve()))
        return path

    def dates(self,path):
        with closing(sqlite3.connect(path)) as conn:
            return dict(conn.execute('SELECT world_id,"current_date" FROM worlds ORDER BY world_id'))

    def test_initial_worlds_are_separate(self):
        self.assertEqual({w['world_id'] for w in catalog(self.ga)['worlds']},{self.a,self.b})
        self.assertEqual(self.ga.context()['date'],'1985-01-01')
        self.assertEqual(self.gb.context()['date'],'1985-01-01')

    def test_approved_time_progress_is_world_scoped(self):
        self.order(self.ga,'1日進めて')
        self.assertEqual(self.ga.context()['date'],'1985-01-02')
        self.assertEqual(self.gb.context()['date'],'1985-01-01')

    def test_save_selector_reflects_independent_progress(self):
        self.order(self.ga,'1日進めて')
        self.assertEqual(choose(self.gb,self.a).context()['date'],'1985-01-02')
        self.assertEqual(choose(self.ga,self.b).context()['date'],'1985-01-01')

    def test_research_and_finance_survive_full_db_backup(self):
        self.order(self.ga,'研究用資材を3個購入して')
        self.order(self.ga,'標本調査を開始して')
        self.order(self.ga,'1日進めて')
        path=_folder(self.path.resolve())/self.backup()
        with closing(sqlite3.connect(path)) as conn:
            row=conn.execute('SELECT state_json FROM entities WHERE world_id=? AND entity_id=?',
                             (self.a,'research_specimen')).fetchone()
            self.assertIsNotNone(row)
            state=json.loads(row[0])
            self.assertEqual(state['status'],'running')
            self.assertGreater(state['progress'],0)
        self.assertEqual(self.dates(path)[self.a],'1985-01-02')

    def test_full_backup_includes_two_independently_advanced_worlds(self):
        self.order(self.gb,'1日進めて')
        self.order(self.gb,'1日進めて')
        self.order(self.ga,'1日進めて')
        path=_folder(self.path.resolve())/self.backup()
        self.assertEqual(self.dates(path),{self.a:'1985-01-02',self.b:'1985-01-03'})

    def test_backup_catalog_matches_restore_preview(self):
        name=self.backup()
        self.assertEqual(backup_catalog(self.ga)['backups'][0]['filename'],name)
        preview=self.transfers.preview_restore(self.ga,name)
        self.assertEqual({w['world_id'] for w in preview['worlds']},{self.a,self.b})
        self.assertFalse(preview['will_overwrite_active_save'])

    def test_snapshot_restore_has_old_date_but_live_world_has_new_date(self):
        name=self.backup()
        self.order(self.ga,'1日進めて')
        result=self.restore(name)
        self.assertEqual(self.dates(self.result_path(result)),
                         {self.a:'1985-01-01',self.b:'1985-01-01'})
        self.assertEqual(self.ga.context()['date'],'1985-01-02')

    def test_restore_keeps_original_backup_bytes(self):
        name=self.backup()
        backup_file=_folder(self.path.resolve())/name
        checksum=sha256(backup_file)
        self.restore(name)
        self.assertEqual(sha256(backup_file),checksum)

    def test_restore_does_not_change_source_world_fingerprints(self):
        name=self.backup()
        before=(self.ga.fingerprint(),self.gb.fingerprint())
        self.restore(name)
        self.assertEqual((self.ga.fingerprint(),self.gb.fingerprint()),before)

    def test_restored_world_can_advance_independently(self):
        file=self.result_path(self.restore(self.backup()))
        separate=WorldStore(file)
        try:
            other=CommandGateway(separate,self.a)
            self.order(other,'1日進めて')
            self.assertEqual(other.context()['date'],'1985-01-02')
        finally:
            separate.close()
        self.assertEqual(self.ga.context()['date'],'1985-01-01')

    def test_restore_preserves_both_world_memory_archives(self):
        memory=MemoryStore(self.store)
        memory.append(self.a,'advisor','1985-01-01','alpha','alpha history')
        memory.append(self.b,'advisor','1985-01-01','beta','beta secret')
        file=self.result_path(self.restore(self.backup()))
        with closing(sqlite3.connect(file)) as conn:
            replies=dict(conn.execute('SELECT world_id,reply FROM dialogue_memory'))
        self.assertEqual(replies,{self.a:'alpha history',self.b:'beta secret'})

    def test_fork_contains_only_chosen_world(self):
        self.assertEqual(self.dates(self.result_path(self.fork())),
                         {self.a:'1985-01-01'})

    def test_fork_does_not_remove_other_world_from_source(self):
        self.fork()
        self.assertEqual(set(self.dates(self.path)),{self.a,self.b})

    def test_fork_filters_other_world_events(self):
        self.store.record_event(self.a,'a_event',{'who':'a'})
        self.store.record_event(self.b,'b_secret_event',{'who':'b'})
        file=self.result_path(self.fork())
        with closing(sqlite3.connect(file)) as conn:
            events={r[0] for r in conn.execute('SELECT event_type FROM events')}
        self.assertIn('a_event',events)
        self.assertNotIn('b_secret_event',events)

    def test_fork_filters_other_world_memories(self):
        memory=MemoryStore(self.store)
        memory.append(self.a,'advisor','1985-01-01','alpha','alpha only')
        memory.append(self.b,'advisor','1985-01-01','beta','beta private')
        file=self.result_path(self.fork())
        with closing(sqlite3.connect(file)) as conn:
            results=conn.execute('SELECT world_id,reply FROM dialogue_memory').fetchall()
            self.assertEqual(results,[(self.a,'alpha only')])
            self.assertIsNone(conn.execute('PRAGMA foreign_key_check').fetchone())

    def test_fork_memories_reopen_with_search_index(self):
        memory=MemoryStore(self.store)
        memory.append(self.a,'advisor','1985-01-01','研究','甲の研究記録')
        memory.append(self.b,'advisor','1985-01-01','他部署','乙だけの秘密')
        independent=WorldStore(self.result_path(self.fork()))
        try:
            found=MemoryStore(independent).recent(self.a,'advisor')
            self.assertEqual(len(found),1)
            self.assertEqual(found[0]['reply'],'甲の研究記録')
        finally:
            independent.close()

    def test_fork_advance_does_not_touch_source(self):
        independent=WorldStore(self.result_path(self.fork()))
        try:
            self.order(CommandGateway(independent,self.a),'1日進めて')
            self.assertEqual(independent.get_world(self.a)['current_date'],'1985-01-02')
        finally:
            independent.close()
        self.assertEqual(self.ga.context()['date'],'1985-01-01')

    def test_fork_purchase_does_not_deduct_original_cash(self):
        money=self.ga.context()['cash_cents']
        independent=WorldStore(self.result_path(self.fork()))
        try:
            g=CommandGateway(independent,self.a)
            self.order(g,'研究用資材を2個購入して')
            self.assertLess(g.context()['cash_cents'],money)
        finally:
            independent.close()
        self.assertEqual(self.ga.context()['cash_cents'],money)

    def test_two_forks_have_distinct_non_overwriting_paths(self):
        first=self.result_path(self.fork())
        second=self.result_path(self.fork())
        self.assertNotEqual(first,second)
        self.assertTrue(first.is_file())
        self.assertTrue(second.is_file())

    def test_backup_fork_and_restore_produce_separate_files(self):
        backup=self.backup()
        fork=self.result_path(self.fork())
        restored=self.result_path(self.restore(backup))
        self.assertNotEqual(fork,restored)
        self.assertTrue((_folder(self.path.resolve())/backup).is_file())
        self.assertEqual(set(self.dates(self.path)),{self.a,self.b})

    def test_backup_does_not_execute_pending_order(self):
        token=draft(self.ga,'1日進めて')['proposal']['token']
        self.backup()
        self.assertEqual(self.ga.context()['date'],'1985-01-01')
        self.assertEqual(confirm(self.ga,token)['status'],'executed')

    def test_transfer_rejection_creates_no_output(self):
        token=self.transfers.preview_restore(self.ga,self.backup())['token']
        self.assertEqual(self.transfers.reject(token)['status'],'rejected')
        self.assertFalse((self.path.parent/RESTORE_DIR).exists())

    def test_stale_fork_preview_rejected_after_time_change(self):
        token=self.transfers.preview_clone(self.ga)['token']
        self.order(self.ga,'1日進めて')
        with self.assertRaises(ValueError):
            self.transfers.confirm(self.ga,token)

    def test_other_world_cannot_confirm_fork(self):
        token=self.transfers.preview_clone(self.ga)['token']
        with self.assertRaises(ValueError):
            self.transfers.confirm(self.gb,token)

    def test_prior_token_invalidated_by_new_preview(self):
        previous=self.transfers.preview_clone(self.ga)['token']
        self.transfers.preview_clone(self.ga)
        with self.assertRaises(ValueError):
            self.transfers.confirm(self.ga,previous)

    def test_fork_and_restore_pass_full_db_integrity(self):
        name=self.backup()
        for result in (self.fork(),self.restore(name)):
            with closing(sqlite3.connect(self.result_path(result))) as conn:
                self.assertEqual(conn.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                self.assertIsNone(conn.execute('PRAGMA foreign_key_check').fetchone())


class SaveJourneyHttpTests(unittest.TestCase):
    """Sequential production HTTP operations, on a disposable two-world file."""
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='jp10-04-http-')
        cls.path=Path(cls.temp.name)/'http-worlds.db'
        store=WorldStore(cls.path)
        try:
            cls.a=create_scenario(store,'HTTP InGen A')
            cls.b=create_scenario(store,'HTTP InGen B')
        finally:
            store.close()
        with socket.socket() as probe:
            probe.bind(('127.0.0.1',0))
            cls.port=probe.getsockname()[1]
        cls.base='http://127.0.0.1:'+str(cls.port)
        cls.client=request.build_opener(request.ProxyHandler({}))
        cls.proc=subprocess.Popen(
            [sys.executable,'-X','utf8','-u',str(ROOT/'run_dashboard.py'),
             '--db',str(cls.path),'--world-id',cls.a,'--port',str(cls.port)],
            cwd=str(ROOT),stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if cls.proc.poll() is not None:
                    raise RuntimeError('Local console server exited early')
                try:
                    with cls.client.open(cls.base+'/api/worlds',timeout=.3) as res:
                        if res.status==200:
                            return
                except (error.URLError,TimeoutError,OSError):
                    time.sleep(.07)
            raise RuntimeError('Local console server did not start')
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

    def request_json(self,path,payload=None,headers=None):
        hdr={'Content-Type':'application/json','X-JP-Chat':'1'}
        hdr.update(headers or {})
        req=request.Request(clsurl:=self.base+path,
            data=json.dumps(payload).encode('utf-8') if payload is not None else None,
            headers=hdr,method='POST' if payload is not None else 'GET')
        try:
            with self.client.open(req,timeout=6) as res:
                return res.status,json.load(res)
        except error.HTTPError as err:
            return err.code,json.load(err)

    def setUp(self):
        # All tests share one subprocess; restore the active A selection.
        active=self.request_json('/api/worlds')[1]['selected_world_id']
        if active!=self.a:
            self.assertEqual(self.request_json('/api/worlds/select',
                                              {'world_id':self.a})[0],200)

    def test_http_recovery_preview_and_confirm_preserve_live_world(self):
        status,snapshot=self.request_json('/api/backups/create',{})
        self.assertEqual(status,200)
        name=snapshot['backup']['filename']
        before=self.request_json('/api/overview')[1]['date']
        status,p=self.request_json('/api/saves/restore/preview',{'filename':name})
        self.assertEqual(status,200)
        self.assertEqual(self.request_json('/api/overview')[1]['date'],before)
        status,r=self.request_json('/api/saves/transfer/confirm',{'token':p['token']})
        self.assertEqual(status,200)
        self.assertEqual(r['kind'],'restore')
        self.assertTrue((self.path.parent/r['relative_path']).is_file())
        self.assertEqual(self.request_json('/api/overview')[1]['date'],before)

    def test_http_fork_contains_only_selected_world(self):
        status,p=self.request_json('/api/saves/clone/preview',{})
        self.assertEqual(status,200)
        status,r=self.request_json('/api/saves/transfer/confirm',{'token':p['token']})
        self.assertEqual(status,200)
        with closing(sqlite3.connect(self.path.parent/r['relative_path'])) as db:
            rows=[row[0] for row in db.execute('SELECT world_id FROM worlds')]
        self.assertEqual(rows,[self.a])
        self.assertEqual(self.request_json('/api/worlds')[1]['selected_world_id'],self.a)

    def test_http_world_switch_expires_previous_transfer(self):
        self.assertEqual(self.request_json('/api/worlds')[0],200)
        _,p=self.request_json('/api/saves/clone/preview',{})
        status,_=self.request_json('/api/worlds/select',{'world_id':self.b})
        self.assertEqual(status,200)
        self.assertEqual(self.request_json('/api/saves/transfer/confirm',
                                           {'token':p['token']})[0],400)

    def test_http_preview_reject_does_not_change_current_world(self):
        before=self.request_json('/api/worlds')[1]['selected_world_id']
        _,p=self.request_json('/api/saves/clone/preview',{})
        status,r=self.request_json('/api/saves/transfer/reject',{'token':p['token']})
        self.assertEqual(status,200)
        self.assertEqual(r['status'],'rejected')
        self.assertEqual(self.request_json('/api/worlds')[1]['selected_world_id'],before)

    def test_http_cannot_overwrite_active_world_using_path(self):
        for path,payload in [
            ('/api/saves/restore/preview',{'filename':'../worlds.db'}),
            ('/api/backups/create',{'path':str(self.path)}),
            ('/api/saves/clone/preview',{'world_id':self.b})]:
            with self.subTest(path=path):
                self.assertEqual(self.request_json(path,payload)[0],400)

    def test_http_cross_origin_cannot_trigger_transfer(self):
        status,_=self.request_json('/api/saves/clone/preview',{},
            headers={'Origin':'https://other.invalid'})
        self.assertEqual(status,403)

    def test_http_gemini_unconfigured_even_after_save_management(self):
        status,body=self.request_json('/api/chat',
                                     {'speaker_id':'advisor','message':'こんにちは'})
        self.assertEqual(status,503)
        self.assertIn('Gemini',body['error'])
