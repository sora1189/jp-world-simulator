"""Phase 07-01: deterministic, persistent observations, never automatic spending."""
import json
import hashlib
from .duties import research_options

def signals(gateway):
    head,options=research_options(gateway)
    return [{'department':'dept_research','head_id':head,'option':o} for o in options]

class Autonomy:
    def __init__(self,gateway):
        self.g=gateway
    def scan(self):
        """Reconcile current candidates with the last recorded observation.
        Only changed candidate sets produce an event, including clearing a set.
        """
        with self.g.m.transaction():
            day=self.g.context()['date']
            candidates=signals(self.g)
            signature=hashlib.sha256(json.dumps(candidates,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            row=self.g.m.conn.execute("""SELECT payload_json FROM events
                WHERE world_id=? AND event_type='autonomy_observation' AND game_date<=?
                ORDER BY id DESC LIMIT 1""",(self.g.m.world_id,day)).fetchone()
            prior=json.loads(row['payload_json']) if row else None
            changed=(prior is None and bool(candidates)) or (prior is not None and prior['signature']!=signature)
            if changed:
                self.g.m.event(day,'autonomy_observation',{'signature':signature,'candidates':candidates,
                    'status':'requires_review','source':'deterministic_scan'})
            return {'date':day,'changed':changed,'candidates':candidates,'api_calls':0}
    def history(self,limit=20):
        self.g.context()
        if type(limit) is not int or not 1<=limit<=100:
            raise ValueError('Invalid observation limit')
        rows=self.g.m.conn.execute("""SELECT id,game_date,payload_json FROM events
            WHERE world_id=? AND event_type='autonomy_observation' AND game_date<=?
            ORDER BY id DESC LIMIT ?""",(self.g.m.world_id,self.g.context()['date'],limit))
        return [{'id':r['id'],'game_date':r['game_date'],**json.loads(r['payload_json'])} for r in rows]
