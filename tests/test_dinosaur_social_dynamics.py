import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dinosaur_biology import initial_state
from jp_core.reproduction import founder
from jp_core.dinosaur_social_dynamics import daily_social_dynamics,report

class SocialDynamicsTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'social')
        self.g=CommandGateway(self.st,self.wid)
        self.m=self.g.m
        self.day=self.g.context()['date']
        self.change('nublar',land_rights='leased')
        self.change('raptor_pen',status='active')
        self.animal('a')
    def animal(self,aid,**extra):
        s=initial_state(self.day)
        s.update(founder(aid))
        s.update(alive=True,health='stable',site_id='nublar',location_id='raptor_pen',
            housing='paddock',life_stage='adult',physical_condition=100,
            temperament={'boldness':50,'sociability':50,'territoriality':50,'curiosity':50})
        s.update(extra)
        self.st.add_entity(self.wid,aid,'dinosaur','Dino',definition={'species_id':'velociraptor'},state=s)
    def change(self,aid,**kw):
        with self.m.transaction():
            _,es=self.m.snapshot()
            e=es[aid]
            e['state'].update(kw)
            self.m.save(e)
    def state(self,aid='a'):
        return self.m.snapshot()[1][aid]['state']
    def tick(self):
        with self.m.transaction():
            return daily_social_dynamics(self.m,self.day)
    def test_tick(self):
        self.tick()
        self.assertEqual(self.state()['social_dynamics_last_day'],self.day)
    def test_social_high_sociability(self):
        self.change('a',stress=20,behavior_mode='socializing',
            temperament={'boldness':50,'sociability':90,'territoriality':50,'curiosity':50})
        self.tick()
        self.assertEqual(self.state()['stress'],17)
    def test_social_low_sociability(self):
        self.change('a',stress=20,behavior_mode='socializing',
            temperament={'boldness':50,'sociability':10,'territoriality':50,'curiosity':50})
        self.tick()
        self.assertEqual(self.state()['stress'],22)
    def test_agitation_territorial(self):
        self.change('a',behavior_mode='agitated',
            temperament={'boldness':50,'sociability':50,'territoriality':80,'curiosity':50})
        self.tick()
        self.assertEqual(self.state()['stress'],4)
    def test_agitation_mild(self):
        self.change('a',behavior_mode='agitated')
        self.tick()
        self.assertEqual(self.state()['stress'],1)
    def test_explore_curious(self):
        self.change('a',stress=10,behavior_mode='exploring',
            temperament={'boldness':50,'sociability':50,'territoriality':50,'curiosity':90})
        self.tick()
        self.assertEqual(self.state()['stress'],8)
    def test_explore_cautious(self):
        self.change('a',behavior_mode='exploring')
        self.tick()
        self.assertEqual(self.state()['stress'],1)
    def test_food_search_shy(self):
        self.change('a',behavior_mode='searching_for_food',
            temperament={'boldness':10,'sociability':50,'territoriality':50,'curiosity':50})
        self.tick()
        self.assertEqual(self.state()['stress'],3)
    def test_food_search_bold(self):
        self.change('a',behavior_mode='searching_for_food')
        self.tick()
        self.assertEqual(self.state()['stress'],1)
    def test_subordinate(self):
        self.change('a',herd_rank='subordinate')
        self.tick()
        self.assertEqual(self.state()['stress'],2)
    def test_alpha(self):
        self.change('a',stress=10,herd_rank='alpha')
        self.tick()
        self.assertEqual(self.state()['stress'],9)
    def test_competition_shy(self):
        self.change('a',competition_pressure=10,
            temperament={'boldness':10,'sociability':50,'territoriality':50,'curiosity':50})
        self.tick()
        self.assertEqual(self.state()['stress'],2)
    def test_no_overflow(self):
        self.change('a',stress=100,herd_rank='subordinate')
        self.tick()
        self.assertEqual(self.state()['stress'],100)
    def test_no_underflow(self):
        self.change('a',stress=0,herd_rank='alpha')
        self.tick()
        self.assertEqual(self.state()['stress'],0)
    def test_no_health_change(self):
        self.change('a',behavior_mode='agitated',physical_condition=60)
        self.tick()
        self.assertEqual(self.state()['physical_condition'],60)
    def test_no_cash_change(self):
        cash=self.g.context()['cash_cents']
        self.tick()
        self.assertEqual(self.g.context()['cash_cents'],cash)
    def test_idempotent(self):
        self.tick()
        before=self.m.snapshot()
        n=len(self.st.get_events(self.wid))
        self.tick()
        self.assertEqual(self.m.snapshot(),before)
        self.assertEqual(len(self.st.get_events(self.wid)),n)
    def test_inactive_facility(self):
        self.change('raptor_pen',status='inactive')
        self.tick()
        self.assertNotIn('social_dynamics_last_day',self.state())
    def test_lab_excluded(self):
        self.change('a',housing='lab_quarantine')
        self.tick()
        self.assertNotIn('social_dynamics_last_day',self.state())
    def test_dead_excluded(self):
        self.change('a',alive=False)
        self.tick()
        self.assertNotIn('social_dynamics_last_day',self.state())
    def test_hidden_no_report(self):
        self.animal('secret',discovered=False,origin='natural',behavior_mode='agitated')
        self.tick()
        self.assertNotIn('secret',[r['dinosaur_id'] for r in report(self.g)['animals']])
    def test_hidden_only_no_event(self):
        self.change('a',discovered=False,origin='natural',behavior_mode='agitated')
        n=len(self.st.get_events(self.wid))
        self.tick()
        self.assertEqual(len(self.st.get_events(self.wid)),n)
    def test_readonly(self):
        n=self.m.conn.total_changes
        self.assertTrue(report(self.g)['read_only'])
        self.assertEqual(n,self.m.conn.total_changes)
    def test_world_isolation(self):
        self.tick()
        other=CommandGateway(self.st,create_scenario(self.st,'other'))
        self.assertEqual(report(other)['animals'],[])
    def test_daily_advance(self):
        self.m.advance(1)
        self.assertEqual(self.state()['social_dynamics_last_day'],self.g.context()['date'])
