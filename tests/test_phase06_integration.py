"""Offline end-to-end release checks using disposable SQLite files."""
import json
import tempfile
import unittest
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.memory import MemoryStore
from jp_core.negotiation import Negotiation
from jp_core.organization_memory import propose_note, approve_note, recall_notes
from jp_core.duties import Duties

class Model:
    def generate(self,text,context,system,validator):
        if 'offer' in context:
            raw=json.dumps({'decision':'counter','reply':'年収75000ドルを希望します。','counter_salary_cents':7500000})
        else:
            raw=json.dumps({'choice':context['available_options'][0]['id'],'priority':'high','reason':'研究のため'})
        validator(raw)
        return raw

class Phase06Integration(unittest.TestCase):
    def test_persistent_contract_research_and_accounting(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=str(Path(tmp)/'world.db')
            s=WorldStore(path)
            try:
                wid=create_scenario(s,'integration')
                g=CommandGateway(s,wid)
                for pid in ('wu','hammond','muldoon'):
                    g.m.hire(pid,0,'hire-'+pid)
                g.m.appoint('wu','dept_research')
                n=Negotiation(g)
                n.propose(Model(),'nedry',6000000,0,'staff')
            finally:
                s.close()
            s=WorldStore(path)
            try:
                g=CommandGateway(s,wid)
                n=Negotiation(g)
                self.assertEqual(n.approve_counter(n.counter_preview('nedry'))['staff_count'],16)
                approve_note(g,propose_note(g,'dept_research','基礎研究を優先する'))
                d=Duties(g)
                for action in ('buy_stock','start'):
                    p=d.propose(Model())
                    self.assertEqual(d.approve(p['proposal_id'])['action'],action)
                g.m.advance(30)
                self.assertEqual(g.context()['date'],'1985-01-31')
                self.assertEqual(g.context()['cash_cents'],973537097)
                self.assertEqual(g.m.snapshot()[1]['research_specimen']['state']['status'],'completed')
                self.assertEqual(g.context()['inventory']['lab_supplies'],0)
                self.assertEqual(d.scan()['options'][0]['quantity'],270)
                payroll=sum(e['payload']['payroll_cents'] for e in s.get_events(wid) if e['event_type']=='daily_accounting')
                self.assertEqual(payroll,7862903)
            finally:
                s.close()
    def test_legacy_memory_migration_and_role_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=str(Path(tmp)/'legacy.db')
            s=WorldStore(path)
            try:
                wid=create_scenario(s,'legacy')
                g=CommandGateway(s,wid)
                g.m.hire('wu',0,'wu')
                # Minimal pre-scope table: actual old records must survive additive migration.
                with s.connection:
                    s.connection.execute("""CREATE TABLE dialogue_memory(
                        id INTEGER PRIMARY KEY AUTOINCREMENT, world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
                        speaker_id TEXT NOT NULL, game_date TEXT NOT NULL, question TEXT NOT NULL, reply TEXT NOT NULL,
                        model TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
                    s.connection.execute("INSERT INTO dialogue_memory(world_id,speaker_id,game_date,question,reply) VALUES(?,?,?,?,?)",
                        (wid,'wu','1985-01-01','旧記録','秘密'))
            finally:
                s.close()
            s=WorldStore(path)
            try:
                m=MemoryStore(s)
                self.assertEqual(len(m.audit(wid,'wu')),1)
                self.assertEqual(m.recent(wid,'wu',access_scope='[]'),[])
                m.append(wid,'wu','1985-01-01','新記録','回答',access_scope='[]')
                self.assertEqual(len(m.recent(wid,'wu',access_scope='[]')),1)
            finally:
                s.close()
