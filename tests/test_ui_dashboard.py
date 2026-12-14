import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.ui_dashboard import overview,page_html
from run_dashboard import make_handler
from jp_core.dinosaur_biology import initial_state
from jp_core.reproduction import founder

class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.wid=create_scenario(self.store,'ui')
        self.g=CommandGateway(self.store,self.wid)
    def animal(self,aid,discovered=True):
        s=initial_state(self.g.context()['date'])
        s.update(founder(aid))
        s.update(site_id='nublar',alive=True,discovered=discovered)
        self.store.add_entity(self.wid,aid,'dinosaur','Animal',
            definition={'species_id':'velociraptor'},state=s)
    def test_company(self):self.assertEqual(overview(self.g)['company'],'InGen')
    def test_date(self):self.assertEqual(overview(self.g)['date'],self.g.context()['date'])
    def test_cash(self):self.assertEqual(overview(self.g)['cash_cents'],self.g.context()['cash_cents'])
    def test_staff(self):self.assertEqual(overview(self.g)['staff_count'],self.g.context()['staff_count'])
    def test_two_sites(self):self.assertEqual([s['id'] for s in overview(self.g)['sites']],['nublar','sorna'])
    def test_readonly(self):
        before=self.g.m.conn.total_changes
        self.assertTrue(overview(self.g)['read_only'])
        self.assertEqual(before,self.g.m.conn.total_changes)
    def test_no_opening_approval(self):self.assertFalse(overview(self.g)['opening_authorized'])
    def test_not_real_geo(self):self.assertEqual(overview(self.g)['map_accuracy'],'schematic_only_no_geocoordinates')
    def test_known_dinosaur(self):
        self.animal('a')
        self.assertIn('a',[x['id'] for x in overview(self.g)['sites'][0]['dinosaurs']])
    def test_hidden_dinosaur(self):
        self.animal('hidden',False)
        self.assertNotIn('hidden',str(overview(self.g)))
    def test_world_isolation(self):
        self.animal('a')
        other=CommandGateway(self.store,create_scenario(self.store,'other'))
        self.assertNotIn('a',[x['id'] for x in overview(other)['sites'][0]['dinosaurs']])
    def test_html_page(self):self.assertIn('INGEN / OPERATIONS CONSOLE',page_html())
    def test_html_safe_text_content(self):self.assertIn('textContent',page_html())
    def test_html_no_write_api(self):self.assertNotIn('method: \'POST\'',page_html())
    def test_handler_get_only(self):
        handler=make_handler(self.g)
        self.assertTrue(hasattr(handler,'do_GET'))
        self.assertTrue(hasattr(handler,'do_POST'))
    def test_facility_state(self):
        n=overview(self.g)['sites'][0]
        self.assertTrue(any(x['entity_id']=='raptor_pen' for x in n['facilities']))
