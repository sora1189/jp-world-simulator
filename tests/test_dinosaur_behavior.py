"""Phase 08-18 deterministic behavior, private natural forage, and ecology."""
import unittest
from unittest.mock import patch
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dinosaur_biology import initial_state
from jp_core.reproduction import founder
from jp_core.dinosaur_behavior import daily_behavior,report


class DinosaurBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'behavior')
        self.g=CommandGateway(self.st,self.wid)
        self.m=self.g.m
        self.day=self.g.context()['date']
        self.change('nublar',land_rights='leased')
        self.change('raptor_pen',status='active')
        self.animal('a')

    def animal(self,aid,species='velociraptor',**kw):
        s=initial_state(self.day)
        s.update(founder(aid))
        s.update(alive=True,health='stable',housing='paddock',site_id='nublar',
            location_id='raptor_pen',life_stage='adult',growth_units=730,
            enclosure_placement_authorized=True,environment_ok=True)
        s.update(kw)
        self.st.add_entity(self.wid,aid,'dinosaur','Dino',
                           definition={'species_id':species},state=s)

    def change(self,eid,**kw):
        with self.m.transaction():
            _,es=self.m.snapshot()
            e=es[eid]
            e['state'].update(kw)
            self.m.save(e)

    def state(self,aid='a'):
        return self.m.snapshot()[1][aid]['state']

    def tick(self,score_value=99):
        with patch('jp_core.dinosaur_behavior.score',return_value=score_value):
            with self.m.transaction():
                return daily_behavior(self.m,self.day)

    def test_resting_default(self):
        self.tick()
        self.assertEqual(self.state()['behavior_mode'],'resting')

    def test_daily_tick_changes_date(self):
        self.tick()
        self.assertEqual(self.state()['behavior_last_day'],self.day)

    def test_single_animal_idempotent(self):
        self.tick(5)
        before=self.m.snapshot()
        self.tick(99)
        self.assertEqual(before,self.m.snapshot())

    def test_socializing_pack(self):
        self.animal('b')
        self.tick()
        self.assertEqual(self.state()['behavior_mode'],'socializing')
        self.assertEqual(self.state('b')['behavior_mode'],'socializing')

    def test_socializing_reduces_stress(self):
        self.animal('b')
        self.change('a',stress=10)
        self.tick()
        self.assertEqual(self.state()['stress'],8)

    def test_territorial_conflict(self):
        self.animal('b')
        self.tick(0)
        self.assertEqual(self.state()['behavior_mode'],'agitated')
        self.assertEqual(self.state()['physical_condition'],97)
        self.assertGreater(self.state()['territory_stress'],0)

    def test_no_conflict_juvenile(self):
        self.animal('b')
        self.change('a',life_stage='juvenile')
        self.tick(0)
        self.assertNotEqual(self.state()['behavior_mode'],'agitated')

    def test_no_conflict_nonterritorial(self):
        self.change('a',stress=8)
        self.animal('b',species='gallimimus')
        self.tick(0)
        self.assertEqual(self.state()['physical_condition'],100)

    def test_environment_inactive(self):
        self.change('raptor_pen',status='inactive')
        self.tick()
        self.assertEqual(self.state()['behavior_mode'],'sheltering')
        self.assertEqual(self.state()['stress'],3)

    def test_land_rights_expired(self):
        self.change('nublar',land_rights='unconfirmed')
        self.tick()
        self.assertEqual(self.state()['behavior_mode'],'sheltering')

    def test_foraging_hidden_natural(self):
        self.animal('hidden',origin='natural',discovered=False,
                    nutrition=60,hunger=50)
        self.tick(0)
        self.assertEqual(self.state('hidden')['behavior_mode'],'foraging')
        self.assertEqual(self.state('hidden')['nutrition'],68)
        self.assertEqual(self.state('hidden')['hunger'],32)

    def test_hidden_foraging_is_not_overwritten_by_territory(self):
        self.animal('hidden',origin='natural',discovered=False,
                    nutrition=60,hunger=50,physical_condition=90)
        self.tick(0)
        self.assertEqual(self.state('hidden')['behavior_mode'],'foraging')
        self.assertTrue(self.state('hidden')['foraging_success'])
        self.assertEqual(self.state('hidden')['physical_condition'],90)
        self.assertEqual(self.state('hidden')['territory_stress'],0)

    def test_hidden_foraging_with_multiple_rivals(self):
        self.animal('b')
        self.animal('hidden',origin='natural',discovered=False,
                    nutrition=60,hunger=50)
        self.tick(0)
        self.assertEqual(self.state('hidden')['behavior_mode'],'foraging')
        self.assertEqual(self.state('hidden')['nutrition'],68)
        self.assertEqual(self.state('hidden')['stress'],0)

    def test_foraging_no_stock_use(self):
        self.animal('hidden',origin='natural',discovered=False,nutrition=60)
        before=self.g.context()['cash_cents']
        self.tick(0)
        self.assertEqual(self.g.context()['cash_cents'],before)
        tables=self.m.conn.execute("""SELECT name FROM sqlite_master
            WHERE type='table' AND name='dinosaur_feed_log'""").fetchall()
        self.assertEqual(len(tables),0)

    def test_known_natural_not_wild_fed(self):
        self.animal('known',origin='natural',discovered=True,nutrition=60)
        self.tick(0)
        self.assertEqual(self.state('known')['nutrition'],60)

    def test_hidden_lab_not_wild_fed(self):
        self.animal('hidden',origin='natural',discovered=False,
                    housing='lab_quarantine',nutrition=60)
        self.tick(0)
        self.assertEqual(self.state('hidden')['nutrition'],60)

    def test_wild_foraging_can_fail(self):
        self.animal('hidden',origin='natural',discovered=False,nutrition=60)
        self.tick(99)
        self.assertEqual(self.state('hidden')['nutrition'],60)

    def test_no_hidden_report(self):
        self.animal('hidden',origin='natural',discovered=False)
        self.tick(0)
        ids=[x['dinosaur_id'] for x in report(self.g)['animals']]
        self.assertNotIn('hidden',ids)
        self.assertIn('a',ids)

    def test_hidden_only_no_event(self):
        self.change('a',discovered=False,origin='natural')
        before=len(self.st.get_events(self.wid))
        self.tick(0)
        self.assertEqual(before,len(self.st.get_events(self.wid)))

    def test_report_read_only(self):
        before=self.m.conn.total_changes
        r=report(self.g)
        self.assertEqual(before,self.m.conn.total_changes)
        self.assertTrue(r['read_only'])

    def test_deceased_excluded(self):
        self.change('a',alive=False)
        self.tick()
        self.assertNotIn('behavior_last_day',self.state())
        self.assertEqual(report(self.g)['animals'],[])

    def test_lab_excluded(self):
        self.change('a',housing='lab_quarantine')
        self.tick()
        self.assertNotIn('behavior_last_day',self.state())

    def test_hunger_drives_search(self):
        self.change('a',hunger=80)
        self.tick()
        self.assertEqual(self.state()['behavior_mode'],'searching_for_food')

    def test_exploration(self):
        self.tick(20)
        self.assertEqual(self.state()['behavior_mode'],'exploring')

    def test_world_isolation(self):
        self.tick()
        other=CommandGateway(self.st,create_scenario(self.st,'other'))
        self.assertEqual(report(other)['animals'],[])

    def test_daily_advance_hook(self):
        self.m.advance(1)
        self.assertEqual(self.state()['behavior_last_day'],self.g.context()['date'])

    def test_repeated_day_no_second_event(self):
        self.tick()
        before=len(self.st.get_events(self.wid))
        self.tick()
        self.assertEqual(before,len(self.st.get_events(self.wid)))

    def test_hidden_not_disclosed_in_events(self):
        self.animal('hidden',origin='natural',discovered=False)
        self.tick()
        records=[e for e in self.st.get_events(self.wid)
                 if e['event_type']=='animal_behavior_daily']
        self.assertEqual(len(records),1)
        self.assertNotIn('hidden',str(records[0]['payload']))

    def test_behavior_rollback(self):
        before=self.m.snapshot()
        with patch.object(type(self.m),'after_day',side_effect=RuntimeError('rollback')):
            with self.assertRaises(RuntimeError):
                self.m.advance(1)
        self.assertEqual(before,self.m.snapshot())
