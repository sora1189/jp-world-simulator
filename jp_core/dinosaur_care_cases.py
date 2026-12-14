"""08-23: audited care-department workflow from actual staff observations.

Cases are administrative only; no diagnosis, feeding, medical treatment,
relocation, purchasing, or implied employee availability. The only automatic
operation is filing a non-executing work item from a verified staff report.
"""
import json
from .dinosaur_observations import _has_table
from .reproduction import visible

STATES=('open','assigned','resolved')


def _exists(m):
    return m.conn.execute("""SELECT 1 FROM sqlite_master WHERE type='table'
         AND name='dinosaur_care_cases'""").fetchone() is not None


def _table(m):
    m.conn.execute("""CREATE TABLE IF NOT EXISTS dinosaur_care_cases(
        world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
        case_id INTEGER PRIMARY KEY AUTOINCREMENT,
        dinosaur_id TEXT NOT NULL,
        opened_date TEXT NOT NULL,
        source_observation_date TEXT NOT NULL,
        attention TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('open','assigned','resolved')),
        assignee_id TEXT,
        updated_date TEXT NOT NULL,
        resolved_date TEXT,
        resolution_note TEXT NOT NULL DEFAULT ''
    )""")
    m.conn.execute("""CREATE UNIQUE INDEX IF NOT EXISTS dinosaur_care_cases_active
        ON dinosaur_care_cases(world_id,dinosaur_id) WHERE status!='resolved'""")


def _rows(m):
    if not _exists(m):
        return []
    return [dict(r) for r in m.conn.execute(
        "SELECT * FROM dinosaur_care_cases WHERE world_id=? ORDER BY case_id",
        (m.world_id,))]


def daily_cases(m,day):
    """File cases from that day's authentic animal-level observations."""
    if not _has_table(m):
        return {'created':0}
    _,es=m.snapshot()
    existing={r['dinosaur_id'] for r in _rows(m) if r['status']!='resolved'}
    rows=list(m.conn.execute("""SELECT dinosaur_id,details_json FROM dinosaur_observations
          WHERE world_id=? AND game_date=? ORDER BY dinosaur_id""",(m.world_id,day)))
    to_open=[]
    for row in rows:
        aid=row['dinosaur_id']
        a=es.get(aid)
        if (aid in existing or not a or a['entity_type']!='dinosaur'
            or not visible(a) or a['state'].get('alive') is not True):
            continue
        details=json.loads(row['details_json'])
        if details.get('attention') in ('review','urgent_review'):
            to_open.append((aid,details['attention']))
    if not to_open:
        return {'created':0}
    if not _exists(m):
        _table(m)
    for aid,attention in to_open:
        m.conn.execute("""INSERT INTO dinosaur_care_cases
          (world_id,dinosaur_id,opened_date,source_observation_date,
           attention,status,updated_date)
          VALUES(?,?,?,?,?,'open',?)""",
          (m.world_id,aid,day,day,attention,day))
        m.event(day,'dinosaur_care_case_opened',{'dinosaur_id':aid,
            'attention':attention,'source':'staff_observation',
            'no_automatic_care':True,'api_calls':0})
    return {'created':len(to_open)}


class DinosaurCareCases:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    def status(self):
        day=self.g.context()['date']
        _,es=self.m.snapshot()
        items=[]
        for row in _rows(self.m):
            a=es.get(row['dinosaur_id'])
            if a and a['entity_type']=='dinosaur' and visible(a):
                items.append(row)
        return {'date':day,'cases':items,'active_count':sum(
            x['status']!='resolved' for x in items),
            'read_only':True,'automatic_treatment':False,'api_calls':0}

    def decide(self,case_id,action,person_id,note):
        if type(case_id) is not int or case_id<=0:
            raise ValueError('案件番号は正の整数です。')
        if action not in ('assign','resolve'):
            raise ValueError('操作はassignまたはresolveです。')
        if type(person_id) is not str or not person_id or len(person_id)>80:
            raise ValueError('担当職員IDが必要です。')
        if type(note) is not str or not note.strip() or len(note)>500:
            raise ValueError('判断根拠は1～500文字です。')
        note=note.strip()
        with self.m.transaction():
            day=self.g.context()['date']
            _,es=self.m.snapshot()
            person=es.get(person_id,{})
            state=person.get('state',{})
            dept=es.get('dept_care',{}).get('state',{})
            if (person.get('entity_type')!='person' or person_id=='player'
                or state.get('alive') is not True or state.get('employment')!='active'
                or state.get('organization_id')!='ingen'
                or dept.get('status')!='active'):
                raise ValueError('稼働中の飼育部門と有効なInGen職員が必要です。')
            row=next((x for x in _rows(self.m) if x['case_id']==case_id),None)
            if not row:
                raise ValueError('案件が存在しません。')
            animal=es.get(row['dinosaur_id'])
            if not animal or not visible(animal):
                raise ValueError('未発見個体の案件にはアクセスできません。')
            if row['status']=='resolved':
                if action=='resolve':
                    return {'status':'unchanged','action_executed':False}
                raise ValueError('解決済み案件は再割当てできません。')
            if action=='resolve':
                if not _has_table(self.m):
                    raise ValueError('職員観察の記録がありません。')
                latest=self.m.conn.execute("""SELECT game_date,details_json
                    FROM dinosaur_observations WHERE world_id=? AND dinosaur_id=?
                    AND game_date<=? ORDER BY game_date DESC LIMIT 1""",
                    (self.m.world_id,row['dinosaur_id'],day)).fetchone()
                if (not latest or latest['game_date']<=row['source_observation_date']
                    or json.loads(latest['details_json']).get('attention')!='routine'):
                    raise ValueError('案件発生後の新しい正常観察記録が必要です。')
            if (row['status']=='assigned' and action=='assign'
                and row['assignee_id']==person_id and row['resolution_note']==note):
                return {'status':'unchanged','action_executed':False}
            status='assigned' if action=='assign' else 'resolved'
            self.m.conn.execute("""UPDATE dinosaur_care_cases SET
                status=?,assignee_id=?,updated_date=?,resolved_date=?,
                resolution_note=? WHERE world_id=? AND case_id=?""",
                (status,person_id,day,day if action=='resolve' else None,
                 note,self.m.world_id,case_id))
            self.m.event(day,'dinosaur_care_case_decision',{'case_id':case_id,
                'dinosaur_id':row['dinosaur_id'],'action':action,
                'person_id':person_id,'note':note,
                'treatment_performed':False,'api_calls':0})
            return {'status':status,'case_id':case_id,'action_executed':True}
