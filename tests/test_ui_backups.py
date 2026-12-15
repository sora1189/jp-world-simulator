"""Phase 10-02: safe SQLite full-database backup without production files/API."""
import json
import os
import socket
import sqlite3
from contextlib import closing
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock
from urllib import request,error

from jp_core.commands import CommandGateway
from jp_core.memory import MemoryStore
from jp_core.scenario import create_scenario
from jp_core.ui_backups import BACKUP_DIR, _folder, backup_catalog, create_backup
from jp_core.ui_control_room import page_html
from jp_core.ui_executive_orders import draft, confirm
from jp_core.world import WorldStore

ROOT=Path(__file__).resolve().parents[1]


class BackupDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db_path=Path(self.temp.name)/'worlds.db'
        self.store=WorldStore(self.db_path)
        self.addCleanup(self.store.close)
        self.first=create_scenario(self.store,'Backup world A')
        self.g=CommandGateway(self.store,self.first)

    def folder(self):
        return _folder(self.db_path.resolve())

    def backup(self):
        data=create_backup(self.g)
        self.assertEqual(data['status'],'created')
        return data,self.folder()/data['backup']['filename']

    def test_catalog_enabled_file_backed(self):
        self.assertTrue(backup_catalog(self.g)['enabled'])

    def test_catalog_initially_empty_and_no_directory(self):
        data=backup_catalog(self.g)
        self.assertEqual(data['backups'],[])
        self.assertFalse(self.folder().exists())

    def test_catalog_read_only(self):
        before=self.store.connection.total_changes
        backup_catalog(self.g)
        self.assertEqual(before,self.store.connection.total_changes)

    def test_catalog_has_no_delete_or_restore(self):
        data=backup_catalog(self.g)
        self.assertFalse(data['can_delete'])
        self.assertFalse(data['can_restore'])

    def test_creates_named_sqlite_file(self):
        data,path=self.backup()
        self.assertTrue(path.is_file())
        self.assertTrue(path.name.startswith('jp-backup-'))
        self.assertTrue(path.name.endswith('.sqlite3'))

    def test_backup_is_separate_from_source(self):
        _,file=self.backup()
        self.assertNotEqual(self.db_path.resolve(),file.resolve())
        self.assertTrue(self.db_path.exists())

    def test_backup_reports_database_world_count(self):
        second=create_scenario(self.store,'Backup world B')
        result,path=self.backup()
        self.assertEqual(result['world_count'],2)
        with closing(sqlite3.connect(path)) as conn:
            ids={row[0] for row in conn.execute('SELECT world_id FROM worlds')}
        self.assertEqual(ids,{self.first,second})

    def test_backup_copies_authoritative_game_dates(self):
        confirm(self.g,draft(self.g,'1日進めて')['proposal']['token'])
        _,path=self.backup()
        with closing(sqlite3.connect(path)) as conn:
            row=conn.execute('SELECT "current_date" FROM worlds WHERE world_id=?',
                             (self.first,)).fetchone()
        self.assertEqual(row[0],'1985-01-02')

    def test_backup_includes_accounting_events(self):
        confirm(self.g,draft(self.g,'1日進めて')['proposal']['token'])
        _,path=self.backup()
        with closing(sqlite3.connect(path)) as conn:
            event_count=conn.execute(
                "SELECT COUNT(*) FROM events WHERE world_id=? AND event_type='daily_accounting'",
                (self.first,)).fetchone()[0]
        self.assertEqual(event_count,1)

    def test_backup_includes_memory_tables(self):
        m=MemoryStore(self.store)
        m.append(self.first,'advisor','1985-01-01','確認','バックアップ会話')
        _,path=self.backup()
        with closing(sqlite3.connect(path)) as conn:
            reply=conn.execute('SELECT reply FROM dialogue_memory WHERE world_id=?',
                               (self.first,)).fetchone()[0]
        self.assertEqual(reply,'バックアップ会話')

    def test_backup_includes_world_entities(self):
        _,path=self.backup()
        with closing(sqlite3.connect(path)) as conn:
            count=conn.execute('SELECT COUNT(*) FROM entities WHERE world_id=?',
                               (self.first,)).fetchone()[0]
        self.assertEqual(count,len(self.store.get_entities(self.first)))

    def test_database_integrity_check_passes(self):
        _,path=self.backup()
        with closing(sqlite3.connect(path)) as conn:
            result=conn.execute('PRAGMA integrity_check').fetchone()[0]
        self.assertEqual(result,'ok')

    def test_backup_does_not_change_source_world(self):
        before=self.g.fingerprint()
        count=self.store.connection.total_changes
        self.backup()
        self.assertEqual(self.g.fingerprint(),before)
        self.assertEqual(self.store.connection.total_changes,count)

    def test_pending_approval_not_executed_by_backup(self):
        token=draft(self.g,'1日進めて')['proposal']['token']
        before=self.g.context()['date']
        self.backup()
        self.assertEqual(self.g.context()['date'],before)
        confirm(self.g,token)
        self.assertEqual(self.g.context()['date'],'1985-01-02')

    def test_two_backups_have_unique_names(self):
        a,_=self.backup()
        b,_=self.backup()
        self.assertNotEqual(a['backup']['filename'],b['backup']['filename'])

    def test_second_backup_does_not_overwrite_first(self):
        one,path=self.backup()
        with closing(sqlite3.connect(path)) as conn:
            old=conn.execute('SELECT "current_date" FROM worlds WHERE world_id=?',
                             (self.first,)).fetchone()[0]
        confirm(self.g,draft(self.g,'1日進めて')['proposal']['token'])
        _,another=self.backup()
        with closing(sqlite3.connect(path)) as conn:
            still=conn.execute('SELECT "current_date" FROM worlds WHERE world_id=?',
                               (self.first,)).fetchone()[0]
        with closing(sqlite3.connect(another)) as conn:
            new=conn.execute('SELECT "current_date" FROM worlds WHERE world_id=?',
                             (self.first,)).fetchone()[0]
        self.assertEqual(old,still)
        self.assertNotEqual(old,new)

    def test_catalog_finds_backups_without_exposing_paths(self):
        item,path=self.backup()
        listing=backup_catalog(self.g)['backups']
        self.assertEqual(listing[0]['filename'],path.name)
        self.assertEqual(listing[0]['bytes'],path.stat().st_size)
        self.assertNotIn(str(self.db_path),json.dumps(listing))
        self.assertFalse(listing[0]['restorable_now'])

    def test_catalog_ignores_temporary_and_foreign_filenames(self):
        self.folder().mkdir(parents=True,exist_ok=True)
        (self.folder()/'.jp-backup-working-missing.tmp').write_text('partial')
        (self.folder()/'other-world.sqlite3').write_text('invalid')
        self.assertEqual(backup_catalog(self.g)['backups'],[])

    def test_separate_db_in_same_directory_is_isolated(self):
        other=WorldStore(Path(self.temp.name)/'other.db')
        self.addCleanup(other.close)
        wid=create_scenario(other,'Other')
        g2=CommandGateway(other,wid)
        self.backup()
        self.assertEqual(backup_catalog(g2)['backups'],[])
        self.assertNotEqual(self.folder(),_folder(Path(other.path).resolve()))
        self.assertEqual(create_backup(g2)['world_count'],1)
        self.assertEqual(len(backup_catalog(self.g)['backups']),1)

    def test_create_refuses_active_write_transaction(self):
        self.store.connection.execute('BEGIN IMMEDIATE')
        try:
            with self.assertRaises(ValueError):
                create_backup(self.g)
        finally:
            self.store.connection.rollback()
        self.assertFalse(self.folder().exists())

    def test_failed_publish_cleans_working_files(self):
        with mock.patch('jp_core.ui_backups.os.link',side_effect=OSError('no hard links')):
            with self.assertRaises(OSError):
                create_backup(self.g)
        self.assertEqual(list(self.folder().iterdir()),[])
        self.assertTrue(self.store.get_world(self.first))

    def test_symlink_destination_rejected_when_supported(self):
        elsewhere=Path(self.temp.name)/'redirected'
        elsewhere.mkdir()
        link=Path(self.temp.name)/BACKUP_DIR
        try:
            os.symlink(elsewhere,link,target_is_directory=True)
        except (OSError,NotImplementedError):
            self.skipTest('Local environment does not allow directory symlinks')
        with self.assertRaises(ValueError):
            create_backup(self.g)
        self.assertEqual(list(elsewhere.iterdir()),[])

    def test_sqlite_wal_source_can_be_backed_up(self):
        self.store.connection.execute('PRAGMA journal_mode=WAL').fetchone()
        self.store.record_event(self.first,'test_committed',{'ok':True})
        _,path=self.backup()
        with closing(sqlite3.connect(path)) as conn:
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM events WHERE event_type='test_committed'"
            ).fetchone()[0],1)

    def test_demo_catalog_is_explicitly_disabled(self):
        memory=WorldStore(':memory:')
        self.addCleanup(memory.close)
        wid=create_scenario(memory,'demo')
        self.assertFalse(backup_catalog(CommandGateway(memory,wid))['enabled'])

    def test_demo_create_is_refused(self):
        memory=WorldStore(':memory:')
        self.addCleanup(memory.close)
        wid=create_scenario(memory,'demo')
        with self.assertRaises(ValueError):
            create_backup(CommandGateway(memory,wid))

    def test_ui_has_explicit_backup_button(self):
        self.assertIn('id="backup-create"',page_html())

    def test_ui_uses_fixed_backup_endpoint(self):
        self.assertIn('/api/backups/create',page_html())
        self.assertIn("body:'{}'",page_html())

    def test_ui_requires_user_confirmation(self):
        self.assertIn('window.confirm',page_html())
        self.assertIn('バックアップ',page_html())

    def test_ui_does_not_offer_restore_or_delete_buttons(self):
        self.assertNotIn('id="backup-restore"',page_html())
        self.assertNotIn('id="backup-delete"',page_html())


class BackupHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.path=Path(cls.temp.name)/'httpworld.db'
        store=WorldStore(cls.path)
        try:
            cls.world=create_scenario(store,'HTTP World')
        finally:
            store.close()
        with socket.socket() as s:
            s.bind(('127.0.0.1',0))
            cls.port=s.getsockname()[1]
        cls.base='http://127.0.0.1:'+str(cls.port)
        cls.client=request.build_opener(request.ProxyHandler({}))
        cls.process=subprocess.Popen([
            sys.executable,'-X','utf8','-u',str(ROOT/'run_dashboard.py'),
            '--db',str(cls.path),'--world-id',cls.world,'--port',str(cls.port)],
            cwd=str(ROOT),stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if cls.process.poll() is not None:
                    raise RuntimeError('File-backed dashboard stopped')
                try:
                    with cls.client.open(cls.base+'/api/backups',timeout=.4) as reply:
                        if reply.status==200:return
                except (error.URLError,TimeoutError,OSError):
                    time.sleep(.06)
            raise RuntimeError('Local backup endpoint unavailable')
        except BaseException:
            cls.process.terminate()
            cls.process.wait(timeout=5)
            cls.temp.cleanup()
            raise

    @classmethod
    def tearDownClass(cls):
        cls.process.terminate()
        try:cls.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.process.kill()
            cls.process.wait(timeout=5)
        cls.temp.cleanup()

    def ask(self,path,body=None,headers=None):
        head={'Content-Type':'application/json','X-JP-Chat':'1'}
        head.update(headers or {})
        req=request.Request(self.base+path,
            data=json.dumps(body).encode('utf-8') if body is not None else None,
            headers=head,method='POST' if body is not None else 'GET')
        try:
            with self.client.open(req,timeout=6) as response:
                return response.status,json.load(response)
        except error.HTTPError as exc:
            return exc.code,json.load(exc)

    def test_http_catalog_enabled_and_no_restore(self):
        status,data=self.ask('/api/backups')
        self.assertEqual(status,200)
        self.assertTrue(data['enabled'])
        self.assertFalse(data['can_restore'])

    def test_http_backup_creation(self):
        status,data=self.ask('/api/backups/create',{})
        self.assertEqual(status,200)
        self.assertEqual(data['status'],'created')
        self.assertEqual(data['world_count'],1)
        self.assertTrue(data['source_unchanged'])

    def test_http_catalog_lists_valid_backup(self):
        self.ask('/api/backups/create',{})
        status,data=self.ask('/api/backups')
        self.assertEqual(status,200)
        self.assertGreaterEqual(len(data['backups']),1)
        self.assertTrue(all(item['filename'].endswith('.sqlite3')
                            for item in data['backups']))

    def test_http_rejects_requested_filename_or_path(self):
        status,_=self.ask('/api/backups/create',{'filename':'../outside.db'})
        self.assertEqual(status,400)

    def test_http_rejects_cross_site_origin(self):
        status,_=self.ask('/api/backups/create',{},headers={
            'Origin':'https://other.invalid'})
        self.assertEqual(status,403)

    def test_http_rejects_wrong_custom_header(self):
        status,_=self.ask('/api/backups/create',{},headers={
            'X-JP-Chat':'wrong'})
        self.assertEqual(status,403)

    def test_http_rejects_restore_path(self):
        status,_=self.ask('/api/backups/restore',{'backup':'any'})
        self.assertEqual(status,405)

    def test_http_backup_is_integrity_checked(self):
        status,data=self.ask('/api/backups/create',{})
        self.assertEqual(status,200)
        file=next((Path(self.temp.name)/BACKUP_DIR).rglob(data['backup']['filename']))
        with closing(sqlite3.connect(file)) as conn:
            self.assertEqual(conn.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM worlds').fetchone()[0],1)
