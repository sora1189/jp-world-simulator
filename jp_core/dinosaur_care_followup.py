"""08-26: non-executing verified follow-up and explicit stricter resolution."""
import json
from .dinosaur_care_cases import _rows
from .dinosaur_care_work_reports import _exists as reports_exist
from .dinosaur_observations import _has_table
from .autonomous_care import _employee,_department_ready
from .reproduction import visible

def _reports(m):
    if not reports_exist(m): return {}
    return {r['case_id']:dict(r) for r in m.conn.execute(
        "SELECT * FROM dinosaur_care_work_reports WHERE world_id=?",(m.world_id,))}

def _latest(m,aid,day):
    if not _has_table(m): return None
    row=m.conn.execute("""SELECT game_date,person_id,details_json
       FROM dinosaur_observations WHERE world_id=? AND dinosaur_id=?
       AND game_date<=? ORDER BY game_date DESC LIMIT 1""",
       (m.world_id,aid,day)).fetchone()
    if not row: return None
    return {'date':row['game_date'],'person_id':row['person_id'],
            'attention':json.loads(row['details_json']).get('attention')}

def _evaluate(case,work,obs):
    if case['status']=='resolved': return 'closed',[],False
    blockers=[]
    if case['status']!='assigned' or not case.get('assignee_id'):
        blockers.append('assignment_missing')
    if not work: blockers.append('work_report_missing')
    elif work['person_id']!=case['assignee_id']:
        blockers.append('work_report_assignee_mismatch')
    if not obs or obs['date']<=case['source_observation_date'] or (
         work and obs['date']<=work['reported_date']):
        blockers.append('new_observation_missing')
    elif obs['attention']!='routine':
        blockers.append('abnormal_observation_persists')
    if not blockers: return 'ready_for_resolution',[],True
    if 'work_report_missing' in blockers:
        return 'awaiting_work_report',blockers,False
    return 'awaiting_followup_observation',blockers,False

class DinosaurCareFollowup:
    def __init__(self,g):
        self.g=g
        self.m=g.m
    def status(self):
        day=self.g.context()['date']
        _,es=self.m.snapshot()
        work=_reports(self.m)
        rows=[]
        for case in _rows(self.m):
            animal=es.get(case['dinosaur_id'])
            if not animal or animal['entity_type']!='dinosaur' or not visible(animal):
                continue
            report=work.get(case['case_id'])
            obs=_latest(self.m,case['dinosaur_id'],day)
            phase,blockers,ready=_evaluate(case,report,obs)
            rows.append({'case_id':case['case_id'],'dinosaur_id':case['dinosaur_id'],
                'case_status':case['status'],'attention':case['attention'],
                'phase':phase,'blockers':blockers,'ready_to_resolve':ready,
                'work_report_date':report['reported_date'] if report else None,
                'latest_observation_date':obs['date'] if obs else None,
                'latest_observation_attention':obs['attention'] if obs else None})
        rows.sort(key=lambda r:(not r['ready_to_resolve'],
            r['case_status']=='resolved',0 if r['attention']=='urgent_review' else 1,
            r['case_id']))
        return {'date':day,'cases':rows,
          'ready_count':sum(x['ready_to_resolve'] for x in rows),
          'unresolved_count':sum(x['case_status']!='resolved' for x in rows),
          'read_only':True,'automatic_resolution':False,'api_calls':0}
    def verified_resolve(self,case_id,person_id,note):
        if type(case_id) is not int or case_id<=0:
            raise ValueError('案件番号は正の整数です。')
        if type(person_id) is not str or not 1<=len(person_id)<=80:
            raise ValueError('担当職員IDが不正です。')
        if type(note) is not str or not note.strip() or len(note)>500:
            raise ValueError('判断根拠は1～500文字です。')
        note=note.strip()
        with self.m.transaction():
            day=self.g.context()['date']
            _,es=self.m.snapshot()
            case=next((r for r in _rows(self.m) if r['case_id']==case_id),None)
            if not case: raise ValueError('案件が存在しません。')
            animal=es.get(case['dinosaur_id'])
            if not animal or animal['entity_type']!='dinosaur' or not visible(animal):
                raise ValueError('未発見個体の案件にはアクセスできません。')
            if case['status']=='resolved':
                return {'status':'unchanged','action_executed':False}
            if (not _department_ready(es) or not _employee(es,person_id)
                or person_id!=case['assignee_id']):
                raise ValueError('稼働中の飼育部門と正式担当者が必要です。')
            work=_reports(self.m).get(case_id)
            obs=_latest(self.m,case['dinosaur_id'],day)
            _,blockers,ready=_evaluate(case,work,obs)
            if not ready:
                raise ValueError('解決の確認不足: '+','.join(blockers))
            self.m.conn.execute("""UPDATE dinosaur_care_cases SET status='resolved',
              updated_date=?,resolved_date=?,resolution_note=?
              WHERE world_id=? AND case_id=? AND status='assigned'""",
              (day,day,note,self.m.world_id,case_id))
            self.m.event(day,'dinosaur_care_case_verified_resolved',{
              'case_id':case_id,'dinosaur_id':case['dinosaur_id'],
              'person_id':person_id,'work_report_date':work['reported_date'],
              'observation_date':obs['date'],'note':note,
              'automatic_resolution':False,'treatment_performed':False,'api_calls':0})
            return {'case_id':case_id,'status':'resolved','action_executed':True,
                    'verified':True,'treatment_performed':False}
