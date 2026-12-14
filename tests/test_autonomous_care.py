import unittest
from unittest.mock import patch
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dinosaur_biology import initial_state
from jp_core.dinosaur_care import DinosaurCare
from jp_core.staff_operations import StaffOperations
from jp_core.staff_wellbeing import StaffWellbeing
from jp_core.autonomous_care import assign_site, daily_care, report


class AutonomousCareTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'care')
        self.g=CommandGateway(self.st,self.wid)
        self.m=self.g.m
        self.m.hire('wu',0,'hire')
        self.change('nublar',land_rights='leased')
        self.change('dept_care',status='active',head_id='wu')
        self.st.add_entity(self.wid,'lab2','facility','Lab',
            definition={'park_role':'lab','location_id':'nublar'},state={'status':'active'})
        self.animal('d')
        self.care=DinosaurCare(self.g)

    def change(self,eid,**values):
        with self.m.transaction():
            _,es=self.m.snapshot()
            e=es[eid]
            e['state'].update(values)
            self.m.save(e)

    def animal(self,eid):
        s=initial_state(self.g.context()['date'])
        s.update(alive=True,health='stable',site_id='nublar',location_id='lab2',housing='lab_quarantine')
        self.st.add_entity(self.wid,eid,'dinosaur','Animal',
                           definition={'species_id':'velociraptor'},state=s)

    def enroll(self):
        StaffOperations(self.g).enroll('wu','dept_care','operations',3)
        assign_site(self.g,'wu','nublar')

    def prepare(self,qty=20):
        self.enroll()
        self.care.purchase('nublar','meat',qty,100,'food')

    def latest(self):
        return report(self.g)['latest']['animals']

    def stock(self):
        return self.care.status('nublar')['stock'][0]['quantity']

    def state(self,eid='d'):
        return self.m.snapshot()[1][eid]['state']

    def test_without_roster_no_feed(self):
        self.care.purchase('nublar','meat',10,100,'food')
        self.m.advance(1)
        self.assertEqual(self.stock(),10)
        self.assertEqual(self.latest()[0]['status'],'staff_unavailable')

    def test_feed_paid_stock(self):
        self.prepare()
        self.m.advance(1)
        self.assertEqual(self.stock(),19)
        self.assertEqual(self.latest()[0]['issued_units'],1)

    def test_next_day_biology(self):
        self.prepare()
        self.m.advance(2)
        self.assertEqual(self.state()['daily_ration_received'],1)
        self.assertEqual(self.state()['hunger'],0)

    def test_no_stock_no_purchase(self):
        self.enroll()
        self.m.advance(1)
        self.assertEqual(self.latest()[0]['status'],'stock_unavailable')
        self.assertEqual(self.care.status()['stock'],[])
        self.assertFalse(report(self.g)['latest']['automatic_purchase'])

    def test_partial_ration(self):
        self.prepare(1)
        self.change('d',growth_units=730)
        self.m.advance(1)
        self.assertEqual(self.latest()[0]['status'],'partial_feed')
        self.assertEqual(self.stock(),0)

    def test_priority_and_capacity(self):
        self.prepare()
        for i in range(5):
            self.animal('x'+str(i))
        self.change('x4',physical_condition=30)
        self.m.advance(1)
        self.assertEqual(self.latest()[0]['dinosaur_id'],'x4')
        self.assertEqual(sum(x['issued_units']>0 for x in self.latest()),4)

    def test_deceased_excluded(self):
        self.prepare()
        self.change('d',alive=False)
        self.m.advance(1)
        self.assertIsNone(report(self.g)['latest'])
        self.assertEqual(self.stock(),20)

    def test_inactive_lab(self):
        self.prepare()
        self.change('lab2',status='inactive')
        self.m.advance(1)
        self.assertEqual(self.latest()[0]['status'],'housing_unavailable')
        self.assertEqual(self.stock(),20)

    def test_inactive_department(self):
        self.prepare()
        self.change('dept_care',status='inactive')
        self.m.advance(1)
        self.assertEqual(self.latest()[0]['status'],'staff_unavailable')

    def test_employee_deceased(self):
        self.prepare()
        self.change('wu',alive=False)
        self.m.advance(1)
        self.assertEqual(self.latest()[0]['issued_units'],0)

    def test_leave(self):
        from datetime import date,timedelta
        self.prepare()
        w=StaffWellbeing(self.g)
        w.set_enabled(True)
        day=(date.fromisoformat(self.g.context()['date'])+timedelta(days=1)).isoformat()
        w.request_leave('wu',day,day)
        self.m.advance(1)
        self.assertEqual(self.latest()[0]['status'],'staff_unavailable')

    def test_daily_duplicate(self):
        self.prepare()
        self.m.advance(1)
        before=self.stock()
        with self.m.transaction():
            daily_care(self.m,self.g.context()['date'])
        self.assertEqual(self.stock(),before)

    def test_existing_manual_feed_not_duplicated(self):
        self.prepare()
        self.care.feed('d','meat',1,'wu','manual')
        with self.m.transaction():
            daily_care(self.m,self.g.context()['date'])
        self.assertEqual(self.stock(),19)
        self.assertEqual(self.latest()[0]['status'],'already_fed')

    def test_busy_worker(self):
        self.prepare()
        with self.m.transaction():
            daily_care(self.m,self.g.context()['date'],{'wu'})
        self.assertEqual(self.latest()[0]['status'],'staff_unavailable')

    def test_vet_review_without_treatment(self):
        self.prepare()
        self.change('d',physical_condition=30)
        self.m.advance(1)
        self.assertTrue(self.latest()[0]['veterinary_review_requested'])
        self.assertFalse(report(self.g)['latest']['treatment_performed'])
        self.assertEqual(self.state()['health'],'stable')

    def test_invalid_site_assignment(self):
        self.enroll()
        with self.assertRaises(ValueError):
            assign_site(self.g,'wu','sorna')

    def test_assignment_requires_department_enrollment(self):
        with self.assertRaises(ValueError):
            assign_site(self.g,'wu','nublar')

    def test_other_island_not_serviced(self):
        self.prepare()
        self.change('sorna',land_rights='leased')
        assign_site(self.g,'wu','sorna')
        self.m.advance(1)
        self.assertEqual(self.stock(),20)

    def test_readonly_report(self):
        self.prepare()
        before=self.m.conn.total_changes
        report(self.g)
        self.assertEqual(before,self.m.conn.total_changes)

    def test_rollback_stock_and_time(self):
        self.prepare()
        before=self.m.snapshot()
        with patch('jp_core.autonomous_care.daily_care',side_effect=RuntimeError('failure')):
            with self.assertRaises(RuntimeError):
                self.m.advance(1)
        self.assertEqual(self.m.snapshot(),before)
        self.assertEqual(self.stock(),20)

    def test_world_isolation(self):
        self.prepare()
        other=create_scenario(self.st,'other')
        self.assertEqual(report(CommandGateway(self.st,other))['roster'],[])

    def test_assignment_idempotent(self):
        self.enroll()
        self.assertEqual(assign_site(self.g,'wu','nublar')['status'],'unchanged')
