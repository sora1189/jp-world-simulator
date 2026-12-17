"""08-25: attested administrative completion of planned care-case reviews.

An authorized employee records what they reviewed; this is never evidence
that clinical treatment, feeding or transfer happened. Resolution still
requires an independently newer normal staff observation (08-23).
"""
from .dinosaur_care_workplans import _plans
from .dinosaur_care_cases import _rows
from .autonomous_care import _employee,_roster,_department_ready
from .staff_wellbeing import StaffWellbeing
from .reproduction import visible


def _exists(m):
    return m.conn.execute("""SELECT 1 FROM sqlite_master WHERE
      type='table' AND name='dinosaur_care_work_reports'""").fetchone() is not None


def _table(m):
    m.conn.execute("""CREATE TABLE dinosaur_care_work_reports(
        world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
        case_id INTEGER NOT NULL,person_id TEXT NOT NULL,
        reported_date TEXT NOT NULL,note TEXT NOT NULL,
        PRIMARY KEY(world_id,case_id))""")


class DinosaurCareWorkReports:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    def attest(self,case_id,person_id,note):
        if type(case_id) is not int or case_id<=0:
            raise ValueError('案件番号は正の整数です。')
        if type(person_id) is not str or not 1<=len(person_id)<=80:
            raise ValueError('職員IDが不正です。')
        if type(note) is not str or not note.strip() or len(note)>500:
            raise ValueError('実際の確認内容を1～500文字で記載してください。')
        note=note.strip()
        with self.m.transaction():
            day=self.g.context()['date']
            _,es=self.m.snapshot()
            case=next((r for r in _rows(self.m) if r['case_id']==case_id),None)
            plan=_plans(self.m).get(case_id)
            if not case or case['status']!='assigned' or not plan:
                raise ValueError('担当指定済みの未解決案件と計画が必要です。')
            animal=es.get(case['dinosaur_id'])
            if (not animal or not visible(animal)
                or animal['state'].get('alive') is not True):
                raise ValueError('対象個体が確認できません。')
            if (case['assignee_id']!=person_id or plan['person_id']!=person_id
                or day<plan['due_date']):
                raise ValueError('正式担当者による予定日以降の確認が必要です。')
            worker=es.get(person_id)
            if (not _department_ready(es) or not _employee(es,person_id)
                or (person_id,animal['state'].get('site_id')) not in {
                    (r['person_id'],r['site_id']) for r in _roster(self.m)}):
                raise ValueError('担当職員の飼育部門・現地配置が有効ではありません。')
            if not StaffWellbeing(self.g).status_for(person_id,day)['can_work']:
                raise ValueError('勤務できない日に作業確認は記録できません。')
            if _exists(self.m):
                row=self.m.conn.execute("""SELECT * FROM dinosaur_care_work_reports
                    WHERE world_id=? AND case_id=?""",(self.m.world_id,case_id)).fetchone()
                if row:
                    return {'status':'already_reported','action_executed':False}
            else:
                _table(self.m)
            self.m.conn.execute("""INSERT INTO dinosaur_care_work_reports
                VALUES(?,?,?,?,?)""",(self.m.world_id,case_id,person_id,day,note))
            self.m.event(day,'dinosaur_care_work_reported',{'case_id':case_id,
                'dinosaur_id':case['dinosaur_id'],'person_id':person_id,
                'reported_date':day,'note':note,'care_treatment_executed':False,
                'clinical_diagnosis':False,'api_calls':0})
            return {'status':'reported','case_id':case_id,'action_executed':True,
                    'treatment_performed':False}

    def status(self):
        day=self.g.context()['date']
        _,es=self.m.snapshot()
        cases={r['case_id']:r for r in _rows(self.m)}
        plans=_plans(self.m)
        records=[]
        if _exists(self.m):
            for r in self.m.conn.execute("""SELECT * FROM dinosaur_care_work_reports
                WHERE world_id=? ORDER BY case_id""",(self.m.world_id,)):
                case=cases.get(r['case_id'])
                if not case: continue
                animal=es.get(case['dinosaur_id'])
                if not animal or not visible(animal): continue
                records.append({'case_id':r['case_id'],
                    'dinosaur_id':case['dinosaur_id'],'person_id':r['person_id'],
                    'reported_date':r['reported_date'],'note':r['note'],
                    'case_status':case['status'],
                    'requires_new_normal_observation':case['status']!='resolved'})
        return {'date':day,'reports':records,'count':len(records),
                'read_only':True,'treatment_performed':False,'api_calls':0}
