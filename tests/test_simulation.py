import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.simulation import Simulation

class SimulationTest(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(":memory:")
        self.w=create_scenario(self.store,"A")
        self.sim=Simulation(self.store,self.w)
    def tearDown(self):
        self.store.close()
    def entity(self,eid):
        return next(e for e in self.store.get_entities(self.w) if e["entity_id"]==eid)
    def test_payroll_and_maintenance(self):
        result=self.sim.advance(31)
        self.assertEqual(result["current_date"],"1985-02-01")
        self.assertEqual(self.entity("ingen")["state"]["cash_cents"],1_000_000_000-6_000_000-3_100_000)
    def test_research_completion_and_stop(self):
        self.sim.start_project("research_specimen",3,1000,2)
        result=self.sim.advance(30)
        self.assertEqual(result["advanced_days"],3)
        self.assertEqual(result["stop_reason"],"project_completed")
        self.assertEqual(self.entity("tech_specimen")["state"]["status"],"available")
        self.assertEqual(self.entity("research_specimen")["state"]["assigned_staff"],0)
        self.sim.start_project("research_ancient_dna",2,1000)
    def test_prerequisites_and_land(self):
        with self.assertRaises(ValueError):
            self.sim.start_project("research_ancient_dna",2,1000)
        with self.assertRaises(ValueError):
            self.sim.start_project("visitor_center",2,1000)
        self.assertEqual(len(self.store.get_events(self.w)),1)
    def test_staff_and_negative_cost(self):
        with self.assertRaises(ValueError):
            self.sim.start_project("research_specimen",3,1000,12)
        with self.assertRaises(ValueError):
            self.sim.start_project("research_specimen",3,-1)
    def test_insufficient_funds(self):
        with self.sim.transaction():
            e=self.entity("ingen")
            e["state"]["cash_cents"]=0
            self.sim.save(e)
        result=self.sim.advance(7)
        self.assertEqual(result["advanced_days"],0)
        self.assertEqual(result["stop_reason"],"insufficient_funds")
        self.assertEqual(result["current_date"],"1985-01-01")
    def test_world_isolation(self):
        b=create_scenario(self.store,"B")
        self.sim.advance(1)
        self.assertEqual(self.store.get_world(b)["current_date"],"1985-01-01")
    def test_construction_with_rights(self):
        with self.sim.transaction():
            e=self.entity("nublar")
            e["state"]["land_rights"]="leased"
            self.sim.save(e)
        self.sim.start_project("power",2,1000)
        self.assertEqual(self.sim.advance(7)["advanced_days"],2)
        self.assertEqual(self.entity("power")["state"]["status"],"active")
