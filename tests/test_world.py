import tempfile
import unittest
from pathlib import Path
from jp_core.world import WorldStore

class WorldStoreTest(unittest.TestCase):
    def test_create_and_reload(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'test.db'
            s=WorldStore(path)
            a=s.create_world('A')
            b=s.create_world('B')
            s.add_entity(a,'p1','person','Henry',definition={'role':'research'},state={'mood':0})
            s.record_event(a,'created',{'note':'テスト'})
            self.assertEqual(len(s.get_entities(b)),0)
            self.assertEqual(s.get_entities(a)[0]['state']['mood'],0)
            s.close()
            s=WorldStore(path)
            self.assertEqual(s.get_entities(a)[0]['name'],'Henry')
            self.assertEqual(s.get_events(a)[0]['payload']['note'],'テスト')
            s.close()

    def test_invalid_category_rejected(self):
        s=WorldStore(':memory:')
        w=s.create_world('Test')
        with self.assertRaises(ValueError):
            s.add_entity(w,'x','made_up_type','X')
        s.close()

if __name__=='__main__':
    unittest.main()
