import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dinosaur_biology import initial_state
from jp_core.reproduction import founder
from jp_core.dinosaur_personality import traits_for,dominance,daily_personality,report,TRAITS

class PersonalityTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'personality')
        self.g=CommandGateway(self.st,self.wid)
        self.m=self.g.m
        self.day=self.g.context()['date']
        self.change('nublar',land_rights='leased')
        self.change('raptor_pen',status='active')
        self.animal('a')
    def animal(self,aid,species='velociraptor',**kwargs):
        s=initial_state(self.day)
        s.update(founder(aid))
        s.update(alive=True,health='stable',site_id='nublar',location_id='raptor_pen',
                 housing='paddock',life_stage='adult',environment_ok=True,
                 physical_condition=100,enclosure_placement_authorized=True)
        s.update(kwargs)
        self.st.add_entity(self.wid,aid,'dinosaur','Dino',
                           definition={'species_id':species},state=s)
    def change(self,aid,**kwargs):
        with self.m.transaction():
            _,es=self.m.snapshot()
            e=es[aid]
            e['state'].update(kwargs)
            self.m.save(e)
    def state(self,aid='a'):
        return self.m.snapshot()[1][aid]['state']
    def tick(self):
        with self.m.transaction():
            return daily_personality(self.m,self.day)
    def test_stable_traits(self):
        e=self.m.snapshot()[1]['a']
        self.assertEqual(traits_for(e),traits_for(e))
    def test_trait_names_and_range(self):
        t=traits_for(self.m.snapshot()[1]['a'])
        self.assertEqual(set(t),set(TRAITS))
        self.assertTrue(all(0<=v<=100 for v in t.values()))
    def test_initialization(self):
        self.tick()
        self.assertEqual(set(self.state()['temperament']),set(TRAITS))
    def test_solitary(self):
        self.tick()
        self.assertEqual(self.state()['herd_rank'],'solitary')
    def test_group(self):
        self.animal('b')
        self.tick()
        self.assertEqual({self.state('a')['herd_rank'],self.state('b')['herd_rank']},
                         {'alpha','beta'})
    def test_leader(self):
        self.animal('b')
        self.tick()
        leader=next(x for x in ('a','b') if self.state(x)['herd_rank']=='alpha')
        self.assertEqual(self.state('a')['herd_leader_id'],leader)
    def test_subordinate(self):
        self.animal('b')
        self.animal('c')
        self.tick()
        self.assertCountEqual([self.state(x)['herd_rank'] for x in ('a','b','c')],
                              ['alpha','beta','subordinate'])
    def test_subordinate_tension(self):
        self.animal('b')
        self.animal('c')
        self.tick()
        who=next(x for x in ('a','b','c') if self.state(x)['herd_rank']=='subordinate')
        self.assertEqual(self.state(who)['social_tension'],1)
    def test_different_species(self):
        self.animal('b','gallimimus')
        self.tick()
        self.assertEqual(self.state()['herd_rank'],'solitary')
    def test_inactive_facility(self):
        self.animal('b')
        self.change('raptor_pen',status='inactive')
        self.tick()
        self.assertEqual(self.state()['herd_rank'],'solitary')
    def test_no_land_rights(self):
        self.animal('b')
        self.change('nublar',land_rights='unconfirmed')
        self.tick()
        self.assertEqual(self.state('b')['herd_rank'],'solitary')
    def test_non_social_species(self):
        self.animal('b','tyrannosaurus')
        self.animal('c','tyrannosaurus')
        self.tick()
        self.assertEqual(self.state('b')['herd_rank'],'solitary')
    def test_deceased(self):
        self.change('a',alive=False)
        self.tick()
        self.assertNotIn('personality_last_day',self.state())
    def test_laboratory(self):
        self.change('a',housing='lab_quarantine')
        self.tick()
        self.assertNotIn('personality_last_day',self.state())
    def test_idempotent(self):
        self.animal('b')
        self.tick()
        before=self.m.snapshot()
        n=len(self.st.get_events(self.wid))
        self.tick()
        self.assertEqual(before,self.m.snapshot())
        self.assertEqual(n,len(self.st.get_events(self.wid)))
    def test_hidden_excluded_from_report(self):
        self.animal('secret',discovered=False,origin='natural')
        self.tick()
        self.assertNotIn('secret',[r['dinosaur_id'] for r in report(self.g)['animals']])
    def test_hidden_leader_not_exposed(self):
        self.animal('secret',discovered=False,origin='natural',
                    temperament={'boldness':100,'sociability':100,
                                 'territoriality':100,'curiosity':100})
        self.change('a',physical_condition=50,stress=50,
                    temperament={'boldness':0,'sociability':0,
                                 'territoriality':0,'curiosity':0})
        self.tick()
        row=report(self.g)['animals'][0]
        self.assertIsNone(row['observed_leader_id'])
        self.assertEqual(row['observed_rank'],'undetermined')
        events=[e for e in self.st.get_events(self.wid)
                if e['event_type']=='dinosaur_personality_daily']
        self.assertNotIn('secret',str(events))
    def test_hidden_only_no_event(self):
        self.change('a',discovered=False,origin='natural')
        n=len(self.st.get_events(self.wid))
        self.tick()
        self.assertEqual(n,len(self.st.get_events(self.wid)))
    def test_readonly(self):
        before=self.m.conn.total_changes
        self.assertTrue(report(self.g)['read_only'])
        self.assertEqual(before,self.m.conn.total_changes)
    def test_no_cash_change(self):
        before=self.g.context()['cash_cents']
        self.tick()
        self.assertEqual(before,self.g.context()['cash_cents'])
    def test_dominance_adult_bonus(self):
        e=self.m.snapshot()[1]['a']
        before=dominance(e)
        e['state']['life_stage']='juvenile'
        self.assertGreater(before,dominance(e))
    def test_world_isolation(self):
        self.tick()
        other=CommandGateway(self.st,create_scenario(self.st,'other'))
        self.assertEqual(report(other)['animals'],[])
    def test_daily_advance(self):
        self.m.advance(1)
        self.assertEqual(self.state()['personality_last_day'],self.g.context()['date'])
    def test_no_purchases(self):
        self.tick()
        self.assertFalse(self.m.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE name='dinosaur_feed_stocks'").fetchone())
