import unittest
from unittest.mock import patch
from datetime import date,timedelta
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dino_research import DinoResearch,STAGES
from jp_core.embryo_batches import EmbryoBatches
from jp_core.embryo_inventory import EmbryoInventory
from jp_core.dinosaur_lifecycle import DinosaurLifecycle
from jp_core.staff_operations import StaffOperations
from jp_core.autonomous_care import assign_site
from jp_core.dinosaur_care import DinosaurCare
from jp_core.veterinary import assign_vet,purchase,report,daily_veterinary,LIFESPAN


class VeterinaryTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'vet')
        self.g=CommandGateway(self.st,self.wid)
        self.m=self.g.m
        self.m.hire('wu',0,'hire')
        self.change('nublar',land_rights='leased')
        self.change('dept_care',status='active',head_id='wu')
        self.st.add_entity(self.wid,'lab2','facility','Lab',
            definition={'park_role':'lab','location_id':'nublar'},state={'status':'active'})
        for stage,tid in STAGES:
            self.change(tid,status='available')
            DinoResearch(self.g).record('velociraptor',stage,'wu','Review')
        b=EmbryoBatches(self.g)
        b.create('batch','velociraptor','nublar','lab2','wu',1,'Plan')
        b.decide('batch','approve')
        i=EmbryoInventory(self.g)
        i.register('e','batch','wu','Record')
        i.transition('e','incubating','wu','Record')
        i.transition('e','viability_review','wu','Record')
        DinosaurLifecycle(self.g).hatch('e','d','wu','Hatch')

    def change(self,eid,**values):
        with self.m.transaction():
            _,es=self.m.snapshot()
            e=es[eid]
            e['state'].update(values)
            self.m.save(e)

    def state(self,eid='d'):
        return self.m.snapshot()[1][eid]['state']

    def assign(self):
        StaffOperations(self.g).enroll('wu','dept_care','operations',3)
        assign_vet(self.g,'wu','nublar')

    def buy(self,units=5):
        purchase(self.g,'nublar',units,100,'medical')

    def latest(self):
        return report(self.g)['latest']['animals'][0]

    def test_disease_pressure(self):
        self.change('d',nutrition=20)
        self.m.advance(1)
        self.assertEqual(self.state()['illness_load'],10)

    def test_disease_declines_good_environment(self):
        self.change('d',illness_load=30)
        self.m.advance(1)
        self.assertEqual(self.state()['illness_load'],27)

    def test_no_vet_no_treatment(self):
        self.change('d',physical_condition=40)
        self.buy()
        self.m.advance(1)
        self.assertEqual(self.latest()['status'],'vet_unavailable')
        self.assertEqual(report(self.g)['stock']['nublar'],5)

    def test_purchase_cash(self):
        before=self.g.context()['cash_cents']
        self.buy()
        self.assertEqual(self.g.context()['cash_cents'],before-500)

    def test_duplicate_purchase_reference(self):
        self.buy()
        with self.assertRaises(ValueError):
            self.buy()
        self.assertEqual(report(self.g)['stock']['nublar'],5)

    def test_invalid_purchase(self):
        for n in (0,-1,True):
            with self.assertRaises(ValueError):
                purchase(self.g,'nublar',n,100,'bad')

    def test_enrollment_required(self):
        with self.assertRaises(ValueError):
            assign_vet(self.g,'wu','nublar')

    def test_assign_idempotent(self):
        self.assign()
        self.assertEqual(assign_vet(self.g,'wu','nublar')['status'],'unchanged')

    def test_examination_without_supply(self):
        self.assign()
        self.change('d',physical_condition=40)
        self.m.advance(1)
        self.assertEqual(self.latest()['status'],'examined_no_supplies')
        self.assertEqual(self.state()['health'],'needs_care')

    def test_treatment_consumes_supply(self):
        self.assign()
        self.buy()
        self.change('d',physical_condition=40,illness_load=50)
        self.m.advance(1)
        self.assertEqual(self.latest()['status'],'treated')
        self.assertEqual(report(self.g)['stock']['nublar'],4)
        self.assertEqual(self.state()['physical_condition'],48)
        self.assertEqual(self.state()['illness_load'],27)

    def test_vet_not_double_booked_as_feeder(self):
        self.assign()
        assign_site(self.g,'wu','nublar')
        DinosaurCare(self.g).purchase('nublar','meat',10,100,'food')
        self.change('d',physical_condition=40)
        self.buy()
        self.m.advance(1)
        self.assertEqual(self.latest()['status'],'treated')
        self.assertEqual(DinosaurCare(self.g).status()['stock'][0]['quantity'],10)

    def test_busy_vet(self):
        self.assign()
        self.change('d',physical_condition=40)
        with self.m.transaction():
            daily_veterinary(self.m,self.g.context()['date'],{'wu'})
        self.assertEqual(self.latest()['status'],'vet_unavailable')

    def test_deactivated_vet(self):
        self.assign()
        self.change('wu',alive=False)
        self.change('d',physical_condition=40)
        self.m.advance(1)
        self.assertEqual(self.latest()['status'],'vet_unavailable')

    def test_zero_condition_grace(self):
        self.change('d',physical_condition=0,nutrition=0)
        self.m.advance(2)
        self.assertTrue(self.state()['alive'])
        self.assertEqual(self.state()['zero_condition_days'],2)

    def test_mortality_updates_counts(self):
        self.change('d',physical_condition=0,nutrition=0)
        self.m.advance(3)
        self.assertFalse(self.state()['alive'])
        self.assertEqual(self.state()['death_cause'],'prolonged_zero_condition')
        self.assertEqual(self.state('ingen')['dinosaur_count'],0)
        self.assertEqual(self.state('velociraptor')['population'],0)
        self.m.advance(1)
        self.assertEqual(self.state('ingen')['dinosaur_count'],0)

    def test_age_limit(self):
        birth=(date.fromisoformat(self.g.context()['date'])-
               timedelta(days=LIFESPAN['velociraptor']-1)).isoformat()
        self.change('d',hatched_date=birth)
        self.m.advance(1)
        self.assertEqual(self.state()['death_cause'],'age_limit')

    def test_treatment_prevents_zero_condition_death(self):
        self.assign()
        self.buy()
        self.change('d',physical_condition=0,nutrition=0,zero_condition_days=2)
        self.m.advance(1)
        self.assertTrue(self.state()['alive'])
        self.assertEqual(self.state()['zero_condition_days'],0)

    def test_duplicate_daily(self):
        self.assign()
        self.buy()
        self.change('d',physical_condition=40)
        self.m.advance(1)
        before=self.m.snapshot()
        with self.m.transaction():
            daily_veterinary(self.m,self.g.context()['date'])
        self.assertEqual(before,self.m.snapshot())
        self.assertEqual(report(self.g)['stock']['nublar'],4)

    def test_readonly_report(self):
        before=self.m.conn.total_changes
        report(self.g)
        self.assertEqual(before,self.m.conn.total_changes)

    def test_world_isolation(self):
        self.assign()
        self.buy()
        other=create_scenario(self.st,'other')
        r=report(CommandGateway(self.st,other))
        self.assertEqual(r['stock'],{})
        self.assertEqual(r['vets'],[])

    def test_rollback_daily(self):
        self.change('d',physical_condition=0,nutrition=0,zero_condition_days=2)
        self.change('velociraptor',population=0)
        before=self.m.snapshot()
        with self.assertRaises(ValueError):
            self.m.advance(1)
        self.assertEqual(before,self.m.snapshot())

    def test_manual_death_not_repeated(self):
        DinosaurLifecycle(self.g).health('d','deceased','wu','Record')
        self.m.advance(1)
        self.assertEqual(self.state('ingen')['dinosaur_count'],0)
