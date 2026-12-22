"""08-24: care case scheduling and non-executing staffing readiness reports."""
from datetime import date
from .dinosaur_care_cases import _rows
from .reproduction import visible
from .autonomous_care import _employee,_roster,_department_ready
from .staff_wellbeing import StaffWellbeing
from .project_staffing import active_desk,assignments

MAX_DAILY_PLANS=2

def _exists(m):
    return m.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='dinosaur_care_workplans'").fetchone() is not None

def _plans(m):
    if not _exists(m): return {}
    return {r['case_id']:dict(r) for r in m.conn.execute(
        "SELECT * FROM dinosaur_care_workplans WHERE world_id=? ORDER BY case_id",(m.world_id,))}

class DinosaurCareWorkplans:
    def __init__(self,g):
        self.g=g
        self.m=g.m

    def schedule(self,case_id,person_id,due_date,instruction):
        if type(case_id) is not int or case_id<=0: raise ValueError('案件番号は正の整数です。')
        if type(person_id) is not str or not 1<=len(person_id)<=80: raise ValueError('職員IDが不正です。')
        if type(instruction) is not str or not instruction.strip() or len(instruction)>500:
            raise ValueError('具体的な対応指示が必要です。')
        if type(due_date) is not str:
            raise ValueError('期限はYYYY-MM-DD形式です。')
        try:
            if date.fromisoformat(due_date).isoformat()!=due_date: raise ValueError()
        except ValueError:
            raise ValueError('期限はYYYY-MM-DD形式です。') from None
        instruction=instruction.strip()
        with self.m.transaction():
            day=self.g.context()['date']
            if due_date<day: raise ValueError('過去への期限設定はできません。')
            _,es=self.m.snapshot()
            case=next((r for r in _rows(self.m) if r['case_id']==case_id),None)
            if not case or case['status']=='resolved': raise ValueError('未解決の案件が必要です。')
            animal=es.get(case['dinosaur_id'])
            if (not animal or not visible(animal) or animal['state'].get('alive') is not True):
                raise ValueError('未発見・死亡個体の案件は計画できません。')
            if case['status']!='assigned' or case['assignee_id']!=person_id:
                raise ValueError('案件の正式な担当者と一致する必要があります。')
            site=animal['state'].get('site_id')
            if not _department_ready(es) or not _employee(es,person_id):
                raise ValueError('稼働中の飼育部門と現役職員が必要です。')
            if (person_id,site) not in {(r['person_id'],r['site_id']) for r in _roster(self.m)}:
                raise ValueError('現地に配属済みの飼育operations職員が必要です。')
            plans=_plans(self.m)
            old=plans.get(case_id)
            if old and (old['person_id'],old['due_date'],old['instruction'])==(person_id,due_date,instruction):
                return {'status':'unchanged','action_executed':False}
            cases={r['case_id']:r for r in _rows(self.m)}
            occupied=sum(r['person_id']==person_id and r['due_date']==due_date
                and r['case_id']!=case_id and cases.get(r['case_id'],{}).get('status')!='resolved'
                for r in plans.values())
            if occupied>=MAX_DAILY_PLANS: raise ValueError('当日の案件予定上限を超えています。')
            if not _exists(self.m):
                self.m.conn.execute("""CREATE TABLE dinosaur_care_workplans(
                    world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
                    case_id INTEGER NOT NULL,person_id TEXT NOT NULL,
                    due_date TEXT NOT NULL,instruction TEXT NOT NULL,
                    created_date TEXT NOT NULL,updated_date TEXT NOT NULL,
                    PRIMARY KEY(world_id,case_id))""")
            self.m.conn.execute("""INSERT INTO dinosaur_care_workplans VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(world_id,case_id) DO UPDATE SET person_id=excluded.person_id,
                due_date=excluded.due_date,instruction=excluded.instruction,
                updated_date=excluded.updated_date""",
                (self.m.world_id,case_id,person_id,due_date,instruction,
                 old['created_date'] if old else day,day))
            self.m.event(day,'dinosaur_care_workplan_scheduled',
                {'case_id':case_id,'person_id':person_id,'due_date':due_date,
                 'instruction':instruction,'automatic_execution':False,'api_calls':0})
            return {'status':'scheduled','case_id':case_id,'action_executed':True}

    def status(self):
        day=self.g.context()['date']
        _,es=self.m.snapshot()
        cases={r['case_id']:r for r in _rows(self.m)}
        roster={(r['person_id'],r['site_id']) for r in _roster(self.m)}
        busy=active_desk(self.m)|{r['person_id'] for r in assignments(self.m)}
        wellbeing=StaffWellbeing(self.g)
        items=[]
        for cid,p in sorted(_plans(self.m).items()):
            case=cases.get(cid)
            if not case: continue
            a=es.get(case['dinosaur_id'])
            if not a or not visible(a): continue
            closed=case['status']=='resolved'
            site=a['state'].get('site_id')
            assigned=case['status']=='assigned' and case['assignee_id']==p['person_id']
            qualified=(_department_ready(es) and _employee(es,p['person_id'])
                       and (p['person_id'],site) in roster)
            attendance=wellbeing.status_for(p['person_id'],p['due_date'])
            blockers=[]
            if not closed:
                if not assigned: blockers.append('assignment_changed')
                if not qualified: blockers.append('staff_or_site_unavailable')
                if not attendance['can_work']: blockers.append('attendance_unavailable')
                if p['person_id'] in busy: blockers.append('existing_work_commitment')
            phase=('closed' if closed else 'overdue' if p['due_date']<day else
                   'due_today' if p['due_date']==day else 'scheduled')
            items.append({'case_id':cid,'dinosaur_id':case['dinosaur_id'],
                'attention':case['attention'],'case_status':case['status'],
                'person_id':p['person_id'],'site_id':site,
                'due_date':p['due_date'],'instruction':p['instruction'],
                'phase':phase,'can_work':not closed and not blockers,
                'blockers':blockers})
        items.sort(key=lambda r:({'overdue':0,'due_today':1,'scheduled':2,'closed':3}[r['phase']],
                                  0 if r['attention']=='urgent_review' else 1,r['due_date'],r['case_id']))
        return {'date':day,'plans':items,
            'active_count':sum(r['phase']!='closed' for r in items),
            'overdue_count':sum(r['phase']=='overdue' for r in items),
            'ready_count':sum(r['can_work'] for r in items),
            'read_only':True,'work_executed':False,'api_calls':0}
