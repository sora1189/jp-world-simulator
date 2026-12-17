"""Phase 07-13: provenance-backed causal chains and bounded divergent history.

Derived story beats describe *observed* changes and executive choices. A
choice records narrative priority only: it cannot execute management actions.
No imagined casualties, fabricated storms, money movements, Gemini calls,
or alterations to authoritative entities. All identifiers are world-scoped.
"""
import json
from datetime import date

from .world_incidents import WorldIncidents

# Root incident -> consequence label. Each is a review implication, not damage.
IMPLICATIONS = {
    'security_coverage_gap': ('security_review_required', 2),
    'research_supply_pressure': ('research_continuity_review', 2),
    'maintenance_review_due': ('maintenance_planning_review', 2),
    'storm_exposure': ('weather_response_review', 2),
    'cash_runway_pressure': ('financial_contingency_review', 2),
}
CHOICES = ('monitor', 'prioritize_review')
MAX_LIMIT = 100


class CausalHistory:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m
        self.incidents=WorldIncidents(gateway)

    def _exists(self,table):
        return bool(self.m.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (table,)).fetchone())

    def _tables(self):
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS causal_history_config(
            world_id TEXT PRIMARY KEY REFERENCES worlds(world_id) ON DELETE CASCADE,
            enabled INTEGER NOT NULL CHECK(enabled IN(0,1)),
            start_event_id INTEGER NOT NULL DEFAULT 0
        )""")
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS causal_story_arcs(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            rule_id TEXT NOT NULL,
            subject_id TEXT NOT NULL,
            occurrence INTEGER NOT NULL CHECK(occurrence>=1),
            root_event_id INTEGER NOT NULL REFERENCES events(id),
            implication TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN('watch','review_due','closed')),
            choice TEXT,
            choice_event_id INTEGER REFERENCES events(id),
            resolution_event_id INTEGER REFERENCES events(id),
            opened_date TEXT NOT NULL,
            updated_date TEXT NOT NULL,
            PRIMARY KEY(world_id,rule_id,subject_id,occurrence)
        )""")

    def enabled(self):
        if not self._exists('causal_history_config'):
            return False
        row=self.m.conn.execute("""SELECT enabled FROM causal_history_config
            WHERE world_id=?""",(self.m.world_id,)).fetchone()
        return bool(row and row['enabled'])

    def set_enabled(self,enabled):
        if type(enabled) is not bool:
            raise ValueError('enabled must be boolean')
        with self.m.transaction():
            now=self.g.context()['date']
            if self.enabled()==enabled:
                return self.status()
            self._tables()
            self.m.conn.execute("""INSERT INTO causal_history_config
                (world_id,enabled,start_event_id) VALUES(?,?,?)
                ON CONFLICT(world_id) DO UPDATE SET
                enabled=excluded.enabled,start_event_id=excluded.start_event_id""",
                (self.m.world_id,int(enabled),self.m.conn.execute(
                    "SELECT COALESCE(MAX(id),0) FROM events WHERE world_id=?",
                    (self.m.world_id,)).fetchone()[0]))
            self.m.event(now,'causal_history_setting',{
                'enabled':enabled,'action_executed':False,'api_calls':0})
            return self.status()

    def _root_events(self,day):
        """Start at opt-in; never manufacture history for earlier game days."""
        cutoff=self.m.conn.execute("""SELECT start_event_id
            FROM causal_history_config WHERE world_id=?""",
            (self.m.world_id,)).fetchone()['start_event_id']
        rows=self.m.conn.execute("""SELECT id,game_date,payload_json
            FROM events WHERE world_id=? AND game_date<=? AND id>?
            AND event_type='world_incident_opened' ORDER BY id""",
            (self.m.world_id,day,cutoff))
        for r in rows:
            p=json.loads(r['payload_json'])
            if p['rule_id'] in IMPLICATIONS:
                yield {'event_id':r['id'],'game_date':r['game_date'],
                       'rule_id':p['rule_id'],'subject_id':p['subject_id'],
                       'occurrence':p.get('occurrences',1)}

    def _arcs(self):
        if not self._exists('causal_story_arcs'):
            return []
        return [dict(r) for r in self.m.conn.execute("""SELECT *
            FROM causal_story_arcs WHERE world_id=? ORDER BY
            root_event_id,rule_id,subject_id""",(self.m.world_id,))]

    def _recent_resolution(self,root,day):
        for r in self.m.conn.execute("""SELECT id,game_date,payload_json
            FROM events WHERE world_id=? AND game_date<=?
            AND id>? AND event_type='world_incident_resolved'
            ORDER BY id""",(self.m.world_id,day,root)):
            yield r

    def tick(self):
        """Idempotent daily reconciliation; local warnings may not be physical."""
        with self.m.transaction():
            day=self.g.context()['date']
            if not self.enabled():
                return {'status':'disabled','date':day,'created':0,
                        'promoted':0,'closed':0,'api_calls':0}
            if not self.incidents.enabled():
                # Causal engine never activates 07-12 on the user's behalf.
                return {'status':'incident_engine_disabled','date':day,
                        'created':0,'promoted':0,'closed':0,'api_calls':0}
            if self.m.conn.execute("""SELECT 1 FROM events WHERE world_id=?
                AND game_date=? AND event_type='causal_history_daily_cycle'
                LIMIT 1""",(self.m.world_id,day)).fetchone():
                return {'status':'unchanged','date':day,'created':0,
                        'promoted':0,'closed':0,'api_calls':0}
            self._tables()
            existing={(a['rule_id'],a['subject_id'],a['occurrence']):a
                      for a in self._arcs()}
            out={'status':'processed','date':day,'created':0,
                 'promoted':0,'closed':0,'api_calls':0,
                 'action_executed':False}
            # Opening a fresh narrative consequence is tied to a specific
            # authoritative incident occurrence, not a random roll.
            for root in self._root_events(day):
                key=(root['rule_id'],root['subject_id'],root['occurrence'])
                if key in existing:
                    continue
                implication,delay=IMPLICATIONS[root['rule_id']]
                payload={'rule_id':root['rule_id'],
                         'subject_id':root['subject_id'],
                         'occurrence':root['occurrence'],
                         'parent_event_id':root['event_id'],
                         'implication':implication,
                         'consequence_kind':'review_only',
                         'action_executed':False,
                         'external_work_executed':False}
                self.m.conn.execute("""INSERT INTO causal_story_arcs(
                    world_id,rule_id,subject_id,occurrence,root_event_id,
                    implication,status,choice,choice_event_id,
                    resolution_event_id,opened_date,updated_date)
                    VALUES(?,?,?,?,?,?,'watch',NULL,NULL,NULL,?,?)""",
                    (self.m.world_id,*key,root['event_id'],implication,
                     root['game_date'],day))
                self.m.event(day,'causal_implication_observed',payload)
                existing[key]={
                    'rule_id':root['rule_id'],
                    'subject_id':root['subject_id'],
                    'occurrence':root['occurrence'],
                    'root_event_id':root['event_id'],
                    'implication':implication,
                    'status':'watch','choice':None,'choice_event_id':None,
                    'resolution_event_id':None,
                    'opened_date':root['game_date'],
                    'updated_date':day}
                out['created']+=1
            # Every arc either resolves after a real 07-12 "resolved" event,
            # or remains a warning. No fictional damage or secondary loops.
            for key,arc in sorted(existing.items()):
                if arc['status']=='closed':
                    continue
                resolved=None
                for ev in self._recent_resolution(arc['root_event_id'],day):
                    p=json.loads(ev['payload_json'])
                    if (p['rule_id']==arc['rule_id'] and
                        p['subject_id']==arc['subject_id']):
                        resolved=ev
                        break
                if resolved:
                    self.m.conn.execute("""UPDATE causal_story_arcs
                        SET status='closed',resolution_event_id=?,updated_date=?
                        WHERE world_id=? AND rule_id=? AND subject_id=?
                        AND occurrence=?""",
                        (resolved['id'],day,self.m.world_id,*key))
                    self.m.event(day,'causal_arc_closed',{
                        'root_event_id':arc['root_event_id'],
                        'parent_event_id':resolved['id'],
                        'rule_id':arc['rule_id'],'subject_id':arc['subject_id'],
                        'occurrence':arc['occurrence'],
                        'choice':arc['choice'],
                        'outcome':'trigger_cleared',
                        'action_executed':False})
                    out['closed']+=1
                elif (arc['status']=='watch' and
                      (date.fromisoformat(day)-
                       date.fromisoformat(arc['opened_date'])).days >=
                      IMPLICATIONS[arc['rule_id']][1]):
                    self.m.conn.execute("""UPDATE causal_story_arcs
                        SET status='review_due',updated_date=?
                        WHERE world_id=? AND rule_id=? AND subject_id=?
                        AND occurrence=?""",
                        (day,self.m.world_id,*key))
                    self.m.event(day,'causal_consequence_review_due',{
                        'root_event_id':arc['root_event_id'],
                        'parent_event_id':arc['root_event_id'],
                        'rule_id':arc['rule_id'],'subject_id':arc['subject_id'],
                        'occurrence':arc['occurrence'],
                        'implication':arc['implication'],
                        'consequence_kind':'review_only',
                        'action_executed':False})
                    out['promoted']+=1
            self.m.event(day,'causal_history_daily_cycle',{
                'created':out['created'],'promoted':out['promoted'],
                'closed':out['closed'],'api_calls':0})
            return out

    def _validate_limit(self,limit):
        if type(limit) is not int or not 1<=limit<=MAX_LIMIT:
            raise ValueError('件数は1～100の整数です。')

    def status(self,limit=30):
        self.g.context()
        self._validate_limit(limit)
        arcs=list(reversed(self._arcs()))[:limit]
        return {'enabled':self.enabled(),
                'incident_engine_enabled':self.incidents.enabled(),
                'date':self.g.context()['date'],
                'arcs':arcs,
                'interpretation':'evidence_based_review_history_not_physical_damage',
                'action_executed':False,'api_calls':0}

    def choose(self,rule_id,subject_id,occurrence,choice):
        """User decision changes only the narrative branch, not the world."""
        if (type(rule_id) is not str or not rule_id or len(rule_id)>80 or
            type(subject_id) is not str or not subject_id or len(subject_id)>80 or
            type(occurrence) is not int or occurrence<=0 or
            choice not in CHOICES or type(choice) is not str):
            raise ValueError('イベント、発生回数または選択が不正です。')
        with self.m.transaction():
            day=self.g.context()['date']
            if not self.enabled():
                raise ValueError('因果履歴エンジンは無効です。')
            row=self.m.conn.execute("""SELECT * FROM causal_story_arcs
                WHERE world_id=? AND rule_id=? AND subject_id=?
                AND occurrence=?""",(self.m.world_id,rule_id,subject_id,
                                      occurrence)).fetchone()
            if row is None or row['status']=='closed':
                raise ValueError('選択可能な進行中の因果イベントがありません。')
            if row['choice'] is not None:
                if row['choice']==choice:
                    return {'status':'unchanged','choice':choice,
                            'action_executed':False}
                raise ValueError('確定済みの歴史上の選択は書き換えられません。')
            payload={'rule_id':rule_id,'subject_id':subject_id,
                     'occurrence':occurrence,'parent_event_id':row['root_event_id'],
                     'choice':choice,
                     'meaning':('watch_without_operational_changes' if choice=='monitor'
                                else 'record_executive_review_priority'),
                     'action_executed':False,'external_work_executed':False}
            self.m.event(day,'causal_history_choice_recorded',payload)
            choice_id=self.m.conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            self.m.conn.execute("""UPDATE causal_story_arcs
                SET choice=?,choice_event_id=?,updated_date=?
                WHERE world_id=? AND rule_id=? AND subject_id=?
                AND occurrence=?""",
                (choice,choice_id,day,self.m.world_id,rule_id,subject_id,occurrence))
            return {'status':'recorded','choice':choice,
                    'choice_event_id':choice_id,'action_executed':False}

    def timeline(self,limit=30):
        self.g.context()
        self._validate_limit(limit)
        kinds=('causal_implication_observed','causal_consequence_review_due',
               'causal_arc_closed','causal_history_choice_recorded')
        placeholders=','.join('?' for _ in kinds)
        rows=self.m.conn.execute(f"""SELECT id,game_date,event_type,payload_json
            FROM events WHERE world_id=? AND event_type IN ({placeholders})
            ORDER BY id DESC LIMIT ?""",(self.m.world_id,*kinds,limit))
        return [{'event_id':r['id'],'date':r['game_date'],
                 'event_type':r['event_type'],
                 'payload':json.loads(r['payload_json'])} for r in rows]

    def branches(self,rule_id,subject_id,occurrence):
        """Counterfactual branch preview, never a new playable save."""
        if (type(rule_id) is not str or not rule_id or len(rule_id)>80 or
            type(subject_id) is not str or not subject_id or len(subject_id)>80 or
            type(occurrence) is not int or occurrence<=0):
            raise ValueError('不正なイベント指定です。')
        self.g.context()
        arc=next((a for a in self._arcs()
                  if (a['rule_id'],a['subject_id'],a['occurrence'])==
                  (rule_id,subject_id,occurrence)),None)
        if arc is None:
            raise ValueError('因果イベントが見つかりません。')
        return {'root_event_id':arc['root_event_id'],
                'selected':arc['choice'],
                'actual_outcome':('trigger_cleared' if arc['status']=='closed'
                                  else 'pending'),
                'paths':[
                    {'choice':'monitor','outcome':'watch_without_operational_changes',
                     'hypothetical':arc['choice']!='monitor'},
                    {'choice':'prioritize_review',
                     'outcome':'executive_review_priority_recorded_only',
                     'hypothetical':arc['choice']!='prioritize_review'}],
                'is_playable_world_fork':False,'action_executed':False,'api_calls':0}
