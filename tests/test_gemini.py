import json
import tempfile
import unittest
from pathlib import Path
from jp_core.gemini import GeminiParser, Usage, list_models

class GeminiTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'usage.db'
        self.u=Usage(self.path,clock=lambda:100000)
    def tearDown(self):
        self.tmp.cleanup()
    def response(self,key,path,payload):
        return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps({'action':'advance','args':{'days':7}})}]}}], 'usageMetadata':{'promptTokenCount':100,'candidatesTokenCount':20}}
    def test_parse(self):
        p=GeminiParser('gemini-test',self.u,key='fake',transport=self.response)
        self.assertEqual(json.loads(p.parse('1週間進めて',{}))['args']['days'],7)
    def test_persistent_quota(self):
        p=GeminiParser('gemini-test',self.u,key='fake',rpm=1,transport=self.response)
        p.parse('test',{})
        p=GeminiParser('gemini-test',Usage(self.path,clock=lambda:100000),key='fake',rpm=1,transport=self.response)
        with self.assertRaises(RuntimeError): p.parse('test',{})
    def test_reject_bad_output(self):
        def bad(*args):
            return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'{"action":"receipt","args":{}}'}]}}]}
        p=GeminiParser('gemini-test',self.u,key='fake',transport=bad)
        with self.assertRaises(RuntimeError): p.parse('test',{})
        self.assertTrue(p.disabled)
    def test_model_listing(self):
        def fake(key,path):
            return {'models':[{'name':'models/gemini-test','displayName':'Test','supportedGenerationMethods':['generateContent']},{'name':'models/embedding','supportedGenerationMethods':['embedContent']}]}
        self.assertEqual(list_models('fake',fake),[{'id':'gemini-test','name':'Test'}])
