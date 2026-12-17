import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dinosaur_biology import initial_state
from jp_core.reproduction import founder
from jp_core.dinosaur_observations import assess,daily_observations,report

class ObservationTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'observation')
        self.g=CommandGateway(self.st,self.wid)
        self.m=self.g.m
        self.day=self.g.context()['date']
        self.m.hire('wu',0,'hire-wu')
        self.animal('a')
    def animal(self,aid,**kw):
        s=initial_state(self.day)
        s.update(founder(aid))
        s.update(alive=True,health='stable',site_id='nublar',
                 location_id='raptor_pen',housing='paddock')
        s.update(kw)
        self.st.add_entity(self.wid,aid,'dinosaur','Dino',
            definition={'species_id':'velociraptor'},state=s)
    def change(self,aid,**kw):
        with self.m.transaction():
            _,es=self.m.snapshot()
            e=es[aid]
            e['state'].update(kw)
            self.m.save(e)
    def state(self,aid='a'):
        return self.m.snapshot()[1][aid]['state']
    def care(self,aid='a',pid='wu'):
        with self.m.transaction():
            self.m.event(self.day,'animal_care_daily',{'animals':[
                {'dinosaur_id':aid,'person_id':pid,'site_id':'nublar'}]})
    def tick(self):
        with self.m.transaction():
            return daily_observations(self.m,self.day)
    def test_no_care_no_observation(self):
        self.assertEqual(self.tick()['recorded'],0)
    def test_no_worker(self):
        self.care(pid=None)
        self.assertEqual(self.tick()['recorded'],0)
    def test_wrong_worker(self):
        self.care(pid='player')
        self.assertEqual(self.tick()['recorded'],0)
    def test_valid_worker(self):
        self.care()
        self.assertEqual(self.tick()['recorded'],1)
        self.assertEqual(report(self.g)['latest_observations'][0]['person_id'],'wu')
    def test_missing_animal(self):
        self.care(aid='missing')
        self.assertEqual(self.tick()['recorded'],0)
    def test_hidden_animal(self):
        self.animal('hidden',discovered=False,origin='natural')
        self.care(aid='hidden')
        self.assertEqual(self.tick()['recorded'],0)
    def test_deceased(self):
        self.change('a',alive=False)
        self.care()
        self.assertEqual(self.tick()['recorded'],0)
    def test_routine(self):
        self.assertEqual(assess(self.m.snapshot()[1]['a'])['attention'],'routine')
    def test_high_stress(self):
        self.change('a',stress=80)
        self.care()
        self.tick()
        self.assertEqual(report(self.g)['latest_observations'][0]['attention'],'urgent_review')
    def test_medium_stress(self):
        self.change('a',stress=60)
        self.care()
        self.tick()
        self.assertIn('elevated_stress',report(self.g)['latest_observations'][0]['flags'])
    def test_critical_condition(self):
        self.change('a',physical_condition=25)
        self.care()
        self.tick()
        self.assertEqual(report(self.g)['review_count'],1)
    def test_low_condition(self):
        self.change('a',physical_condition=50)
        self.care()
        self.tick()
        self.assertIn('request_veterinary_review',
            report(self.g)['latest_observations'][0]['suggested_reviews'])
    def test_critical_health(self):
        self.change('a',health='critical')
        self.care()
        self.tick()
        self.assertIn('health_record_critical',report(self.g)['latest_observations'][0]['flags'])
    def test_competition(self):
        self.change('a',competition_pressure=25)
        self.care()
        self.tick()
        self.assertIn('review_housing_and_social_conditions',
            report(self.g)['latest_observations'][0]['suggested_reviews'])
    def test_predator_pressure(self):
        self.change('a',predator_pressure=25)
        self.care()
        self.tick()
        self.assertEqual(report(self.g)['review_count'],1)
    def test_nutrition(self):
        self.change('a',nutrition=20)
        self.care()
        self.tick()
        self.assertIn('review_feeding_records',
            report(self.g)['latest_observations'][0]['suggested_reviews'])
    def test_no_health_mutation(self):
        self.change('a',stress=85)
        before=self.state()
        self.care()
        self.tick()
        self.assertEqual(before,self.state())
    def test_no_spending(self):
        cash=self.g.context()['cash_cents']
        self.care()
        self.tick()
        self.assertEqual(cash,self.g.context()['cash_cents'])
    def test_idempotence(self):
        self.care()
        self.tick()
        n=len(self.st.get_events(self.wid))
        self.assertEqual(self.tick()['recorded'],0)
        self.assertEqual(n,len(self.st.get_events(self.wid)))
    def test_read_only(self):
        n=self.m.conn.total_changes
        self.assertTrue(report(self.g)['read_only'])
        self.assertEqual(n,self.m.conn.total_changes)
    def test_site_filter(self):
        self.care()
        self.tick()
        self.assertEqual(report(self.g,'sorna')['latest_observations'],[])
    def test_invalid_site(self):
        with self.assertRaises(ValueError): report(self.g,'invalid')
    def test_hidden_after_observation(self):
        self.care()
        self.tick()
        self.change('a',discovered=False)
        self.assertEqual(report(self.g)['latest_observations'],[])
    def test_event_attestation(self):
        self.care()
        self.tick()
        records=[e for e in self.st.get_events(self.wid)
                if e['event_type']=='dinosaur_staff_observations']
        self.assertEqual(records[0]['payload']['observations'][0]['person_id'],'wu')
    def test_other_world(self):
        self.care()
        self.tick()
        other=CommandGateway(self.st,create_scenario(self.st,'other'))
        self.assertEqual(report(other)['historical_records'],0)
    def test_no_event_without_care(self):
        n=len(self.st.get_events(self.wid))
        self.tick()
        self.assertEqual(n,len(self.st.get_events(self.wid)))
