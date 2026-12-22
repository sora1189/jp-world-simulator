import json
import unittest

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.department_plans import DepartmentPlans, options, validate


class Model:
    def __init__(self):
        self.calls = 0

    def generate(self, text, context, system, validator):
        self.calls += 1
        assert 'non-executing proposal' in system
        raw = json.dumps({
            'choice': context['available_plans'][0]['id'],
            'reason': '部門目標のため',
            'steps': ['検討事項を整理する']
        }, ensure_ascii=False)
        validator(raw)
        return raw


class DepartmentPlansTest(unittest.TestCase):
    def setUp(self):
        self.store = WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.gateway = CommandGateway(self.store, create_scenario(self.store, 'dept plans'))
        self.plans = DepartmentPlans(self.gateway)

    def hire(self, pid, dept=None):
        self.gateway.m.hire(pid, 0, 'hire-' + pid)
        if dept:
            self.gateway.m.appoint(pid, dept)

    def test_all_departments_without_appointments_have_no_candidates(self):
        from jp_core.organization_goals import CATALOG
        before = self.gateway.fingerprint()
        for scope in CATALOG:
            if scope != 'ingen':
                data = options(self.gateway, scope)
                self.assertEqual(data['options'], [])
                self.assertIsNone(data['head_id'])
        self.assertEqual(before, self.gateway.fingerprint())

    def test_manual_goals_yield_draft_only_no_command(self):
        self.hire('hammond', 'dept_finance')
        data = self.plans.options('dept_finance')
        self.assertEqual(data['head_id'], 'hammond')
        self.assertEqual(len(data['options']), 1)
        row = data['options'][0]
        self.assertEqual(row['kind'], 'draft_only')
        self.assertEqual(row['goal_id'], 'finance_plan')
        self.assertNotIn('command', str(row))

    def test_research_uses_existing_authority_and_no_free_commands(self):
        self.hire('wu', 'dept_research')
        data = self.plans.options('dept_research')
        self.assertEqual(len(data['options']), 1)
        self.assertEqual(data['options'][0]['option']['command']['action'], 'buy_stock')
        self.assertEqual(data['options'][0]['option']['quantity'], 60)
        self.assertEqual(self.plans.options('dept_finance')['options'], [])

    def test_saved_proposal_dedup_and_no_execution(self):
        self.hire('hammond', 'dept_finance')
        model = Model()
        before = self.gateway.fingerprint()
        result = self.plans.propose(model, 'dept_finance')
        self.assertEqual(result['status'], 'proposed')
        self.assertEqual(self.plans.propose(model, 'dept_finance')['status'], 'unchanged')
        self.assertEqual(model.calls, 1)
        self.assertEqual(before, self.gateway.fingerprint())
        self.assertFalse(self.gateway.pending)
        self.assertFalse(self.plans.current('dept_finance')['stale'])
        self.assertEqual(len(self.plans.history('dept_finance')), 1)

    def test_head_change_revokes_current_and_invalidates_proposal(self):
        self.hire('wu', 'dept_research')
        self.hire('hammond')
        self.plans.propose(Model(), 'dept_research')
        self.gateway.m.appoint('hammond', 'dept_research')
        self.assertTrue(self.plans.current('dept_research')['stale'])
        class CheckingModel(Model):
            def generate(self, text, context, system, validator):
                assert context['speaker'] == 'ジョン・ハモンド'
                return super().generate(text, context, system, validator)
        self.assertEqual(self.plans.propose(CheckingModel(), 'dept_research')['plan']['head_id'], 'hammond')

    def test_change_during_generation_rejected(self):
        self.hire('wu', 'dept_research')
        g = self.gateway
        class Changed(Model):
            def generate(self, *args):
                raw = super().generate(*args)
                g.m.buy_stock('lab_supplies', 60, 10000, 'new-stock')
                return raw
        with self.assertRaises(ValueError):
            self.plans.propose(Changed(), 'dept_research')
        self.assertEqual(self.plans.history('dept_research'), [])

    def test_none_and_validation(self):
        self.hire('hammond', 'dept_finance')
        class NoneModel:
            def generate(self, *args):
                return '{"choice":"none","reason":"検討中","steps":[]}'
        self.assertEqual(self.plans.propose(NoneModel(), 'dept_finance')['status'], 'no_recommendation')
        self.assertEqual(self.plans.propose(None, 'dept_finance')['status'], 'unchanged')
        bad = [
            '{"choice":"wrong","reason":"x","steps":["y"]}',
            '{"choice":"x","reason":"x","steps":[]}',
            '{"choice":"x","choice":"x","reason":"x","steps":["x"]}',
            '{"choice":"none","reason":"x","steps":["x"]}',
        ]
        for raw in bad:
            with self.assertRaises(ValueError):
                validate(raw, {'x'})

    def test_world_scope_and_invalid_inputs(self):
        self.hire('hammond', 'dept_finance')
        self.plans.propose(Model(), 'dept_finance')
        other = CommandGateway(self.store, create_scenario(self.store, 'another'))
        self.assertEqual(DepartmentPlans(other).history('dept_finance'), [])
        for bad in ('ingen', 'wu', 'missing'):
            with self.assertRaises(ValueError):
                self.plans.options(bad)
        for limit in (0, 101, True, '1'):
            with self.assertRaises(ValueError):
                self.plans.history('dept_finance', limit)

    def test_notes_only_authorized_head_affect_signature(self):
        from jp_core.organization_memory import approve_note, propose_note
        self.hire('hammond', 'dept_finance')
        self.plans.propose(Model(), 'dept_finance')
        approve_note(self.gateway, propose_note(self.gateway, 'dept_finance', '資金計画を調査する'))
        self.assertTrue(self.plans.current('dept_finance')['stale'])
        self.assertEqual(self.plans.propose(Model(), 'dept_finance')['status'], 'proposed')

    def test_date_alone_does_not_invalidate_current(self):
        self.hire('hammond', 'dept_finance')
        self.plans.propose(Model(), 'dept_finance')
        self.gateway.m.advance(1)
        self.assertFalse(self.plans.current('dept_finance')['stale'])
        self.assertEqual(self.plans.propose(None, 'dept_finance')['status'], 'unchanged')
