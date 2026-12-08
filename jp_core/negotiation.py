"""Structured fictional hiring offer, candidate response, explicit executive approval."""
import json
from uuid import uuid4
from .permissions import candidate_context
from .reporting import dollars

MAX_SALARY=100_000_000
MAX_SIGNING=100_000_000

def offer(gateway,speaker,salary,signing,department):
    context=gateway.context()
    _,es=gateway.m.snapshot()
    candidate=candidate_context(context,es,speaker)
    if type(salary) is not int or not 1<=salary<=MAX_SALARY:
        raise ValueError('Invalid annual salary cents')
    if type(signing) is not int or not 0<=signing<=MAX_SIGNING:
        raise ValueError('Invalid signing cost cents')
    if signing>context['cash_cents']:
        raise ValueError('Insufficient signing funds')
    role='一般職員'
    if department!='staff':
        d=es.get(department)
        if not d or d['entity_type']!='organization' or d['definition'].get('parent_id')!='ingen' or d['state'].get('status') not in ('active','preparing') or d['state'].get('head_id') is not None:
            raise ValueError('空席の稼働中・準備中部門を指定してください。')
        role=d['name']+' 責任者'
    return {'person_id':speaker,'salary_cents':salary,'signing_cents':signing,'department':department,
            'role':role,'fingerprint':gateway.fingerprint(),'world_id':gateway.m.world_id},candidate

def validate_response(raw):
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result: raise ValueError('Duplicate key')
            result[k]=v
        return result
    obj=json.loads(raw,object_pairs_hook=unique)
    if type(obj) is not dict or set(obj)!={'decision','reply','counter_salary_cents'}:
        raise ValueError('Invalid negotiation response')
    if type(obj['decision']) is not str or obj['decision'] not in ('accept','reject','counter'):
        raise ValueError('Invalid negotiation decision')
    if type(obj['reply']) is not str or not 1<=len(obj['reply'].strip())<=800:
        raise ValueError('Invalid negotiation reply')
    counter=obj['counter_salary_cents']
    if obj['decision']=='counter':
        if type(counter) is not int or not 1<=counter<=MAX_SALARY:
            raise ValueError('Invalid counter salary')
    elif counter is not None:
        raise ValueError('Counter must be null')
    return obj

class Negotiation:
    """One pending offer per CLI instance, one-use approval; no AI database access."""
    def __init__(self,gateway):
        self.g=gateway
        self.pending=None
    def propose(self,parser,speaker,salary,signing,department):
        self.pending=None
        request,candidate=offer(self.g,speaker,salary,signing,department)
        candidate['offer']={'annual_salary_usd':dollars(salary),'signing_bonus_usd':dollars(signing),'role':request['role']}
        system=('Roleplay the fictional candidate in Japanese, evaluating only the offered terms and your provisional personality. '
                'Return JSON exactly with decision (accept, reject, counter), reply (Japanese, 1-800 characters), counter_salary_cents (integer US cents if counter, otherwise null). '
                'Accept means unconditional agreement to these exact terms; do not add conditions if accepting. Counter means request a different annual salary, other conditions unchanged. '
                'If other conditions are necessary reject and explain. No confidential company information, future film events, executed hiring or binding contract before executive approval. '
                'This is a simulated hiring negotiation, not proof of previous contact or employment. Do not execute actions.')
        raw=parser.generate('提示された採用条件への回答をお願いします。',candidate,system,validate_response)
        response=validate_response(raw)
        if self.g.fingerprint()!=request['fingerprint']:
            raise ValueError('交渉中に世界状態が変化しました。')
        if response['decision']=='accept':
            self.pending=request.copy()
        return {'candidate':candidate['speaker'],'offer':{k:v for k,v in request.items() if k not in ('fingerprint','world_id')},**response}
    def cancel(self):
        self.pending=None
    def approve(self):
        if self.pending is None:
            raise ValueError('承諾済みの採用提案がありません。')
        request=self.pending
        self.pending=None
        with self.g.m.transaction():
            current,_=offer(self.g,request['person_id'],request['salary_cents'],request['signing_cents'],request['department'])
            if current!=request:
                raise ValueError('世界状態または条件が変化しました。再交渉してください。')
            reference='negotiated-'+uuid4().hex
            count=self.g.m.hire(request['person_id'],request['signing_cents'],reference)
            w,es=self.g.m.snapshot()
            p=es[request['person_id']]
            p['state']['annual_salary_cents']=request['salary_cents']
            p['state']['contract_role']=request['role']
            self.g.m.save(p)
            if request['department']!='staff':
                self.g.m.appoint(request['person_id'],request['department'])
            self.g.m.event(w['current_date'],'employment_contract',
                {k:request[k] for k in ('person_id','salary_cents','signing_cents','department','role')}|{'agreement_ref':reference})
            return {'status':'hired','staff_count':count,'annual_salary':dollars(request['salary_cents']),'role':request['role']}
