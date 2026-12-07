import unittest
import json
import tempfile
import sqlite3
from contextlib import closing
from pathlib import Path
from jp_core.commands import validate, CommandGateway
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.reporting import render
from jp_core.gemini import Usage

class ReportingTest(unittest.TestCase):
    def test_multiple_read_only(self):
        s=WorldStore(':memory:')
        self.addCleanup(s.close)
        w=create_scenario(s,'test')
        g=CommandGateway(s,w)
        before=g.fingerprint()
        result=g.propose(json.dumps({'action':'query_many','args':{'topics':['research','overview']}}))
        self.assertEqual(result['status'],'report_many')
        self.assertEqual(g.fingerprint(),before)
        self.assertFalse(g.pending)
        self.assertIn('$10,000,000.00',render(result))
        self.assertIn('標本調査',render(result))
    def test_invalid_topics(self):
        for topics in ([],['research'],['research','research'],['research','advance'],['research',{}]):
            with self.assertRaises(ValueError):
                validate(json.dumps({'action':'query_many','args':{'topics':topics}}))
    def test_raw_report(self):
        r={'status':'report','result':{'lab_supplies':60}}
        self.assertIn('60個',render(r))
        self.assertEqual(json.loads(render(r,True)),r)
    def test_old_usage_migration(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'usage.db'
            with closing(sqlite3.connect(p)) as c,c:
                c.execute('CREATE TABLE ai_usage(id INTEGER PRIMARY KEY, ts REAL, model TEXT, status TEXT, input_tokens INTEGER, output_tokens INTEGER)')
                c.execute("INSERT INTO ai_usage VALUES(1,1,'old','ok',1,2)")
            u=Usage(p)
            row=u.reserve('new',12,450)
            u.finish(row,'ok',{},123)
            with closing(sqlite3.connect(p)) as c:
                self.assertEqual(c.execute('SELECT duration_ms FROM ai_usage ORDER BY id').fetchall(),[(None,),(123,)])
