import json
import tempfile
import unittest
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.plans import Plans, options, validate

class Model:
    def __init__(self): self.calls=0
    def generate(self,text,context,system,validator):
        self.calls+=1
        assert 'future film events' in system
        raw=json.dumps({'choice':context['available_plans'][0]['id'],'reason':'目標のため','steps':['条件を確認する']})
        validator(raw)
        return raw

class PlansTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'plans'))
        self.p=Plans(self.g)
    def hire(self,p):
        self.g.m.hire(p,0,'hire-'+p)
    def test_research_authority(self):
        self.hire('wu')
        self.assertEqual(options(self.g,'wu'),[])
        self.g.m.appoint('wu','dept_research')
        self.assertEqual(options(self.g,'wu')[0]['option']['quantity'],60)
    def test_no_options_no_api(self):
        self.hire('wu')
        m=Model()
        self.assertEqual(self.p.propose(m,'wu')['status'],'no_options')
        self.assertEqual(m.calls,0)
    def test_plan_dedup_and_no_execution(self):
        self.hire('wu')
        self.g.m.appoint('wu','dept_research')
        m=Model()
        before=self.g.fingerprint()
        a=self.p.propose(m,'wu')
        self.assertEqual(a['status'],'proposed')
        self.assertEqual(self.p.propose(m,'wu')['status'],'unchanged')
        self.assertEqual(m.calls,1)
        self.assertEqual(self.g.fingerprint(),before)
        self.assertFalse(self.g.pending)
        self.assertFalse(self.p.current('wu')['stale'])
        self.g.m.buy_stock('lab_supplies',60,10000,'stock')
        self.assertTrue(self.p.current('wu')['stale'])
        self.assertEqual(self.p.propose(m,'wu')['plan']['selected']['option']['command']['action'],'start')
    def test_drafts_and_salary(self):
        self.hire('nedry')
        self.hire('hammond')
        self.assertEqual([x['kind'] for x in options(self.g,'nedry')],['draft_only','discussion_only'])
        self.assertEqual(options(self.g,'hammond')[0]['kind'],'draft_only')
        with self.g.m.transaction():
            e=self.g.m.snapshot()[1]['nedry']
            e['state']['annual_salary_cents']=7500000
            self.g.m.save(e)
        self.assertEqual(len(options(self.g,'nedry')),1)
    def test_invalid_choice(self):
        for raw in ('{"choice":"bad","reason":"x","steps":["x"]}',
                    '{"choice":"a","reason":"x","steps":[]}',
                    '{"choice":"a","choice":"a","reason":"x","steps":["x"]}'):
            with self.assertRaises(ValueError): validate(raw,{'a'})
    def test_none_cached(self):
        self.hire('hammond')
        class NoneModel:
            def generate(self,*args): return '{"choice":"none","reason":"保留","steps":[]}'
        self.assertEqual(self.p.propose(NoneModel(),'hammond')['status'],'no_recommendation')
        self.assertEqual(self.p.propose(None,'hammond')['status'],'unchanged')
    def test_changed_during_generation(self):
        self.hire('wu')
        self.g.m.appoint('wu','dept_research')
        g=self.g
        class Changed(Model):
            def generate(self,*args):
                raw=super().generate(*args)
                g.m.buy_stock('lab_supplies',60,10000,'stock')
                return raw
        with self.assertRaises(ValueError): self.p.propose(Changed(),'wu')
        self.assertEqual(self.p.history('wu'),[])
    def test_persistence_and_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=str(Path(tmp)/'plans.db')
            s=WorldStore(path)
            try:
                wid=create_scenario(s,'one')
                g=CommandGateway(s,wid)
                g.m.hire('hammond',0,'h')
                Plans(g).propose(Model(),'hammond')
            finally:
                s.close()
            s=WorldStore(path)
            try:
                p=Plans(CommandGateway(s,wid))
                self.assertFalse(p.current('hammond')['stale'])
                self.assertEqual(p.propose(None,'hammond')['status'],'unchanged')
                other=create_scenario(s,'other')
                self.assertEqual(Plans(CommandGateway(s,other)).history('hammond'),[])
            finally:
                s.close()
