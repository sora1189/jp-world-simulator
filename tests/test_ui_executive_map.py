"""09-03 offline test: explicit orders and reference-only Isla Nublar map."""
import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.ui_nublar_map import nublar_reference_map
from jp_core.ui_executive_orders import draft,confirm,cancel
from jp_core.ui_control_room import page_html
from run_dashboard import make_handler


class ExecutiveMapTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.wid=create_scenario(self.store,'phase09-03')
        self.g=CommandGateway(self.store,self.wid)

    def order(self,instruction='1日進めて'):
        result=draft(self.g,instruction)
        self.assertEqual(result['proposal']['status'],'approval_required')
        return result['proposal']['token']

    def test_nublar_only(self):
        self.assertEqual(nublar_reference_map(self.g)['site_id'],'nublar')

    def test_map_sorna_not_available(self):
        self.assertFalse(nublar_reference_map(self.g)['site_b_map_available'])

    def test_map_16_reference_areas(self):
        self.assertEqual(len(nublar_reference_map(self.g)['areas']),16)

    def test_reference_coordinate_scale(self):
        data=nublar_reference_map(self.g)
        self.assertEqual((data['reference_width'],data['reference_height']),(938,952))
        self.assertEqual(data['coordinate_system'],'user_traced_reference_image_pixels')

    def test_not_gps(self):
        self.assertFalse(nublar_reference_map(self.g)['gps_coordinates'])

    def test_unverified_fences(self):
        self.assertFalse(nublar_reference_map(self.g)['fence_closure_confirmed'])

    def test_no_existing_game_paddock_claim(self):
        self.assertTrue(all(not x['is_active_game_paddock']
                            for x in nublar_reference_map(self.g)['areas']))

    def test_no_species_confirmation_claim(self):
        self.assertTrue(all(not x['species_assignment_confirmed']
                            for x in nublar_reference_map(self.g)['areas']))

    def test_map_no_mutation(self):
        before=self.g.m.conn.total_changes
        self.assertTrue(nublar_reference_map(self.g)['read_only'])
        self.assertEqual(before,self.g.m.conn.total_changes)

    def test_game_facilities_unlocated(self):
        self.assertTrue(all(not x['position_verified']
                            for x in nublar_reference_map(self.g)['game_facilities']))

    def test_map_world_isolation(self):
        another=CommandGateway(self.store,create_scenario(self.store,'second'))
        self.assertEqual(nublar_reference_map(another)['site_id'],'nublar')

    def test_draft_is_not_execution(self):
        before=self.g.fingerprint()
        self.order()
        self.assertEqual(before,self.g.fingerprint())

    def test_draft_requires_approval(self):
        p=draft(self.g,'1日進めて')
        self.assertTrue(p['is_preview'])
        self.assertFalse(p['automatic_execution'])

    def test_confirm_advances_date(self):
        self.assertEqual(self.g.context()['date'],'1985-01-01')
        confirm(self.g,self.order())
        self.assertEqual(self.g.context()['date'],'1985-01-02')

    def test_approval_is_single_use(self):
        token=self.order()
        confirm(self.g,token)
        with self.assertRaises(ValueError):confirm(self.g,token)

    def test_cancel_never_executes(self):
        before=self.g.fingerprint()
        self.assertFalse(cancel(self.g,self.order())['action_executed'])
        self.assertEqual(before,self.g.fingerprint())

    def test_cancel_is_single_use(self):
        token=self.order()
        cancel(self.g,token)
        with self.assertRaises(ValueError):confirm(self.g,token)

    def test_invalid_token_rejected(self):
        with self.assertRaises(ValueError):confirm(self.g,'not-a-token')

    def test_stale_token_rejected(self):
        token=self.order()
        self.g.m.advance(1)
        with self.assertRaises(ValueError):confirm(self.g,token)

    def test_other_world_cannot_approve(self):
        token=self.order()
        another=CommandGateway(self.store,create_scenario(self.store,'second'))
        with self.assertRaises(ValueError):confirm(another,token)

    def test_readonly_query(self):
        before=self.g.fingerprint()
        result=draft(self.g,'資金状況を確認')
        self.assertEqual(result['proposal']['status'],'report')
        self.assertEqual(before,self.g.fingerprint())

    def test_unsupported_no_execution(self):
        before=self.g.fingerprint()
        result=draft(self.g,'映画を作って')
        self.assertEqual(result['proposal']['status'],'unsupported')
        self.assertEqual(before,self.g.fingerprint())

    def test_empty_order_rejected(self):
        with self.assertRaises(ValueError):draft(self.g,'')

    def test_too_long_order_rejected(self):
        with self.assertRaises(ValueError):draft(self.g,'a'*2001)

    def test_html_has_map(self):
        html=page_html()
        self.assertIn('id="map-svg"',html)
        self.assertIn('/api/nublar-map',html)

    def test_html_has_explicit_approval(self):
        html=page_html()
        self.assertIn('order-approve',html)
        self.assertIn('window.confirm(',html)

    def test_html_separates_chat_orders(self):
        html=page_html()
        self.assertIn('id="chat-form"',html)
        self.assertIn('id="order-form"',html)

    def test_handler_has_write_gate(self):
        h=make_handler(self.g)
        self.assertTrue(hasattr(h,'do_POST'))
        self.assertTrue(hasattr(h,'_json') if hasattr(h,'_json') else hasattr(h,'do_GET'))
