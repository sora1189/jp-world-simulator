import json
import tempfile
import unittest
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.plans import Plans
from jp_core.gemini import GeminiParser, GeminiError, Usage
from jp_core.recovery import ResilientParser

class PlanValidationTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'validation'))
        self.g.m.hire('wu',0,'wu')
        self.g.m.appoint('wu','dept_research')
        self.p=Plans(self.g)
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.u=Usage(Path(tmp.name)/'usage.db',clock=lambda:100000)
        self.calls=[]
        self.outputs=[]
        def transport(key,path,payload):
            self.calls.append(payload)
            return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':self.outputs.pop(0)}]}}]}
        self.primary=GeminiParser('gemini-primary',self.u,key='fake',transport=transport)
        self.router=ResilientParser(self.primary)
    def good(self):
        return json.dumps({'choice':'research_progress:stock_research_specimen','reason':'資材が必要','steps':['承認を求める']})
    def test_schema_and_success(self):
        self.outputs.append(self.good())
        before=self.g.fingerprint()
        result=self.p.propose(self.router,'wu')
        schema=self.calls[0]['generationConfig']['responseSchema']
        self.assertEqual(schema['properties']['choice']['enum'],['none','research_progress:stock_research_specimen'])
        self.assertEqual(result['status'],'proposed')
        self.assertEqual(before,self.g.fingerprint())
    def test_bad_plan_retry_manually(self):
        self.outputs.extend([json.dumps({'choice':'stock_research_specimen','reason':'必要','steps':['確認']}),self.good()])
        before=self.g.fingerprint()
        with self.assertRaisesRegex(GeminiError,'Invalid plan choice'):
            self.p.propose(self.router,'wu')
        self.assertFalse(self.primary.disabled)
        self.assertEqual(self.p.history('wu'),[])
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.p.propose(self.router,'wu')['status'],'proposed')
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.g.fingerprint(),before)
    def test_bad_json_sanitized(self):
        self.outputs.append('secret-untrusted-output')
        with self.assertRaisesRegex(GeminiError,'Invalid JSON or plan format') as cm:
            self.p.propose(self.router,'wu')
        self.assertNotIn('secret-untrusted-output',str(cm.exception))
        self.assertFalse(self.primary.disabled)
        self.assertEqual(self.p.history('wu'),[])
    def test_failed_attempt_counts_towards_quota(self):
        self.primary.rpm=1
        self.outputs.extend(['{}',self.good()])
        with self.assertRaises(GeminiError): self.p.propose(self.router,'wu')
        with self.assertRaisesRegex(GeminiError,'quota'):
            self.p.propose(self.router,'wu')
        self.assertEqual(len(self.calls),1)
    def test_executable_command_still_hard_failure(self):
        self.outputs.append('{"action":"receipt","args":{}}')
        with self.assertRaises(GeminiError): self.router.parse('test',{})
        self.assertTrue(self.primary.disabled)
        self.router.reconnect()
        with self.assertRaisesRegex(GeminiError,'Hard failure'):
            self.router.parse('test',{})
        self.assertEqual(len(self.calls),1)
