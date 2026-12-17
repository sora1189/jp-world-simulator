"""Phase 10-01: catalog, session selection and actual loopback HTTP regression.

All data is created in an in-memory DB or a subprocess --demo. Neither user
saves nor Gemini are touched.
"""
import json
import socket
import subprocess
import sys
import time
import unittest
from datetime import date
from pathlib import Path
from urllib import request,error

from jp_core.commands import CommandGateway
from jp_core.scenario import create_scenario
from jp_core.ui_saves import catalog,choose
from jp_core.ui_executive_orders import draft,confirm
from jp_core.ui_contacts import recent_history, directory
from jp_core.ui_control_room import page_html
from jp_core.world import WorldStore

ROOT=Path(__file__).resolve().parents[1]


class SaveCatalogTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.first=create_scenario(self.store,'Alpha')
        self.second=create_scenario(self.store,'Beta')
        self.g=CommandGateway(self.store,self.first)

    def test_world_catalog_contains_both(self):
        self.assertEqual({w['world_id'] for w in catalog(self.g)['worlds']},
                         {self.first,self.second})

    def test_world_catalog_has_names(self):
        self.assertEqual({w['name'] for w in catalog(self.g)['worlds']},
                         {'Alpha','Beta'})

    def test_selected_world_is_grounded(self):
        data=catalog(self.g)
        self.assertEqual(data['selected_world_id'],self.first)
        self.assertEqual([w['world_id'] for w in data['worlds'] if w['selected']],
                         [self.first])

    def test_catalog_contains_dates(self):
        # A save catalog must reflect the authoritative date of *each*
        # world, not assume that every world is still on its start date.
        dates={w['world_id']:w['current_date'] for w in catalog(self.g)['worlds']}
        expected={
            wid:self.store.get_world(wid)['current_date']
            for wid in (self.first,self.second)
        }
        self.assertEqual(dates,expected)
        for value in dates.values():
            date.fromisoformat(value)
        # Verify that the projection also follows independent time advances.
        token=draft(self.g,'1日進めて')['proposal']['token']
        confirm(self.g,token)
        advanced={w['world_id']:w['current_date'] for w in catalog(self.g)['worlds']}
        self.assertEqual(advanced[self.first],self.g.context()['date'])
        self.assertEqual(advanced[self.second],self.store.get_world(self.second)['current_date'])
        self.assertNotEqual(advanced[self.first],advanced[self.second])

    def test_catalog_without_paths(self):
        result=catalog(self.g)
        self.assertNotIn('path',json.dumps(result))
        self.assertFalse(result['can_delete'])
        self.assertFalse(result['can_restore'])
        self.assertFalse(result['can_backup'])
        self.assertFalse(result['can_create'])

    def test_catalog_is_readonly(self):
        before=self.store.connection.total_changes
        self.assertTrue(catalog(self.g)['read_only'])
        self.assertEqual(before,self.store.connection.total_changes)

    def test_select_other_world(self):
        other=choose(self.g,self.second)
        self.assertEqual(other.m.world_id,self.second)
        self.assertEqual(other.context()['date'],'1985-01-01')

    def test_select_does_not_modify_save(self):
        before=self.store.connection.total_changes
        choose(self.g,self.second)
        self.assertEqual(before,self.store.connection.total_changes)

    def test_switch_expires_unapproved_orders(self):
        token=draft(self.g,'1日進めて')['proposal']['token']
        switched=choose(self.g,self.second)
        with self.assertRaises(ValueError):confirm(switched,token)
        self.assertEqual(switched.context()['date'],'1985-01-01')

    def test_switching_back_expires_prior_tokens(self):
        token=draft(self.g,'1日進めて')['proposal']['token']
        switch=choose(self.g,self.second)
        returned=choose(switch,self.first)
        with self.assertRaises(ValueError):confirm(returned,token)
        self.assertEqual(returned.context()['date'],'1985-01-01')

    def test_same_world_selection_expires_old_token(self):
        token=draft(self.g,'1日進めて')['proposal']['token']
        same=choose(self.g,self.first)
        with self.assertRaises(ValueError):confirm(same,token)

    def test_unknown_world_refused(self):
        with self.assertRaises(ValueError):choose(self.g,'nonexistent-world')

    def test_empty_world_refused(self):
        with self.assertRaises(ValueError):choose(self.g,'')

    def test_world_path_refused(self):
        with self.assertRaises(ValueError):choose(self.g,'C:\\\\user\\\\other.db')

    def test_nonstr_world_refused(self):
        with self.assertRaises(ValueError):choose(self.g,123)

    def test_long_world_refused(self):
        with self.assertRaises(ValueError):choose(self.g,'z'*129)

    def test_invalid_executive_cannot_be_selected(self):
        other=CommandGateway(self.store,self.second)
        with other.m.transaction():
            _,es=other.m.snapshot()
            person=es['player']
            person['state']['alive']=False
            other.m.save(person)
        options=catalog(self.g)
        second=next(w for w in options['worlds'] if w['world_id']==self.second)
        self.assertFalse(second['selectable'])
        with self.assertRaises(ValueError):choose(self.g,self.second)

    def test_only_current_db_worlds(self):
        outside=WorldStore(':memory:')
        self.addCleanup(outside.close)
        wid=create_scenario(outside,'Outside')
        with self.assertRaises(ValueError):choose(self.g,wid)

    def test_separate_world_time_progress(self):
        confirm(self.g,draft(self.g,'1日進めて')['proposal']['token'])
        other=choose(self.g,self.second)
        self.assertEqual(other.context()['date'],'1985-01-01')
        self.assertEqual(self.g.context()['date'],'1985-01-02')

    def test_other_world_has_no_dialogue_history(self):
        self.assertEqual(recent_history(choose(self.g,self.second),'advisor')['messages'],[])

    def test_independent_contact_scopes(self):
        self.g.m.hire('wu',0,'alpha-wu')
        self.assertIn('wu',[p['speaker_id'] for p in directory(self.g)['people']])
        second=choose(self.g,self.second)
        self.assertNotIn('wu',[p['speaker_id'] for p in directory(second)['people']])

    def test_ui_has_world_selector(self):
        self.assertIn('id="world-select"',page_html())

    def test_ui_marks_pending_approval_invalidation(self):
        self.assertIn('旧世界の未承認指示は失効',page_html())

    def test_ui_updates_contacts_after_switch(self):
        self.assertIn("await initialize('advisor')",page_html())

    def test_ui_disables_switch_during_inflight_requests(self):
        self.assertIn('worldSwitching||orderBusy||backupBusy||worldCount<2',page_html())

    def test_ui_safe_world_name(self):
        self.assertIn('option=el(',page_html())
        self.assertIn('textContent',page_html())


class SaveHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            cls.port=sock.getsockname()[1]
        cls.base='http://127.0.0.1:'+str(cls.port)
        cls.client=request.build_opener(request.ProxyHandler({}))
        cls.process=subprocess.Popen([
            sys.executable,'-X','utf8','-u',str(ROOT/'run_dashboard.py'),
            '--demo','--port',str(cls.port)],cwd=str(ROOT),
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if cls.process.poll() is not None:
                    raise RuntimeError('Local dashboard stopped')
                try:
                    with cls.client.open(cls.base+'/api/worlds',timeout=.4) as response:
                        if response.status==200:return
                except (error.URLError,TimeoutError,OSError):
                    time.sleep(.06)
            raise RuntimeError('World selector API unavailable')
        except BaseException:
            cls.process.terminate()
            cls.process.wait(timeout=5)
            raise

    @classmethod
    def tearDownClass(cls):
        cls.process.terminate()
        try:cls.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.process.kill()
            cls.process.wait(timeout=5)

    def ask(self,path,data=None,headers=None):
        hdr={'Content-Type':'application/json','X-JP-Chat':'1'}
        hdr.update(headers or {})
        body=json.dumps(data).encode('utf-8') if data is not None else None
        req=request.Request(self.base+path,data=body,
            headers=hdr,method='POST' if data is not None else 'GET')
        try:
            with self.client.open(req,timeout=5) as reply:
                return reply.status,json.load(reply)
        except error.HTTPError as exc:
            return exc.code,json.load(exc)

    def test_http_world_list(self):
        status,body=self.ask('/api/worlds')
        self.assertEqual(status,200)
        self.assertEqual(len(body['worlds']),1)
        self.assertEqual(body['worlds'][0]['world_id'],body['selected_world_id'])

    def test_http_switch_same_world(self):
        status,worlds=self.ask('/api/worlds')
        target=worlds['selected_world_id']
        status,result=self.ask('/api/worlds/select',{'world_id':target})
        self.assertEqual(status,200)
        self.assertTrue(result['expired_previous_approvals'])

    def test_http_invalid_world_is_rejected(self):
        before=self.ask('/api/worlds')[1]['selected_world_id']
        status,_=self.ask('/api/worlds/select',{'world_id':'unknown'})
        self.assertEqual(status,400)
        self.assertEqual(before,self.ask('/api/worlds')[1]['selected_world_id'])

    def test_http_origin_gate(self):
        status,_=self.ask('/api/worlds/select',
            {'world_id':'any'},{'Origin':'https://example.invalid'})
        self.assertEqual(status,403)

    def test_http_no_path_selection(self):
        status,_=self.ask('/api/worlds/select',{'path':'other.db'})
        self.assertEqual(status,400)

    def test_http_old_token_expires_even_same_world(self):
        status,proposal=self.ask('/api/orders/propose',{'instruction':'1日進めて'})
        self.assertEqual(status,200)
        token=proposal['proposal']['token']
        selected=self.ask('/api/worlds')[1]['selected_world_id']
        status,_=self.ask('/api/worlds/select',{'world_id':selected})
        self.assertEqual(status,200)
        status,_=self.ask('/api/orders/confirm',{'token':token})
        self.assertEqual(status,400)

    def test_http_switch_does_not_advance_time(self):
        before=self.ask('/api/overview')[1]['date']
        selected=self.ask('/api/worlds')[1]['selected_world_id']
        self.assertEqual(self.ask('/api/worlds/select',
                                  {'world_id':selected})[0],200)
        self.assertEqual(before,self.ask('/api/overview')[1]['date'])
