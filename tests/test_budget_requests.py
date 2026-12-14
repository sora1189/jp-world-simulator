import json
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.department_plans import DepartmentPlans
from jp_core.budget_requests import BudgetRequests


class Model:
    def generate(self, question, context, system, validator):
        return json.dumps({'choice': context['available_plans'][0]['id'],
                           'reason': '研究のため', 'steps': ['材料を調達する']},
                          ensure_ascii=False)


class BudgetRequestsTest(unittest.TestCase):
    def setUp(self):
        self.store = WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.g = CommandGateway(self.store, create_scenario(self.store, 'budget'))
        self.b = BudgetRequests(self.g)

    def hire(self, person, dept):
        self.g.m.hire(person, 0, 'hire-' + person)
        self.g.m.appoint(person, dept)

    def research(self):
        self.hire('wu', 'dept_research')
        DepartmentPlans(self.g).propose(Model(), 'dept_research')

    def test_no_valid_plan_or_head_rejected(self):
        with self.assertRaises(ValueError):
            self.b.preview('dept_research')
        self.hire('wu', 'dept_research')
        with self.assertRaises(ValueError):
            self.b.preview('dept_research')

    def test_existing_cost_not_invented(self):
        self.research()
        before = self.g.fingerprint()
        p = self.b.preview('dept_research')
        self.assertEqual(p['estimated_cost_cents'], 600000)
        self.assertEqual(p['estimated_cost_usd'], '6000.00')
        self.assertTrue(p['affordable_at_preview'])
        self.assertEqual(p['source_plan_id'], self.b.plans.current('dept_research')['plan_id'])
        self.assertEqual(p['pricing_basis'], 'existing_deterministic_option')
        self.assertEqual(p['reservation_cents'], 0)
        self.assertEqual(before, self.g.fingerprint())

    def test_submit_and_approve_do_not_change_world(self):
        self.research()
        before = self.g.fingerprint()
        request = self.b.submit(self.b.preview('dept_research'))
        self.assertEqual(request['status'], 'pending')
        self.assertFalse(request['action_executed'])
        self.assertEqual(before, self.g.fingerprint())
        decided = self.b.decide(request['request_id'], 'approve', '研究用')
        self.assertEqual(decided['status'], 'approved')
        self.assertEqual(decided['reservation_cents'], 0)
        self.assertFalse(decided['action_executed'])
        self.assertEqual(before, self.g.fingerprint())
        self.assertFalse(self.g.pending)
        self.assertEqual(self.b.list()[0]['status'], 'approved')

    def test_reject_and_double_decision(self):
        self.research()
        request = self.b.submit(self.b.preview('dept_research'))
        self.assertEqual(self.b.decide(request['request_id'], 'reject')['status'], 'rejected')
        with self.assertRaises(ValueError):
            self.b.decide(request['request_id'], 'approve')

    def test_submit_deduplicates_even_after_decision(self):
        self.research()
        p = self.b.preview('dept_research')
        first = self.b.submit(p)
        self.b.decide(first['request_id'], 'reject')
        second = self.b.submit(p)
        self.assertEqual(second['status'], 'unchanged')
        self.assertEqual(second['request_id'], first['request_id'])
        self.assertEqual(len(self.b.list()), 1)

    def test_bad_scope_and_unpriced_drafts(self):
        self.research()
        self.hire('hammond', 'dept_finance')
        DepartmentPlans(self.g).propose(Model(), 'dept_finance')
        for scope in ('ingen', 'missing', 'hammond', 'dept_finance'):
            with self.assertRaises(ValueError):
                self.b.preview(scope)

    def test_changed_plan_becomes_stale(self):
        from jp_core.organization_memory import approve_note, propose_note
        self.research()
        request = self.b.submit(self.b.preview('dept_research'))
        approve_note(self.g, propose_note(self.g, 'dept_research', '安全基準を再確認する'))
        decision = self.b.decide(request['request_id'], 'approve')
        self.assertEqual(decision['status'], 'stale')
        self.assertEqual(self.b.list()[0]['status'], 'stale')

    def test_changed_head_becomes_stale(self):
        self.research()
        request = self.b.submit(self.b.preview('dept_research'))
        self.g.m.hire('hammond', 0, 'hammond')
        self.g.m.appoint('hammond', 'dept_research')
        self.assertEqual(self.b.decide(request['request_id'], 'approve')['status'], 'stale')

    def test_insufficient_funds_refuses_approval_without_effect(self):
        self.research()
        request = self.b.submit(self.b.preview('dept_research'))
        with self.g.m.transaction():
            w, es = self.g.m.snapshot()
            es['ingen']['state']['cash_cents'] = 0
            self.g.m.save(es['ingen'])
        before = self.g.fingerprint()
        with self.assertRaises(ValueError):
            self.b.decide(request['request_id'], 'approve')
        self.assertEqual(self.b.list()[0]['status'], 'pending')
        self.assertEqual(before, self.g.fingerprint())
        self.assertEqual(self.b.decide(request['request_id'], 'reject')['status'], 'rejected')

    def test_tampered_or_stale_preview_rejected(self):
        self.research()
        p = self.b.preview('dept_research')
        p['estimated_cost_cents'] = 1
        with self.assertRaises(ValueError):
            self.b.submit(p)
        p = self.b.preview('dept_research')
        self.g.m.receipt(10000, 'receipt-test', 'equity')
        with self.assertRaises(ValueError):
            self.b.submit(p)

    def test_world_isolation_and_invalid_inputs(self):
        self.research()
        request = self.b.submit(self.b.preview('dept_research'))
        other = BudgetRequests(CommandGateway(self.store, create_scenario(self.store, 'other')))
        self.assertEqual(other.list(), [])
        self.assertEqual(len(self.b.list('dept_research')), 1)
        for scope in ('ingen', 'missing'):
            with self.assertRaises(ValueError):
                self.b.list(scope)
        for limit in (0, 101, '1', True):
            with self.assertRaises(ValueError):
                self.b.list(limit=limit)
        for decision in ('accept', 'decline', '', 1, None):
            with self.assertRaises(ValueError):
                self.b.decide(request['request_id'], decision)
        with self.assertRaises(ValueError):
            self.b.decide(request['request_id'], 'approve', 'x'*301)

    def test_restart_and_date_alone_do_not_invalidate(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'world.db'
            store = WorldStore(path)
            try:
                wid = create_scenario(store, 'persisted')
                g = CommandGateway(store, wid)
                g.m.hire('wu', 0, 'wu')
                g.m.appoint('wu', 'dept_research')
                DepartmentPlans(g).propose(Model(), 'dept_research')
                b = BudgetRequests(g)
                request = b.submit(b.preview('dept_research'))
                g.m.advance(1)
            finally:
                store.close()
            store = WorldStore(path)
            try:
                b = BudgetRequests(CommandGateway(store, wid))
                self.assertEqual(b.list()[0]['status'], 'pending')
                self.assertEqual(b.decide(request['request_id'], 'approve')['status'], 'approved')
                self.assertEqual(b.list()[0]['status'], 'approved')
            finally:
                store.close()
