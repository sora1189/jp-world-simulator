import unittest,tempfile,json
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario,DATA
class ScenarioTest(unittest.TestCase):
 def test_seed(self):
  s=WorldStore(':memory:'); w=create_scenario(s,'A'); e={x['entity_id']:x for x in s.get_entities(w)}
  self.assertEqual(s.get_world(w)['current_date'],'1985-01-01'); self.assertEqual(e['ingen']['state']['cash_cents'],1000000000); self.assertEqual(e['wu']['state']['employment'],'unknown'); self.assertEqual(len(s.get_entities(w,'paddock')),0); self.assertEqual(len(e),53); self.assertTrue(all(x['state']['population']==0 for x in s.get_entities(w,'species'))); s.close()
 def test_isolation_and_reload(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'db'; s=WorldStore(p); a=create_scenario(s,'A'); b=create_scenario(s,'B'); s.record_event(a,'test',{}); s.close(); s=WorldStore(p); self.assertEqual(len(s.get_events(a)),2); self.assertEqual(len(s.get_events(b)),1); self.assertEqual(len(s.get_entities(a)),len(s.get_entities(b))); s.close()
 def test_invalid_reference(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'bad.json'; x=json.loads((DATA/'scenario_1985.json').read_text(encoding='utf-8')); x['entities'][0]['definition']['location_id']='missing'; p.write_text(json.dumps(x), encoding='utf-8'); s=WorldStore(':memory:'); self.assertRaises(ValueError,create_scenario,s,'bad',p); self.assertEqual(s.connection.execute('SELECT count(*) FROM worlds').fetchone()[0],0); s.close()
