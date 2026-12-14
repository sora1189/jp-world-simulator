"""Phase 07-04 acceptance: scheduler lifecycle, permissions, inbox, persistence."""
import json
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.department_plans import DepartmentPlans
from jp_core.department_requests import DepartmentRequests
from jp_core.budget_requests import BudgetRequests
from jp_core.organization_scheduler import OrganizationScheduler


class FixedModel:
    def generate(self, prompt, context, system, validator):
        raw = json.dumps({
            'choice': context['available_plans'][0]['id'],
            'reason': '資源配分を検討する',
            'steps': ['調達リストを整える', '予算条件を確認する'],
        }, ensure_ascii=False)
        validator(raw)
        return raw


class OrganizationSchedulerTest(unittest.TestCase):
    def setUp(self):
        self.store = WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.g = CommandGateway(self.store, create_scenario(self.store, 'scheduler'))
        self.scheduler = OrganizationScheduler(self.g)

    def staff_and_plan(self):
        self.g.m.hire('wu', 0, 'wu')
        self.g.m.appoint('wu', 'dept_research')
        DepartmentPlans(self.g).propose(FixedModel(), 'dept_research')

    def test_default_off_and_read_only_inbox(self):
        before = self.g.fingerprint()
        status = self.scheduler.status()
        self.assertFalse(status['enabled'])
        self.assertIsNone(status['next_review_date'])
        inbox = self.scheduler.inbox()
        self.assertTrue(any(x['category'] == 'department_head_required' for x in inbox['items']))
        self.assertTrue(all(x['review_only'] for x in inbox['items']))
        self.assertEqual(before, self.g.fingerprint())
        self.assertEqual(self.scheduler.history(), [])

    def test_enable_disable_and_idempotent_settings(self):
        result = self.scheduler.set_enabled(True)
        self.assertEqual(result['next_review_date'], '1985-01-08')
        self.assertTrue(result['enabled'])
        self.assertTrue(self.scheduler.set_enabled(True)['enabled'])
        self.assertEqual(self.scheduler.tick()['status'], 'not_due')
        self.assertFalse(self.scheduler.set_enabled(False)['enabled'])
        self.assertEqual(self.scheduler.tick()['status'], 'disabled')
        self.assertEqual(len([e for e in self.store.get_events(self.g.m.world_id)
                              if e['event_type'] == 'organization_schedule_setting']), 2)

    def test_weekly_automatic_review_during_advance(self):
        self.scheduler.set_enabled(True)
        cash = self.g.context()['cash_cents']
        result = self.g.m.advance(7)
        self.assertEqual(result['advanced_days'], 7)
        history = self.scheduler.history()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]['game_date'], '1985-01-08')
        self.assertFalse(history[0]['action_executed'])
        self.assertEqual(history[0]['api_calls'], 0)
        self.assertEqual(self.scheduler.status()['next_review_date'], '1985-01-15')
        # Cash decreases only because existing daily payroll/operations runs.
        self.assertLess(self.g.context()['cash_cents'], cash)
        self.assertEqual(self.scheduler.tick()['status'], 'not_due')
        self.assertEqual(len(self.scheduler.history()), 1)

    def test_weekly_reviews_continue_without_duplicate(self):
        self.scheduler.set_enabled(True)
        self.g.m.advance(21)
        history = self.scheduler.history()
        self.assertEqual([x['game_date'] for x in history],
                         ['1985-01-22', '1985-01-15', '1985-01-08'])
        self.assertEqual(self.scheduler.status()['next_review_date'], '1985-01-29')

    def test_inbox_prioritizes_pending_budget_and_coordination(self):
        self.staff_and_plan()
        request = DepartmentRequests(self.g).send(
            DepartmentRequests(self.g).preview('dept_research', 'dept_finance', 'step-1'))
        budget = BudgetRequests(self.g).submit(BudgetRequests(self.g).preview('dept_research'))
        rows = self.scheduler.inbox()['items']
        self.assertTrue(any(x['category'] == 'coordination_waiting_for_head'
                            and x['reference'] == request['request_id'] for x in rows))
        self.assertTrue(any(x['category'] == 'budget_decision_required'
                            and x['reference'] == budget['request_id'] for x in rows))
        self.assertEqual([x['priority'] for x in rows],
                         sorted([x['priority'] for x in rows], reverse=True))
        self.assertFalse(self.scheduler.inbox()['action_executed'])

    def test_inbox_updates_after_explicit_responses(self):
        self.staff_and_plan()
        req_api = DepartmentRequests(self.g)
        req = req_api.send(req_api.preview('dept_research', 'dept_finance', 'step-1'))
        budgets = BudgetRequests(self.g)
        bid = budgets.submit(budgets.preview('dept_research'))['request_id']
        self.g.m.hire('hammond', 0, 'hammond')
        self.g.m.appoint('hammond', 'dept_finance')
        self.assertTrue(any(x['category'] == 'coordination_response_required'
                            for x in self.scheduler.inbox()['items']))
        req_api.respond(req['request_id'], 'accept')
        budgets.decide(bid, 'approve')
        categories = [x['category'] for x in self.scheduler.inbox()['items']]
        self.assertNotIn('coordination_response_required', categories)
        self.assertNotIn('budget_decision_required', categories)

    def test_inbox_marks_stale_plan_and_requests(self):
        self.staff_and_plan()
        requests = DepartmentRequests(self.g)
        requests.send(requests.preview('dept_research', 'dept_finance', 'step-1'))
        budgets = BudgetRequests(self.g)
        budgets.submit(budgets.preview('dept_research'))
        self.g.m.hire('hammond', 0, 'hammond')
        self.g.m.appoint('hammond', 'dept_research')
        categories = [x['category'] for x in self.scheduler.inbox()['items']]
        self.assertIn('department_plan_review', categories)
        self.assertIn('budget_recheck', categories)
        # Recipient has no head so pending coordination remains a waiting notification.
        self.assertIn('coordination_waiting_for_head', categories)

    def test_reject_invalid_controls_and_limits(self):
        for value in (None, 1, 'yes'):
            with self.assertRaises(ValueError):
                self.scheduler.set_enabled(value)
        for value in (0, 101, True, '30'):
            with self.assertRaises(ValueError):
                self.scheduler.inbox(value)
            with self.assertRaises(ValueError):
                self.scheduler.history(value)

    def test_save_reload_and_world_isolation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'scheduler.db'
            store = WorldStore(path)
            try:
                wid = create_scenario(store, 'primary')
                other = create_scenario(store, 'other')
                one = OrganizationScheduler(CommandGateway(store, wid))
                one.set_enabled(True)
                one.g.m.advance(7)
                self.assertEqual(len(one.history()), 1)
                second = OrganizationScheduler(CommandGateway(store, other))
                self.assertFalse(second.status()['enabled'])
                self.assertEqual(second.history(), [])
            finally:
                store.close()
            store = WorldStore(path)
            try:
                one = OrganizationScheduler(CommandGateway(store, wid))
                self.assertTrue(one.status()['enabled'])
                self.assertEqual(len(one.history()), 1)
                self.assertEqual(one.status()['next_review_date'], '1985-01-15')
                self.assertFalse(OrganizationScheduler(CommandGateway(store, other)).status()['enabled'])
            finally:
                store.close()
