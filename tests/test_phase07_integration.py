"""07-03F: offline integration tests for the 07-03A-E organization lifecycle.

All fixtures use disposable worlds. No saved gameplay database, Gemini API or
external service is ever opened.
"""
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.organization_goals import OrganizationGoals
from jp_core.department_plans import DepartmentPlans
from jp_core.work_allocation import WorkAllocation
from jp_core.department_requests import DepartmentRequests
from jp_core.budget_requests import BudgetRequests


class FixedModel:
    def __init__(self):
        self.calls = 0

    def generate(self, question, context, system, validator):
        import json
        self.calls += 1
        assert 'non-executing proposal' in system
        raw = json.dumps({
            'choice': context['available_plans'][0]['id'],
            'reason': '研究目標の達成に必要な検討',
            'steps': ['研究資材調達の条件を整理する',
                      '関係部門に必要条件を確認する'],
        }, ensure_ascii=False)
        validator(raw)
        return raw


class Phase07IntegrationTest(unittest.TestCase):
    def setUp(self):
        self.store = WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.g = CommandGateway(self.store, create_scenario(self.store, '07-03F disposable'))
        self.org = OrganizationGoals(self.g)
        self.plans = DepartmentPlans(self.g)
        self.allocation = WorkAllocation(self.g)
        self.requests = DepartmentRequests(self.g)
        self.budgets = BudgetRequests(self.g)

    def hire(self, person, department=None):
        self.g.m.hire(person, 0, 'phase07-hire-' + person)
        if department:
            self.g.m.appoint(person, department)

    def research_plan(self):
        self.hire('wu', 'dept_research')
        model = FixedModel()
        p = self.plans.propose(model, 'dept_research')
        self.assertEqual(p['status'], 'proposed')
        self.assertEqual(model.calls, 1)
        return p

    def test_full_lifecycle_without_cash_inventory_or_research_changes(self):
        self.research_plan()
        self.hire('hammond', 'dept_finance')
        before = self.g.fingerprint()
        inventory = dict(self.g.context()['inventory'])
        money = self.g.context()['cash_cents']

        goals = self.org.view('dept_research')
        self.assertEqual(goals['responsible_person_id'], 'wu')
        self.assertEqual(goals['goals'][0]['progress'], 0)
        self.assertEqual(len(self.org.visible('wu')), 2)
        self.assertEqual(len(self.org.visible('hammond')), 2)

        preview = self.allocation.preview('dept_research', 'step-1', 'wu')
        self.assertFalse(self.allocation.record(preview)['action_executed'])
        req = self.requests.send(
            self.requests.preview('dept_research', 'dept_finance', 'step-2'))
        self.assertFalse(req['action_executed'])
        self.assertEqual(self.requests.respond(req['request_id'], 'accept')['status'],
                         'accepted')
        budget = self.budgets.submit(self.budgets.preview('dept_research'))
        outcome = self.budgets.decide(budget['request_id'], 'approve', '検討を了承')
        self.assertEqual(outcome['status'], 'approved')
        self.assertFalse(outcome['action_executed'])
        self.assertEqual(outcome['reservation_cents'], 0)
        self.assertEqual(self.g.fingerprint(), before)
        self.assertEqual(self.g.context()['cash_cents'], money)
        self.assertEqual(self.g.context()['inventory'], inventory)
        self.assertFalse(self.g.pending)

    def test_unstaffed_recipient_remains_pending_then_receives(self):
        self.research_plan()
        req = self.requests.send(
            self.requests.preview('dept_research', 'dept_finance', 'step-1'))
        self.assertEqual(req['delivery'], 'awaiting_head')
        with self.assertRaises(ValueError):
            self.requests.respond(req['request_id'], 'accept')
        self.assertEqual(self.requests.list()[0]['status'], 'pending')
        self.hire('hammond', 'dept_finance')
        self.assertEqual(self.requests.respond(req['request_id'], 'accept')['status'],
                         'accepted')

    def test_head_replacement_invalidates_all_pending_reviews(self):
        self.research_plan()
        self.hire('hammond')
        self.hire('nedry', 'dept_finance')
        allocation = self.allocation.preview('dept_research', 'step-1', 'wu')
        req = self.requests.send(
            self.requests.preview('dept_research', 'dept_finance', 'step-1'))
        budget = self.budgets.submit(self.budgets.preview('dept_research'))
        self.g.m.appoint('hammond', 'dept_research')
        self.assertEqual(self.org.view('dept_research')['responsible_person_id'],
                         'hammond')
        self.assertEqual(len(self.org.visible('wu')), 1)
        self.assertEqual(self.allocation.options('dept_research')['status'],
                         'plan_required')
        with self.assertRaises(ValueError):
            self.allocation.record(allocation)
        self.assertEqual(self.requests.respond(req['request_id'], 'accept')['status'],
                         'stale')
        self.assertEqual(self.budgets.decide(budget['request_id'], 'approve')['status'],
                         'stale')

    def test_policy_note_change_invalidates_related_requests(self):
        from jp_core.organization_memory import propose_note, approve_note
        self.research_plan()
        allocation = self.allocation.preview('dept_research', 'step-1', 'wu')
        req = self.requests.send(
            self.requests.preview('dept_research', 'dept_finance', 'step-1'))
        budget = self.budgets.submit(self.budgets.preview('dept_research'))
        approve_note(self.g, propose_note(self.g, 'dept_research',
                                          '研究資材の品質条件を再検討'))
        self.assertTrue(self.plans.current('dept_research')['stale'])
        self.assertEqual(self.allocation.options('dept_research')['status'],
                         'plan_required')
        with self.assertRaises(ValueError):
            self.allocation.record(allocation)
        self.assertEqual(self.requests.respond(req['request_id'], 'decline')['status'],
                         'stale')
        self.assertEqual(self.budgets.decide(budget['request_id'], 'approve')['status'],
                         'stale')

    def test_insufficient_funds_cannot_approve_or_spend(self):
        self.research_plan()
        request = self.budgets.submit(self.budgets.preview('dept_research'))
        with self.g.m.transaction():
            _, entities = self.g.m.snapshot()
            entities['ingen']['state']['cash_cents'] = 0
            self.g.m.save(entities['ingen'])
        before = self.g.fingerprint()
        with self.assertRaises(ValueError):
            self.budgets.decide(request['request_id'], 'approve')
        self.assertEqual(self.budgets.list()[0]['status'], 'pending')
        self.assertEqual(self.g.fingerprint(), before)
        self.assertEqual(self.budgets.decide(request['request_id'], 'reject')['status'],
                         'rejected')

    def test_duplicate_records_and_double_decision_are_blocked(self):
        self.research_plan()
        alloc = self.allocation.preview('dept_research', 'step-1', 'wu')
        first = self.allocation.record(alloc)
        self.assertEqual(self.allocation.record(alloc)['record_id'],
                         first['record_id'])
        req_preview = self.requests.preview('dept_research', 'dept_finance', 'step-1')
        req = self.requests.send(req_preview)
        self.assertEqual(self.requests.send(req_preview)['request_id'],
                         req['request_id'])
        budget_preview = self.budgets.preview('dept_research')
        budget = self.budgets.submit(budget_preview)
        self.assertEqual(self.budgets.submit(budget_preview)['request_id'],
                         budget['request_id'])
        self.budgets.decide(budget['request_id'], 'approve')
        with self.assertRaises(ValueError):
            self.budgets.decide(budget['request_id'], 'approve')
        self.assertEqual(len(self.allocation.history('dept_research')), 1)
        self.assertEqual(len(self.requests.list()), 1)
        self.assertEqual(len(self.budgets.list()), 1)

    def test_separate_worlds_and_no_api_calls(self):
        self.research_plan()
        model = FixedModel()
        self.assertEqual(self.plans.propose(model, 'dept_research')['status'],
                         'unchanged')
        self.assertEqual(model.calls, 0)
        self.allocation.record(self.allocation.preview('dept_research', 'step-1', 'wu'))
        self.requests.send(
            self.requests.preview('dept_research', 'dept_finance', 'step-1'))
        self.budgets.submit(self.budgets.preview('dept_research'))
        other = CommandGateway(self.store, create_scenario(self.store, 'different'))
        self.assertEqual(WorkAllocation(other).history('dept_research'), [])
        self.assertEqual(DepartmentRequests(other).list(), [])
        self.assertEqual(BudgetRequests(other).list(), [])
        self.assertIsNone(DepartmentPlans(other).current('dept_research'))

    def test_sqlite_restart_and_date_progress_preserve_audit(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'phase07.db'
            store = WorldStore(path)
            try:
                wid = create_scenario(store, 'persisted')
                g = CommandGateway(store, wid)
                g.m.hire('wu', 0, 'wu')
                g.m.appoint('wu', 'dept_research')
                DepartmentPlans(g).propose(FixedModel(), 'dept_research')
                a = WorkAllocation(g)
                r = DepartmentRequests(g)
                b = BudgetRequests(g)
                a.record(a.preview('dept_research', 'step-1', 'wu'))
                sent = r.send(r.preview('dept_research', 'dept_finance', 'step-1'))
                budget = b.submit(b.preview('dept_research'))
                g.m.advance(1)
            finally:
                store.close()
            store = WorldStore(path)
            try:
                g = CommandGateway(store, wid)
                self.assertFalse(DepartmentPlans(g).current('dept_research')['stale'])
                self.assertEqual(len(WorkAllocation(g).history('dept_research')), 1)
                self.assertEqual(DepartmentRequests(g).list()[0]['request_id'],
                                 sent['request_id'])
                self.assertEqual(BudgetRequests(g).list()[0]['request_id'],
                                 budget['request_id'])
                self.assertEqual(BudgetRequests(g).decide(
                    budget['request_id'], 'approve')['status'], 'approved')
                self.assertEqual(DepartmentRequests(g).list()[0]['status'],
                                 'pending')
            finally:
                store.close()
