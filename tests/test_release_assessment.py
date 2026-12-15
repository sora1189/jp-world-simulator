"""Phase 11-04: release HOLD should not be mistaken for DB quality PASS.

Tests only in-memory worlds and a disposable local CLI. No Gemini or production
saves; every test is deterministic about release disposition.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from jp_core.commands import CommandGateway
from jp_core.scenario import create_scenario
from jp_core.world import WorldStore
from jp_core.release_assessment import RELEASE_SCOPE,assess_release
from jp_core.ui_executive_orders import confirm,draft

ROOT=Path(__file__).resolve().parents[1]


class ReleaseDecisionTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.wid=create_scenario(self.store,'Gate QA A')
        self.g=CommandGateway(self.store,self.wid)

    def report(self):
        return assess_release(self.g)

    def test_initial_internal_diagnostics_pass(self):
        self.assertEqual(self.report()['internal_diagnostic']['status'],'pass')

    def test_game_date_matches_world_state(self):
        self.assertEqual(self.report()['game_date'],
                         self.store.get_world(self.wid)['current_date'])

    def test_release_is_explicitly_on_hold(self):
        self.assertEqual(self.report()['public_release_decision'],'HOLD')

    def test_public_release_is_not_authorized(self):
        self.assertIs(self.report()['public_release_ready'],False)

    def test_demo_preview_is_scoped(self):
        self.assertEqual(self.report()['development_preview'],
                         'available_in_disposable_local_demo')

    def test_preview_is_localhost_only(self):
        self.assertTrue(self.report()['scope']['requires_localhost'])
        self.assertFalse(self.report()['scope']['supports_unattended_public_server'])

    def test_not_authorizing_mutations(self):
        self.assertIs(self.report()['does_not_authorize_any_mutation'],True)
        self.assertIs(self.report()['changes_to_world'],False)

    def test_assessment_is_readonly(self):
        changes=self.store.connection.total_changes
        before=self.g.fingerprint()
        self.report()
        self.assertEqual(self.store.connection.total_changes,changes)
        self.assertEqual(self.g.fingerprint(),before)

    def test_no_external_api_call_is_made(self):
        self.assertEqual(self.report()['api_calls'],0)

    def test_unresolved_release_gates_are_never_hidden(self):
        r=self.report()
        self.assertEqual(r['unresolved_gate_count'],len(r['unresolved_release_gates']))
        self.assertGreaterEqual(r['unresolved_gate_count'],7)

    def test_incomplete_park_opening_remains_listed(self):
        names={x['id'] for x in self.report()['unresolved_release_gates']}
        self.assertIn('park_opening',names)
        self.assertIn('safety_incident_chain',names)

    def test_unsupported_sorna_and_map_remain_listed(self):
        names={x['id'] for x in self.report()['unresolved_release_gates']}
        self.assertIn('isla_sorna_remote',names)
        self.assertIn('nublar_map_geometry',names)

    def test_manual_browser_qa_remains_unverified(self):
        self.assertEqual(self.report()['manual_browser_qa'],'not_verified')

    def test_gemini_and_real_save_migration_not_falsely_verified(self):
        r=self.report()
        self.assertEqual(r['gemini_live_qa'],'not_verified')
        self.assertEqual(r['real_save_migration'],'not_verified')

    def test_multi_hour_stability_remains_unverified(self):
        self.assertEqual(self.report()['multi_hour_qa'],'not_verified')

    def test_approved_time_advance_does_not_grant_public_release(self):
        token=draft(self.g,'1日進めて')['proposal']['token']
        confirm(self.g,token)
        r=self.report()
        self.assertEqual(r['game_date'],'1985-01-02')
        self.assertEqual(r['internal_diagnostic']['status'],'pass')
        self.assertFalse(r['public_release_ready'])

    def test_broken_schema_blocks_even_disposable_preview(self):
        self.store.connection.execute('UPDATE worlds SET schema_version=? WHERE world_id=?',
                                      (999,self.wid))
        self.store.connection.commit()
        r=self.report()
        self.assertEqual(r['internal_diagnostic']['status'],'fail')
        self.assertEqual(r['development_preview'],'blocked_by_internal_diagnostic')
        self.assertFalse(r['public_release_ready'])

    def test_second_world_has_independent_assessment(self):
        other=create_scenario(self.store,'Gate QA B')
        g2=CommandGateway(self.store,other)
        token=draft(self.g,'1日進めて')['proposal']['token']
        confirm(self.g,token)
        self.assertEqual(self.report()['game_date'],'1985-01-02')
        self.assertEqual(assess_release(g2)['game_date'],'1985-01-01')
        self.assertFalse(assess_release(g2)['public_release_ready'])

    def test_report_json_is_serializable_without_secrets(self):
        dump=json.dumps(self.report(),ensure_ascii=False)
        self.assertNotIn('GEMINI_API_KEY',dump)
        self.assertNotIn('password',dump.lower())
        self.assertIn('HOLD',dump)

    def test_cli_returns_success_but_holds_public_release(self):
        process=subprocess.run(
            [sys.executable,'-X','utf8','-u',str(ROOT/'qa_release_decision.py')],
            cwd=str(ROOT),capture_output=True,text=True,encoding='utf-8',
            timeout=15,check=False)
        self.assertEqual(process.returncode,0,process.stderr)
        result=json.loads(process.stdout)
        self.assertEqual(result['public_release_decision'],'HOLD')
        self.assertFalse(result['public_release_ready'])
        self.assertEqual(result['internal_diagnostic']['status'],'pass')
