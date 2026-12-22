"""B-01: fail-closed Nublar operating permission, isolation and approval tests.

All tests use independent, disposable fictional SQLite worlds. They do not
certify physical power/fence safety, admit visitors, or call an external AI.
"""
import json
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib import error, request

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway, validate
from jp_core.ai import OfflineParser
from jp_core.park_operations import ParkOperations
from jp_core.power_grid import PowerGrid
from jp_core.containment import Containment, CHECKS
from jp_core.park_opening import ParkOpening
from jp_core.ui_dashboard import overview
from jp_core.release_diagnostics import inspect_release_world
from jp_core.ui_v02_reference import page_html

ROOT=Path(__file__).resolve().parents[1]


def ready_park(store,g,world_id):
    """Test-only explicit site setup, not a player-facing auto-construction."""
    with g.m.transaction():
        _,es=g.m.snapshot()
        for eid in ('power','control_room','east_dock','raptor_pen','visitor_center'):
            e=es[eid];e['state']['status']='active';g.m.save(e)
        site=es['nublar'];site['state']['land_rights']='leased';g.m.save(site)
    store.add_entity(world_id,'medical_station','facility','医療センター',
        definition={'location_id':'nublar','park_role':'care'},
        state={'status':'active'})
    g.m.hire('muldoon',0,'b01-test-hire')
    with g.m.transaction():
        _,es=g.m.snapshot()
        department=es['dept_security']
        department['state'].update(status='active',head_id='muldoon')
        g.m.save(department)
    power=PowerGrid(g)
    power.generator('power',500)
    for fid in ('control_room','east_dock','raptor_pen','visitor_center','medical_station'):
        power.connect(fid,'power',40)
    fencing=Containment(g)
    for check in CHECKS:
        fencing.record('raptor_pen',check,'pass','muldoon',
                       'B-01 disposable game-world inspection: '+check)


class OpeningTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.wid=create_scenario(self.store,'B-01 initial state')
        self.g=CommandGateway(self.store,self.wid)
        self.park=ParkOpening(self.g)

    def prepare(self):
        ready_park(self.store,self.g,self.wid)

    def propose(self,text='ヌブラル島を開園して'):
        return self.g.propose(OfflineParser().parse(text,self.g.context()))

    def approve(self,text='ヌブラル島を開園して'):
        proposal=self.propose(text)
        self.assertEqual(proposal['status'],'approval_required')
        return self.g.approve(proposal['token'])

    def test_new_world_has_no_permit(self):
        review=self.park.review()
        self.assertEqual(review['status'],'preopening')
        self.assertFalse(review['authorization_recorded'])
        self.assertFalse(review['visitor_admission_enabled'])

    def test_review_is_read_only_with_no_new_table(self):
        before=self.g.m.conn.total_changes
        self.park.review()
        self.assertEqual(before,self.g.m.conn.total_changes)
        self.assertFalse(self.park._table_exists())

    def test_initial_opening_is_approvable_with_warnings(self):
        result=self.propose()
        self.assertEqual(result['status'],'approval_required')
        self.assertTrue(result['preview']['override_required'])
        self.assertFalse(self.park._table_exists())

    def test_risky_opening_has_audited_override(self):
        r=self.propose()
        self.assertEqual(r['status'],'approval_required')
        self.assertIn('containment_review',r['preview']['opening_review']['risk_warnings'])
        result=self.g.approve(r['token'])
        self.assertTrue(result['result']['override_used'])
        review=self.park.review()
        self.assertEqual(review['status'],'authorized_with_warnings')
        self.assertTrue(review['authorization_recorded'])
        self.assertFalse(review['visitor_admission_enabled'])
        events=[x for x in self.store.get_events(self.wid)
                if x['event_type']=='park_opening_authorized']
        self.assertEqual(len(events),1)
        self.assertTrue(events[0]['payload']['override_used'])

    def test_initial_blocker_evidence_is_structured(self):
        review=self.park.review()
        self.assertIn('land_rights',review['missing_requirements'])
        self.assertIn('infrastructure',review['missing_requirements'])
        self.assertIn('power_planning',review['missing_requirements'])
        self.assertIn('containment_review',review['missing_requirements'])

    def test_sorna_opening_not_supported(self):
        with self.assertRaises(ValueError):
            self.park.review('sorna')
        with self.assertRaises(ValueError):
            validate('{"action":"park_open","args":{"site_id":"sorna"}}')

    def test_invalid_site_types_not_accepted(self):
        for site in (True,None,'','NUblar',0,[]):
            with self.assertRaises(ValueError):
                self.park.review(site)

    def test_offline_parser_accepts_open_and_close(self):
        parser=OfflineParser()
        self.assertEqual(json.loads(parser.parse('ヌブラル島を開園して',self.g.context()))['action'],'park_open')
        self.assertEqual(json.loads(parser.parse('ヌブラル島を休園して',self.g.context()))['action'],'park_close')

    def test_open_close_are_mutations_not_reports(self):
        for action in ('park_open','park_close'):
            result=validate(json.dumps({'action':action,'args':{'site_id':'nublar'}}))
            self.assertEqual(result['action'],action)

    def test_ready_fixture_only_satisfies_planning_rules(self):
        self.prepare()
        r=self.park.review()
        self.assertEqual(r['missing_requirements'],[])
        self.assertTrue(r['can_authorize'])
        self.assertFalse(r['actual_fence_safety_verified'])
        self.assertFalse(r['actual_electrical_safety_verified'])
        self.assertFalse(r['public_safety_certification'])

    def test_all_active_critical_loads_are_required(self):
        self.prepare()
        PowerGrid(self.g).disconnect('visitor_center')
        r=self.park.review()
        self.assertIn('power_planning',r['missing_requirements'])
        self.assertIn('visitor_center',next(x for x in r['checks'] if x['id']=='power_planning')['evidence']['active_facility_loads_missing_or_unusable'])

    def test_overloaded_source_blocks_opening(self):
        self.prepare()
        PowerGrid(self.g).generator('power',1)
        self.assertTrue(self.park.review()['can_authorize'])

    def test_inactive_power_blocks_opening(self):
        self.prepare()
        with self.g.m.transaction():
            _,es=self.g.m.snapshot()
            e=es['power'];e['state']['status']='building';self.g.m.save(e)
        self.assertTrue(self.park.review()['can_authorize'])

    def test_expired_fence_inspection_blocks_opening(self):
        self.prepare()
        self.g.m.advance(8)
        self.assertIn('containment_review',self.park.review()['missing_requirements'])

    def test_security_head_loss_blocks_opening(self):
        self.prepare()
        with self.g.m.transaction():
            _,es=self.g.m.snapshot()
            e=es['muldoon'];e['state']['alive']=False;self.g.m.save(e)
        self.assertIn('infrastructure',self.park.review()['missing_requirements'])

    def test_preview_does_not_change_world(self):
        self.prepare()
        before=self.g.m.conn.total_changes
        result=self.propose()
        self.assertEqual(result['status'],'approval_required')
        self.assertFalse(self.park.review()['authorization_recorded'])
        self.assertEqual(before,self.g.m.conn.total_changes)

    def test_proposal_contains_transparent_review(self):
        self.prepare()
        r=self.propose()
        self.assertIn('opening_review',r['preview'])
        self.assertTrue(r['preview']['opening_review']['can_authorize'])
        self.assertFalse(r['preview']['opening_review']['visitor_admission_enabled'])

    def test_reject_proposal_does_not_authorize(self):
        self.prepare()
        r=self.propose()
        self.g.reject(r['token'])
        self.assertFalse(self.park.review()['authorization_recorded'])

    def test_confirm_records_world_specific_authorization(self):
        self.prepare()
        r=self.approve()
        self.assertEqual(r['action'],'park_open')
        self.assertEqual(r['result']['status'],'authorized')
        review=self.park.review()
        self.assertTrue(review['authorization_recorded'])
        self.assertEqual(review['status'],'authorized_planning_only')
        self.assertFalse(review['visitor_admission_enabled'])
        self.assertEqual(len([x for x in self.store.get_events(self.wid)
                              if x['event_type']=='park_opening_authorized']),1)

    def test_token_is_one_use(self):
        self.prepare()
        candidate=self.propose()
        self.g.approve(candidate['token'])
        with self.assertRaises(ValueError):
            self.g.approve(candidate['token'])

    def test_repeated_authorization_is_blocked(self):
        self.prepare()
        self.approve()
        result=self.propose()
        self.assertEqual(result['status'],'blocked')
        self.assertEqual(len([x for x in self.store.get_events(self.wid)
                              if x['event_type']=='park_opening_authorized']),1)

    def test_inspection_revocation_between_preview_and_approval_blocks(self):
        self.prepare()
        r=self.propose()
        PowerGrid(self.g).generator('power',1)
        with self.assertRaises(ValueError):
            self.g.approve(r['token'])
        self.assertFalse(self.park.review()['authorization_recorded'])

    def test_changed_review_can_be_reproposed_and_force_opened(self):
        self.prepare()
        old=self.propose()
        PowerGrid(self.g).generator('power',1)
        with self.assertRaises(ValueError):
            self.g.approve(old['token'])
        new=self.propose()
        self.assertIn('power_planning',new['preview']['opening_review']['risk_warnings'])
        self.assertTrue(self.g.approve(new['token'])['result']['override_used'])

    def test_mutating_returned_preview_cannot_bypass_review_check(self):
        self.prepare()
        proposal=self.propose()
        PowerGrid(self.g).generator('power',1)
        proposal['preview']['opening_review'].update(self.park.review())
        with self.assertRaises(ValueError):
            self.g.approve(proposal['token'])
        self.assertFalse(self.park.review()['authorization_recorded'])

    def test_authorized_park_suspends_when_readiness_degrades(self):
        self.prepare()
        self.approve()
        PowerGrid(self.g).generator('power',1)
        review=self.park.review()
        self.assertEqual(review['status'],'authorized_with_warnings')
        self.assertFalse(review['visitor_admission_enabled'])
        self.assertFalse(review['can_authorize'])

    def test_close_requires_existing_authorization(self):
        result=self.propose('ヌブラル島を休園して')
        self.assertEqual(result['status'],'blocked')

    def test_close_and_reauthorize_are_audited(self):
        self.prepare()
        self.approve()
        closed=self.approve('ヌブラル島を休園して')
        self.assertEqual(closed['result']['status'],'closed')
        self.assertFalse(self.park.review()['authorization_recorded'])
        self.assertEqual(self.park.review()['status'],'closed')
        self.approve()
        self.assertTrue(self.park.review()['authorization_recorded'])
        self.assertEqual(len([x for x in self.store.get_events(self.wid)
                              if x['event_type']=='park_opening_closed']),1)

    def test_no_unapproved_visitors_or_tourism_revenue(self):
        self.prepare()
        before=self.g.context()['cash_cents']
        self.approve()
        after=self.g.context()['cash_cents']
        self.assertEqual(after,before)
        self.assertFalse(self.park.review()['tourism_income_enabled'])
        self.assertFalse(overview(self.g)['visitor_admission_enabled'])

    def test_park_operations_and_ui_show_authorization(self):
        self.prepare()
        self.approve()
        self.assertTrue(ParkOperations(self.g).site('nublar')['opening_authorized'])
        self.assertTrue(overview(self.g)['opening_authorized'])
        self.assertFalse(overview(self.g)['sites'][1]['opening_authorized'])

    def test_release_qa_passes_but_public_ready_remains_false(self):
        self.prepare()
        self.approve()
        r=inspect_release_world(self.g)
        self.assertEqual(r['diagnostic_status'],'pass')
        self.assertFalse(r['public_release_ready'])

    def test_separate_world_does_not_inherit_permission(self):
        self.prepare()
        self.approve()
        second=create_scenario(self.store,'independent world')
        other=ParkOpening(CommandGateway(self.store,second)).review()
        self.assertFalse(other['authorization_recorded'])

    def test_world_date_and_inspection_evidence_from_current_save(self):
        self.prepare()
        self.approve()
        today=self.g.context()['date']
        self.assertEqual(self.park.review()['authorization_date'],today)
        self.assertEqual(self.park.review()['date'],today)

    def test_rollback_if_authority_revoked_before_confirm(self):
        self.prepare()
        r=self.propose()
        with self.g.m.transaction():
            _,es=self.g.m.snapshot()
            p=es['player'];p['state']['alive']=False;self.g.m.save(p)
        with self.assertRaises(ValueError):
            self.g.approve(r['token'])
        self.assertFalse(self.park._table_exists())

    def test_save_persists_after_reopen(self):
        with tempfile.TemporaryDirectory() as td:
            path=str(Path(td)/'save.db')
            st=WorldStore(path)
            wid=create_scenario(st,'persist B01')
            try:
                g=CommandGateway(st,wid)
                ready_park(st,g,wid)
                p=g.propose(OfflineParser().parse('ヌブラル島を開園して',g.context()))
                g.approve(p['token'])
            finally:
                st.close()
            st=WorldStore(path)
            try:
                g=CommandGateway(st,wid)
                self.assertTrue(ParkOpening(g).review()['authorization_recorded'])
                self.assertTrue(overview(g)['opening_authorized'])
            finally:
                st.close()


class OpeningUiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html=page_html()

    def test_events_tab_has_opening_review(self):
        self.assertIn("ヌブラル島の開園審査",self.html)
        self.assertIn("api('/api/park/opening')",self.html)

    def test_opening_button_uses_order_proposal(self):
        self.assertIn("'ヌブラル島を開園して'",self.html)
        self.assertIn("V('v-order-form').requestSubmit()",self.html)

    def test_close_button_uses_order_proposal(self):
        self.assertIn("'ヌブラル島を休園して'",self.html)
        self.assertIn("openingData.can_close",self.html)

    def test_execution_narrative_does_not_claim_visitor_admission(self):
        self.assertIn("来園者の受け入れ・観光収益はまだ始まりません",self.html)
        self.assertNotIn("autoOpenPark()",self.html)


class OpeningHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));cls.port=sock.getsockname()[1]
        cls.base='http://127.0.0.1:'+str(cls.port)
        cls.client=request.build_opener(request.ProxyHandler({}))
        cls.proc=subprocess.Popen(
            [sys.executable,'-X','utf8','-u',str(ROOT/'run_dashboard.py'),
             '--demo','--port',str(cls.port)],
            cwd=str(ROOT),stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if cls.proc.poll() is not None:raise RuntimeError('B01 server stopped')
                try:
                    with cls.client.open(cls.base+'/api/park/opening',timeout=.3) as response:
                        if response.status==200:return
                except (error.URLError,TimeoutError,OSError):
                    time.sleep(.06)
            raise RuntimeError('B01 server not ready')
        except BaseException:
            cls.proc.terminate();cls.proc.wait(timeout=5);raise

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:cls.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:cls.proc.kill();cls.proc.wait(timeout=5)

    def get(self,path):
        with self.client.open(self.base+path,timeout=5) as r:
            return r.status,json.loads(r.read().decode('utf-8'))

    def post(self,path,payload):
        data=json.dumps(payload,ensure_ascii=False).encode('utf-8')
        req=request.Request(self.base+path,data=data,method='POST',
            headers={'Content-Type':'application/json','X-JP-Chat':'1'})
        with self.client.open(req,timeout=5) as r:
            return r.status,json.loads(r.read().decode('utf-8'))

    def test_readonly_opening_review_route_exists(self):
        status,r=self.get('/api/park/opening')
        self.assertEqual(status,200)
        self.assertEqual(r['site_id'],'nublar')
        self.assertTrue(r['can_authorize'])

    def test_initial_open_instruction_requires_approval(self):
        before=self.get('/api/overview')[1]['date']
        status,r=self.post('/api/orders/propose',
                           {'instruction':'ヌブラル島を開園して'})
        self.assertEqual(status,200)
        self.assertEqual(r['proposal']['status'],'approval_required')
        self.assertEqual(before,self.get('/api/overview')[1]['date'])

    def test_reading_review_never_mutates(self):
        before=self.get('/api/overview')[1]
        for _ in range(3):self.get('/api/park/opening')
        after=self.get('/api/overview')[1]
        self.assertEqual(before,after)
