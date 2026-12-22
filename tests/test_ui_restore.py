"""Phase 10-03: non-destructive restore, standalone branch and local HTTP.

Uses disposable file-backed SQLite saves; no user data, no network or Gemini.
"""
import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from urllib import request, error
from unittest import mock

from jp_core.commands import CommandGateway
from jp_core.memory import MemoryStore
from jp_core.scenario import create_scenario
from jp_core.ui_backups import create_backup, _folder
from jp_core.ui_restore import SaveTransfers, RESTORE_DIR
from jp_core.ui_control_room import page_html
from jp_core.ui_executive_orders import draft, confirm
from jp_core.world import WorldStore

ROOT = Path(__file__).resolve().parents[1]


class TransferServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.source = Path(self.temp.name)/'game.db'
        self.store = WorldStore(self.source)
        self.addCleanup(self.store.close)
        self.a = create_scenario(self.store, 'Isla Nublar A')
        self.b = create_scenario(self.store, 'Alternate InGen B')
        self.g = CommandGateway(self.store, self.a)
        self.transfer = SaveTransfers()

    def file_of(self, result):
        return self.source.parent/result['relative_path']

    def backup(self):
        result = create_backup(self.g)
        self.assertEqual(result['status'], 'created')
        return result['backup']['filename']

    def data(self, file):
        with closing(sqlite3.connect(file)) as conn:
            return [r for r in conn.execute(
                'SELECT world_id,name,"current_date" FROM worlds ORDER BY world_id')]

    def test_preview_restore_does_not_write_files(self):
        name=self.backup()
        before=list((self.source.parent).iterdir())
        p=self.transfer.preview_restore(self.g,name)
        self.assertEqual(p['status'],'confirmation_required')
        self.assertFalse((self.source.parent/RESTORE_DIR).exists())
        self.assertEqual(list(self.source.parent.iterdir()),before)

    def test_preview_lists_saved_worlds(self):
        p=self.transfer.preview_restore(self.g,self.backup())
        self.assertEqual({w['world_id'] for w in p['worlds']},{self.a,self.b})
        self.assertFalse(p['will_overwrite_active_save'])

    def test_preview_has_finite_expiry(self):
        p=self.transfer.preview_restore(self.g,self.backup())
        self.assertEqual(p['expires_in_seconds'],600)

    def test_confirm_restores_to_new_file(self):
        p=self.transfer.preview_restore(self.g,self.backup())
        result=self.transfer.confirm(self.g,p['token'])
        self.assertEqual(result['status'],'created')
        self.assertEqual(result['kind'],'restore')
        self.assertTrue(self.file_of(result).is_file())
        self.assertNotEqual(self.file_of(result).resolve(),self.source.resolve())

    def test_restore_full_world_catalog(self):
        p=self.transfer.preview_restore(self.g,self.backup())
        result=self.transfer.confirm(self.g,p['token'])
        self.assertEqual({r[0] for r in self.data(self.file_of(result))},{self.a,self.b})

    def test_restore_preserves_snapshot_not_live_mutations(self):
        name=self.backup()
        confirm(self.g,draft(self.g,'1日進めて')['proposal']['token'])
        p=self.transfer.preview_restore(self.g,name)
        result=self.transfer.confirm(self.g,p['token'])
        restored={r[0]:r[2] for r in self.data(self.file_of(result))}
        self.assertEqual(restored[self.a],'1985-01-01')
        self.assertEqual(self.g.context()['date'],'1985-01-02')

    def test_restored_sqlite_integrity(self):
        p=self.transfer.preview_restore(self.g,self.backup())
        result=self.transfer.confirm(self.g,p['token'])
        with closing(sqlite3.connect(self.file_of(result))) as conn:
            self.assertEqual(conn.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            self.assertIsNone(conn.execute('PRAGMA foreign_key_check').fetchone())

    def test_restore_preserves_memory_and_event_history(self):
        m=MemoryStore(self.store)
        m.append(self.a,'advisor','1985-01-01','確認','保存した会話')
        self.store.record_event(self.b,'secondary_world_event',{'value':2})
        name=self.backup()
        p=self.transfer.preview_restore(self.g,name)
        result=self.transfer.confirm(self.g,p['token'])
        with closing(sqlite3.connect(self.file_of(result))) as conn:
            self.assertEqual(conn.execute(
                'SELECT reply FROM dialogue_memory WHERE world_id=?',(self.a,)).fetchone()[0],
                '保存した会話')
            self.assertEqual(conn.execute(
                "SELECT count(*) FROM events WHERE event_type='secondary_world_event'"
            ).fetchone()[0],1)

    def test_restoration_does_not_change_source(self):
        fingerprint=self.g.fingerprint()
        total=self.store.connection.total_changes
        p=self.transfer.preview_restore(self.g,self.backup())
        self.transfer.confirm(self.g,p['token'])
        self.assertEqual(self.g.fingerprint(),fingerprint)
        self.assertEqual(self.store.connection.total_changes,total)

    def test_restored_file_can_open_as_world_store(self):
        p=self.transfer.preview_restore(self.g,self.backup())
        result=self.transfer.confirm(self.g,p['token'])
        copy=WorldStore(self.file_of(result))
        try:
            self.assertEqual(CommandGateway(copy,self.a).context()['date'],'1985-01-01')
        finally:
            copy.close()

    def test_restore_does_not_overwrite_previous_restore(self):
        name=self.backup()
        one=self.transfer.confirm(self.g,self.transfer.preview_restore(self.g,name)['token'])
        two=self.transfer.confirm(self.g,self.transfer.preview_restore(self.g,name)['token'])
        self.assertNotEqual(one['relative_path'],two['relative_path'])
        self.assertTrue(self.file_of(one).is_file())
        self.assertTrue(self.file_of(two).is_file())

    def test_original_backup_remains_present(self):
        name=self.backup()
        path=_folder(self.source.resolve())/name
        before=path.read_bytes()
        self.transfer.confirm(self.g,self.transfer.preview_restore(self.g,name)['token'])
        self.assertEqual(path.read_bytes(),before)

    def test_invalid_filename_rejected(self):
        for value in ('../game.db','C:\\private.db','not-a-backup.db',''):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.transfer.preview_restore(self.g,value)

    def test_missing_filename_rejected(self):
        with self.assertRaises(ValueError):
            self.transfer.preview_restore(self.g,'jp-backup-20261215T120000Z-123456abcdef.sqlite3')

    def test_corrupt_backup_rejected_at_preview(self):
        name=self.backup()
        (_folder(self.source.resolve())/name).write_bytes(b'not a valid sqlite database')
        with self.assertRaises((ValueError,sqlite3.DatabaseError)):
            self.transfer.preview_restore(self.g,name)

    def test_tampering_after_preview_rejected(self):
        name=self.backup()
        p=self.transfer.preview_restore(self.g,name)
        file=_folder(self.source.resolve())/name
        with closing(sqlite3.connect(file)) as conn:
            conn.execute('UPDATE worlds SET name=? WHERE world_id=?',('tampered',self.a))
            conn.commit()
        with self.assertRaises(ValueError):
            self.transfer.confirm(self.g,p['token'])
        self.assertFalse((self.source.parent/RESTORE_DIR).exists())

    def test_repeated_confirm_rejected(self):
        name=self.backup()
        token=self.transfer.preview_restore(self.g,name)['token']
        self.transfer.confirm(self.g,token)
        with self.assertRaises(ValueError):
            self.transfer.confirm(self.g,token)

    def test_expired_token_refused(self):
        name=self.backup()
        token=self.transfer.preview_restore(self.g,name)['token']
        self.transfer.pending[token]['expires_at']=time.monotonic()-5
        with self.assertRaises(ValueError):
            self.transfer.confirm(self.g,token)

    def test_older_preview_invalid_after_new_preview(self):
        name=self.backup()
        older=self.transfer.preview_restore(self.g,name)['token']
        self.transfer.preview_restore(self.g,name)
        with self.assertRaises(ValueError):
            self.transfer.confirm(self.g,older)

    def test_rejection_creates_no_file(self):
        token=self.transfer.preview_restore(self.g,self.backup())['token']
        self.assertEqual(self.transfer.reject(token)['status'],'rejected')
        self.assertFalse((self.source.parent/RESTORE_DIR).exists())
        with self.assertRaises(ValueError):
            self.transfer.confirm(self.g,token)

    def test_preview_token_not_reusable_from_different_save(self):
        p=self.transfer.preview_restore(self.g,self.backup())
        second=WorldStore(Path(self.temp.name)/'other.db')
        self.addCleanup(second.close)
        w=create_scenario(second,'Unrelated save')
        with self.assertRaises(ValueError):
            self.transfer.confirm(CommandGateway(second,w),p['token'])

    def test_clone_preview_does_not_change_original(self):
        before=self.store.connection.total_changes
        p=self.transfer.preview_clone(self.g)
        self.assertEqual(p['operation'],'clone')
        self.assertEqual(len(p['worlds']),1)
        self.assertEqual(self.store.connection.total_changes,before)

    def test_clone_creates_standalone_file_with_selected_world_only(self):
        token=self.transfer.preview_clone(self.g)['token']
        result=self.transfer.confirm(self.g,token)
        self.assertEqual(result['kind'],'clone')
        rows=self.data(self.file_of(result))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0][0],self.a)

    def test_clone_does_not_delete_other_world_from_source(self):
        token=self.transfer.preview_clone(self.g)['token']
        self.transfer.confirm(self.g,token)
        self.assertTrue(self.store.get_world(self.b))
        self.assertEqual(len(self.data(self.source)),2)

    def test_clone_excludes_other_world_events(self):
        self.store.record_event(self.b,'secret-other-event',{'key':'b'})
        result=self.transfer.confirm(self.g,self.transfer.preview_clone(self.g)['token'])
        with closing(sqlite3.connect(self.file_of(result))) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM events WHERE event_type='secret-other-event'").fetchone()[0],0)
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM worlds').fetchone()[0],1)
            self.assertEqual(conn.execute('PRAGMA integrity_check').fetchone()[0],'ok')

    def test_clone_excludes_other_world_dialogues(self):
        m=MemoryStore(self.store)
        m.append(self.a,'advisor','1985-01-01','Alpha','alpha memo')
        m.append(self.b,'advisor','1985-01-01','Beta','beta secret')
        result=self.transfer.confirm(self.g,self.transfer.preview_clone(self.g)['token'])
        with closing(sqlite3.connect(self.file_of(result))) as conn:
            rows=conn.execute('SELECT world_id,reply FROM dialogue_memory').fetchall()
            self.assertEqual(rows,[(self.a,'alpha memo')])
            self.assertIsNone(conn.execute('PRAGMA foreign_key_check').fetchone())

    def test_clone_keeps_selected_world_game_date(self):
        confirm(self.g,draft(self.g,'1日進めて')['proposal']['token'])
        result=self.transfer.confirm(self.g,self.transfer.preview_clone(self.g)['token'])
        self.assertEqual(self.data(self.file_of(result))[0][2],'1985-01-02')

    def test_clone_is_not_instant_world_switch(self):
        token=self.transfer.preview_clone(self.g)['token']
        self.transfer.confirm(self.g,token)
        self.assertEqual(self.g.m.world_id,self.a)

    def test_clone_stale_world_change_rejected(self):
        token=self.transfer.preview_clone(self.g)['token']
        confirm(self.g,draft(self.g,'1日進めて')['proposal']['token'])
        with self.assertRaises(ValueError):
            self.transfer.confirm(self.g,token)
        self.assertFalse((self.source.parent/RESTORE_DIR).exists())

    def test_clone_wrong_world_rejected(self):
        token=self.transfer.preview_clone(self.g)['token']
        with self.assertRaises(ValueError):
            self.transfer.confirm(CommandGateway(self.store,self.b),token)

    def test_clone_unrecognized_shared_table_fails_closed(self):
        self.store.connection.execute('CREATE TABLE unscoped_secret(value TEXT)')
        self.store.connection.commit()
        token=self.transfer.preview_clone(self.g)['token']
        with self.assertRaises(ValueError):
            self.transfer.confirm(self.g,token)
        root=self.source.parent/RESTORE_DIR
        if root.exists():
            self.assertEqual(list(root.rglob('*.sqlite3')),[])

    def test_symlink_backup_rejected_when_supported(self):
        name=self.backup()
        folder=_folder(self.source.resolve())
        alias='jp-backup-20261215T120000Z-123456abcdef.sqlite3'
        try:
            os.symlink(folder/name,folder/alias)
        except (OSError,NotImplementedError):
            self.skipTest('Windows symlink privilege unavailable')
        with self.assertRaises(ValueError):
            self.transfer.preview_restore(self.g,alias)

    def test_ui_contains_separate_restore_and_clone_flows(self):
        text=page_html()
        self.assertIn('id="restore-preview"',text)
        self.assertIn('id="branch-preview"',text)
        self.assertIn('id="transfer-confirm"',text)

    def test_ui_never_constructs_restore_file_path_from_browser(self):
        text=page_html()
        self.assertIn('/api/saves/restore/preview',text)
        self.assertIn('/api/saves/transfer/confirm',text)
        self.assertNotIn('id="restore-path"',text)

    def test_ui_requires_explicit_confirm(self):
        text=page_html()
        self.assertIn("window.confirm('新しい独立DBを作成",text)


class TransferHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.file=Path(cls.temp.name)/'http-worlds.db'
        store=WorldStore(cls.file)
        try:
            cls.world=create_scenario(store,'HTTP Restore A')
            cls.other=create_scenario(store,'HTTP Restore B')
        finally:
            store.close()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            cls.port=sock.getsockname()[1]
        cls.base='http://127.0.0.1:'+str(cls.port)
        cls.client=request.build_opener(request.ProxyHandler({}))
        cls.process=subprocess.Popen([
            sys.executable,'-X','utf8','-u',str(ROOT/'run_dashboard.py'),
            '--db',str(cls.file),'--world-id',cls.world,'--port',str(cls.port)],
            cwd=str(ROOT),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if cls.process.poll() is not None:
                    raise RuntimeError('Local server exited before ready')
                try:
                    with cls.client.open(cls.base+'/api/worlds',timeout=.3) as response:
                        if response.status==200:
                            return
                except (error.URLError,TimeoutError,OSError):
                    time.sleep(.07)
            raise RuntimeError('Local server did not start')
        except BaseException:
            cls.process.terminate()
            cls.process.wait(timeout=5)
            cls.temp.cleanup()
            raise

    @classmethod
    def tearDownClass(cls):
        cls.process.terminate()
        try:
            cls.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.process.kill()
            cls.process.wait(timeout=5)
        cls.temp.cleanup()

    def call(self,path,body=None,headers=None):
        hdr={'Content-Type':'application/json','X-JP-Chat':'1'}
        hdr.update(headers or {})
        req=request.Request(self.base+path,
            data=json.dumps(body).encode('utf-8') if body is not None else None,
            headers=hdr,method='POST' if body is not None else 'GET')
        try:
            with self.client.open(req,timeout=5) as resp:
                return resp.status,json.load(resp)
        except error.HTTPError as e:
            return e.code,json.load(e)

    def ensure_backup(self):
        status,data=self.call('/api/backups/create',{})
        self.assertEqual(status,200)
        return data['backup']['filename']

    def test_http_restore_preview_is_readonly(self):
        name=self.ensure_backup()
        before=self.call('/api/overview')[1]['date']
        status,p=self.call('/api/saves/restore/preview',{'filename':name})
        self.assertEqual(status,200)
        self.assertEqual(p['operation'],'restore')
        self.assertEqual(self.call('/api/overview')[1]['date'],before)

    def test_http_restore_confirm_new_file(self):
        name=self.ensure_backup()
        _,p=self.call('/api/saves/restore/preview',{'filename':name})
        status,result=self.call('/api/saves/transfer/confirm',{'token':p['token']})
        self.assertEqual(status,200)
        self.assertTrue((self.file.parent/result['relative_path']).is_file())
        self.assertEqual(len(result['worlds']),2)

    def test_http_confirm_is_single_use(self):
        name=self.ensure_backup()
        _,p=self.call('/api/saves/restore/preview',{'filename':name})
        self.assertEqual(self.call('/api/saves/transfer/confirm',{'token':p['token']})[0],200)
        self.assertEqual(self.call('/api/saves/transfer/confirm',{'token':p['token']})[0],400)

    def test_http_clone_selected_world_only(self):
        status,p=self.call('/api/saves/clone/preview',{})
        self.assertEqual(status,200)
        status,result=self.call('/api/saves/transfer/confirm',{'token':p['token']})
        self.assertEqual(status,200)
        with closing(sqlite3.connect(self.file.parent/result['relative_path'])) as db:
            rows=db.execute('SELECT world_id FROM worlds').fetchall()
        self.assertEqual(rows,[(self.world,)])

    def test_http_reject_path_input(self):
        status,_=self.call('/api/saves/restore/preview',{'filename':'../world.db'})
        self.assertEqual(status,400)

    def test_http_no_inplace_restore_endpoint(self):
        status,_=self.call('/api/saves/restore/inplace',{'filename':'anything'})
        self.assertEqual(status,405)

    def test_http_cross_origin_refused(self):
        name=self.ensure_backup()
        status,_=self.call('/api/saves/restore/preview',{'filename':name},
                           headers={'Origin':'https://outside.invalid'})
        self.assertEqual(status,403)

    def test_http_wrong_header_refused(self):
        status,_=self.call('/api/saves/clone/preview',{},
                           headers={'X-JP-Chat':'invalid'})
        self.assertEqual(status,403)

    def test_http_reject_cancel_does_not_make_file(self):
        name=self.ensure_backup()
        _,p=self.call('/api/saves/restore/preview',{'filename':name})
        status,data=self.call('/api/saves/transfer/reject',{'token':p['token']})
        self.assertEqual(status,200)
        self.assertFalse(data['file_created'])
        self.assertEqual(self.call('/api/saves/transfer/confirm',{'token':p['token']})[0],400)

    def test_http_world_switch_expires_pending_transfer(self):
        name=self.ensure_backup()
        _,p=self.call('/api/saves/restore/preview',{'filename':name})
        status,_=self.call('/api/worlds/select',{'world_id':self.other})
        self.assertEqual(status,200)
        self.assertEqual(self.call('/api/saves/transfer/confirm',{'token':p['token']})[0],400)
        self.call('/api/worlds/select',{'world_id':self.world})
