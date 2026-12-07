import unittest
import tempfile
import json
from pathlib import Path
from jp_core.gemini import GeminiParser, GeminiError, Usage
from jp_core.recovery import ResilientParser

class RecoveryTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.usage=Usage(Path(self.tmp.name)/'usage.db',clock=lambda:100000)
        self.now=1000
        self.calls=[]
    def parser(self,model,failures):
        def transport(key,path,payload):
            self.calls.append(model)
            if failures:
                error=failures.pop(0)
                if error: raise GeminiError(error)
            return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps({'action':'query','args':{'topic':'overview'}})}]}}]}
        return GeminiParser(model,self.usage,key='fake',transport=transport)
    def router(self,p,b=None):
        return ResilientParser(p,b,clock=lambda:self.now,sleep=lambda _:None)
    def test_retry(self):
        p=self.parser('gemini-primary',['Gemini HTTP 503'])
        r=self.router(p)
        r.parse('test',{})
        self.assertEqual(len(self.calls),2)
        self.assertEqual(r.last_model,p.model)
    def test_backup_and_cooldown(self):
        p=self.parser('gemini-primary',['Gemini HTTP 503']*2)
        b=self.parser('gemini-backup',[])
        r=self.router(p,b)
        r.parse('test',{})
        self.assertEqual(r.last_model,b.model)
        r.parse('test',{})
        self.assertEqual(self.calls,[p.model,p.model,b.model,b.model])
        self.now+=61
        r.parse('test',{})
        self.assertEqual(r.last_model,p.model)
    def test_hard_failure_no_backup(self):
        p=self.parser('gemini-primary',['Gemini HTTP 403'])
        b=self.parser('gemini-backup',[])
        r=self.router(p,b)
        with self.assertRaises(GeminiError): r.parse('test',{})
        r.reconnect()
        with self.assertRaises(GeminiError): r.parse('test',{})
        self.assertEqual(self.calls,[p.model])
    def test_manual_reconnect(self):
        p=self.parser('gemini-primary',['Gemini HTTP 503']*2)
        r=self.router(p)
        with self.assertRaises(GeminiError): r.parse('test',{})
        r.reconnect()
        r.parse('test',{})
        self.assertEqual(r.last_model,p.model)
    def test_quota_not_bypassed(self):
        p=self.parser('gemini-primary',['Gemini HTTP 503'])
        p.rpm=1
        b=self.parser('gemini-backup',[])
        r=self.router(p,b)
        with self.assertRaises(GeminiError): r.parse('test',{})
        self.assertEqual(self.calls,[p.model])
