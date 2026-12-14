import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from jp_core.commands import CommandGateway
from jp_core.dialogue import converse, interview, speaker_context
from jp_core.organization_goals import OrganizationGoals, RESEARCH_PROJECTS
from jp_core.organization_memory import approve_note, propose_note
from jp_core.plans import Plans
from jp_core.scenario import create_scenario
from jp_core.world import WorldStore


class OrganizationGoalsTest(unittest.TestCase):
    def setUp(self):
        self.store = WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.g = CommandGateway(self.store, create_scenario(self.store, 'organization goals'))
        self.goals = OrganizationGoals(self.g)

    def hire(self, person, department=None):
        self.g.m.hire(person, 0, 'hire-' + person)
        if department:
            self.g.m.appoint(person, department)

    def change(self, entity_id, **state):
        with self.g.m.transaction():
            entity = self.g.m.snapshot()[1][entity_id]
            entity['state'].update(state)
            self.g.m.save(entity)

    def research(self):
        return self.goals.view('dept_research')['goals'][0]

    def test_catalog_hierarchy_and_read_only_listing(self):
        before = self.g.fingerprint()
        events = self.store.get_events(self.g.m.world_id)
        schema = list(self.store.connection.execute('SELECT name,sql FROM sqlite_master'))
        views = self.goals.list()
        self.assertEqual(len(views), 10)
        company_ids = {g['goal_id'] for g in views[0]['goals']}
        for department in views[1:]:
            for goal in department['goals']:
                self.assertEqual(goal['parent_goal']['scope'], 'ingen')
                self.assertIn(goal['parent_goal']['goal_id'], company_ids)
                self.assertEqual(goal['status'], 'blocked')
        self.assertEqual(before, self.g.fingerprint())
        self.assertEqual(events, self.store.get_events(self.g.m.world_id))
        self.assertEqual(schema, list(self.store.connection.execute('SELECT name,sql FROM sqlite_master')))

    def test_unestablished_department_is_not_activated(self):
        goal = self.goals.view('dept_care')['goals'][0]
        self.assertIsNone(goal['progress'])
        self.assertEqual(goal['status'], 'blocked')
        self.assertIn('department_not_active', goal['blocked_reasons'])
        self.goals.review('dept_care')
        self.assertEqual(self.g.m.snapshot()[1]['dept_care']['state']['status'], 'not_established')

    def test_actual_appointment_and_research_evidence(self):
        self.assertIn('responsible_person_unavailable', self.research()['blocked_reasons'])
        self.hire('hammond', 'dept_research')
        self.assertEqual(self.goals.view('dept_research')['responsible_person_id'], 'hammond')
        self.assertEqual(self.research()['status'], 'active')
        self.g.m.start_project('research_specimen', 1, 500000, 3)
        self.g.m.advance(1)
        goal = self.research()
        self.assertEqual(goal['progress'], 16)
        self.assertEqual(goal['evidence'], {'completed_projects': 1, 'total_projects': 6})

    def test_completion_does_not_complete_parent_goal(self):
        self.hire('wu', 'dept_research')
        for project in RESEARCH_PROJECTS:
            self.change(project, status='completed')
        self.assertEqual(self.research()['status'], 'achieved')
        self.assertEqual(self.research()['progress'], 100)
        for goal in self.goals.view('ingen')['goals']:
            self.assertEqual(goal['status'], 'unmeasured')
            self.assertIsNone(goal['progress'])

    def test_unrelated_research_does_not_change_denominator(self):
        self.hire('wu', 'dept_research')
        self.store.add_entity(self.g.m.world_id, 'unrelated', 'research', '別研究', state={'status': 'completed'})
        self.assertEqual(self.research()['evidence'], {'completed_projects': 0, 'total_projects': 6})

    def test_missing_evidence_is_not_zero_or_success(self):
        self.hire('wu', 'dept_research')
        with self.store.connection:
            self.store.connection.execute('DELETE FROM entities WHERE world_id=? AND entity_id=?',
                                          (self.g.m.world_id, RESEARCH_PROJECTS[-1]))
        goal = self.research()
        self.assertTrue(goal['evidence_missing'])
        self.assertIsNone(goal['progress'])
        self.assertEqual(goal['status'], 'unmeasured')

    def test_notes_do_not_prove_goal_completion(self):
        self.hire('nedry', 'dept_finance')
        approve_note(self.g, propose_note(self.g, 'dept_finance', '資金計画はすべて完了した。'))
        goal = self.goals.view('dept_finance')['goals'][0]
        self.assertEqual(goal['status'], 'unmeasured')
        self.assertIsNone(goal['progress'])
        self.assertNotIn('evidence', goal)

    def test_unavailable_head_blocks_but_preserves_completed_evidence(self):
        self.hire('wu', 'dept_research')
        self.change('research_specimen', status='completed')
        self.change('wu', employment='inactive')
        self.assertEqual(self.research()['status'], 'blocked')
        self.assertEqual(self.research()['progress'], 16)
        self.assertIsNone(self.goals.view('dept_research')['responsible_person_id'])
        self.change('wu', employment='active', alive=False)
        self.assertEqual(self.research()['status'], 'blocked')

    def test_inactive_company_blocks_department_goals(self):
        self.hire('wu', 'dept_research')
        self.change('ingen', active=False)
        self.assertIn('company_inactive', self.research()['blocked_reasons'])
        self.assertTrue(all(g['status'] == 'blocked' for g in self.goals.view('ingen')['goals']))

    def test_visibility_follows_roles_and_revokes_on_replacement(self):
        self.hire('wu', 'dept_research')
        self.hire('nedry', 'dept_finance')
        self.hire('hammond')
        self.assertEqual([x['scope'] for x in self.goals.visible('wu')], ['ingen', 'dept_research'])
        self.assertEqual([x['scope'] for x in self.goals.visible('nedry')], ['ingen', 'dept_finance'])
        self.assertEqual([x['scope'] for x in self.goals.visible('hammond')], ['ingen'])
        self.assertEqual(len(self.goals.visible('advisor')), 10)
        self.g.m.appoint('hammond', 'dept_research')
        self.assertEqual([x['scope'] for x in self.goals.visible('wu')], ['ingen'])
        self.assertEqual([x['scope'] for x in self.goals.visible('hammond')], ['ingen', 'dept_research'])
        visible = json.dumps(self.goals.visible('wu'))
        self.assertNotIn('completed_projects', visible)
        self.assertNotIn('cash', visible)
        self.assertNotIn('salary', visible)

    def test_invalid_scope_speaker_and_limit_are_rejected(self):
        for scope in ('wu', 'missing', 'biosyn'):
            with self.assertRaises(ValueError):
                self.goals.review(scope)
        for speaker in ('wu', 'player', 'missing'):
            with self.assertRaises(ValueError):
                self.goals.visible(speaker)
        for limit in (0, -1, 101, True, '1'):
            with self.assertRaises(ValueError):
                self.goals.history('ingen', limit)
        self.change('player', employment='inactive')
        with self.assertRaises(ValueError):
            self.goals.list()

    def test_review_deduplicates_dates_and_tracks_changed_evidence(self):
        self.hire('wu', 'dept_research')
        before = self.g.fingerprint()
        self.assertTrue(self.goals.review('dept_research')['changed'])
        self.assertFalse(self.goals.review('dept_research')['changed'])
        self.assertEqual(before, self.g.fingerprint())
        self.assertFalse(self.g.pending)
        self.g.m.advance(1)
        self.assertFalse(self.goals.review('dept_research')['changed'])
        self.g.m.start_project('research_specimen', 1, 0, 1)
        self.g.m.advance(1)
        result = self.goals.review('dept_research')
        self.assertTrue(result['changed'])
        self.assertEqual(result['api_calls'], 0)
        self.assertEqual(len(self.goals.history('dept_research')), 2)
        self.assertEqual(self.goals.history('dept_research', 1)[0]['snapshot']['goals'][0]['progress'], 16)

    def test_world_and_future_history_isolation(self):
        self.goals.review('ingen')
        other = OrganizationGoals(CommandGateway(self.store, create_scenario(self.store, 'other')))
        self.assertEqual(other.history('ingen'), [])
        self.assertTrue(other.review('ingen')['changed'])
        with self.store.connection:
            self.store.connection.execute("UPDATE events SET game_date='1990-01-01' WHERE world_id=? AND event_type='organization_goal_review'",
                                          (self.g.m.world_id,))
        self.assertEqual(self.goals.history('ingen'), [])
        self.assertTrue(self.goals.review('ingen')['changed'])
        self.assertEqual(len(self.goals.history('ingen')), 1)

    def test_failed_review_rolls_back(self):
        original = self.g.m.event
        def failing_event(*args):
            original(*args)
            raise RuntimeError('simulated write failure')
        with patch.object(self.g.m, 'event', side_effect=failing_event):
            with self.assertRaises(RuntimeError):
                self.goals.review('ingen')
        self.assertEqual(self.goals.history('ingen'), [])
        self.assertTrue(self.goals.review('ingen')['changed'])

    def test_dialogue_receives_current_scoped_goals_without_mutation(self):
        self.hire('wu', 'dept_research')
        expected = self.goals.visible('wu')
        captured = []
        class Model:
            def generate(self, text, context, system, validator):
                captured.append(context)
                return '{"reply":"研究の目標を確認しました。"}'
        before = self.g.fingerprint()
        events = self.store.get_events(self.g.m.world_id)
        converse(self.g, Model(), 'wu', '部門の目標は？')
        self.assertEqual(captured[-1]['organization_goals'], expected)
        converse(self.g, Model(), 'wu', 'こんにちは')
        self.assertNotIn('organization_goals', captured[-1])
        interview(self.g, Model(), 'nedry', '入社した場合の希望は？')
        self.assertNotIn('organization_goals', captured[-1])
        self.assertEqual(before, self.g.fingerprint())
        self.assertEqual(events, self.store.get_events(self.g.m.world_id))

    def test_review_and_dialogue_do_not_invalidate_personal_plan(self):
        self.hire('wu', 'dept_research')
        class PlanModel:
            def generate(self, text, context, system, validator):
                return json.dumps({'choice': context['available_plans'][0]['id'],
                                   'reason': '研究のため', 'steps': ['条件を確認する']})
        plans = Plans(self.g)
        plans.propose(PlanModel(), 'wu')
        signature = plans.history('wu')[0]['signature']
        self.goals.review('dept_research')
        self.assertNotIn('organization_goals', speaker_context(self.g, 'wu'))
        self.assertNotIn('organization_goals', json.loads(signature)[0])
        self.assertFalse(plans.current('wu')['stale'])
        self.assertEqual(plans.propose(None, 'wu')['status'], 'unchanged')

    def test_review_persists_across_restart_and_records_new_head(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'world.db'
            store = WorldStore(path)
            try:
                wid = create_scenario(store, 'persistent')
                gateway = CommandGateway(store, wid)
                gateway.m.hire('wu', 0, 'wu')
                gateway.m.appoint('wu', 'dept_research')
                OrganizationGoals(gateway).review('dept_research')
            finally:
                store.close()
            store = WorldStore(path)
            try:
                gateway = CommandGateway(store, wid)
                goals = OrganizationGoals(gateway)
                self.assertFalse(goals.review('dept_research')['changed'])
                gateway.m.hire('hammond', 0, 'hammond')
                gateway.m.appoint('hammond', 'dept_research')
                self.assertTrue(goals.review('dept_research')['changed'])
                history = goals.history('dept_research')
                self.assertEqual([h['snapshot']['responsible_person_id'] for h in history], ['hammond', 'wu'])
            finally:
                store.close()

    def test_offline_cli_commands_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'cli.db'
            store = WorldStore(path)
            try:
                wid = create_scenario(store, 'CLI')
            finally:
                store.close()
            command = [sys.executable, '-X', 'utf8', 'executive.py', '--db', str(path), wid, '--no-memory']
            inputs = ('/org-goals\n/org-goals ingen\n/org-goal-review dept_research\n'
                      '/org-goal-review dept_research\n/org-goal-history dept_research 1\n'
                      '/org-goal-review\n/org-goal-history\n/org-goals ingen extra\n'
                      '/org-goals missing\nexit\n')
            run = subprocess.run(command, input=inputs, text=True, encoding='utf-8', capture_output=True,
                                 cwd=Path(__file__).resolve().parents[1], timeout=30)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn('"changed": true', run.stdout)
            self.assertIn('"changed": false', run.stdout)
            self.assertIn('"event_id":', run.stdout)
            self.assertIn('"scope": "dept_tourism"', run.stdout)
            self.assertIn('使い方: /org-goal-review', run.stdout)
            self.assertIn('拒否:', run.stdout)
            store = WorldStore(path)
            try:
                goals = OrganizationGoals(CommandGateway(store, wid))
                self.assertEqual(len(goals.history('dept_research')), 1)
                self.assertFalse(goals.review('dept_research')['changed'])
            finally:
                store.close()
