"""Phase 08-11: deadline and employee availability follow-up for welfare cases.

A purely administrative planning overlay. Only the executive can explicitly
assign or revise due dates. Dashboard reads the 08-10 case ledger and current
employee status; no scheduled tick, auto resolution, feeding, treatment,
clinical claim, or unapproved spend.
"""
from datetime import date
from .welfare_cases import WelfareCases
from .dino_research import DinoResearch


class WelfareFollowup:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    def _exists(self):
        return bool(self.m.conn.execute("""SELECT 1 FROM sqlite_master
            WHERE type='table' AND name='welfare_case_followups'""").fetchone())

    def _tables(self):
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS welfare_case_followups(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            case_id INTEGER NOT NULL,
            assignee_id TEXT NOT NULL,
            due_date TEXT NOT NULL,
            instruction TEXT NOT NULL,
            updated_date TEXT NOT NULL,
            PRIMARY KEY(world_id,case_id)
        )""")

    def _entries(self):
        if not self._exists():
            return {}
        return {r['case_id']:dict(r) for r in self.m.conn.execute(
            """SELECT * FROM welfare_case_followups
            WHERE world_id=? ORDER BY case_id""",(self.m.world_id,))}

    def schedule(self,case_id,assignee_id,due_date,instruction):
        if type(case_id) is not int or case_id<=0:
            raise ValueError('案件番号は正の整数で指定してください。')
        WelfareCases._id(assignee_id,'担当者')
        instruction=WelfareCases._note(instruction)
        if type(due_date) is not str:
            raise ValueError('期限はYYYY-MM-DDで指定してください。')
        try:
            parsed=date.fromisoformat(due_date)
        except ValueError as exc:
            raise ValueError('期限はYYYY-MM-DDで指定してください。') from exc
        if parsed.isoformat()!=due_date:
            raise ValueError('期限はYYYY-MM-DD形式です。')
        with self.m.transaction():
            today=self.g.context()['date']
            if due_date<today:
                raise ValueError('過去の日付を新しい期限として設定できません。')
            _,entities=self.m.snapshot()
            DinoResearch._scientist(entities,assignee_id)
            case=next((x for x in WelfareCases(self.g)._rows()
                       if x['case_id']==case_id),None)
            if not case:
                raise ValueError('この世界線の警告案件が存在しません。')
            if case['status']=='resolved':
                raise ValueError('解決済み案件に新しい期限は設定できません。')
            old=self._entries().get(case_id)
            if (old and old['assignee_id']==assignee_id
                and old['due_date']==due_date
                and old['instruction']==instruction):
                return {'status':'unchanged','case_id':case_id,
                        'action_executed':False}
            self._tables()
            self.m.conn.execute("""INSERT INTO welfare_case_followups(
                world_id,case_id,assignee_id,due_date,instruction,updated_date)
                VALUES(?,?,?,?,?,?)
                ON CONFLICT(world_id,case_id) DO UPDATE SET
                assignee_id=excluded.assignee_id,
                due_date=excluded.due_date,
                instruction=excluded.instruction,
                updated_date=excluded.updated_date""",
                (self.m.world_id,case_id,assignee_id,due_date,instruction,today))
            self.m.event(today,'welfare_followup_scheduled',{
                'case_id':case_id,'assignee_id':assignee_id,
                'due_date':due_date,'instruction':instruction,
                'previous_due_date':old['due_date'] if old else None,
                'automatic_execution':False,'care_performed':False,
                'api_calls':0})
            return {'status':'scheduled','case_id':case_id,
                    'due_date':due_date,'action_executed':True,
                    'care_performed':False}

    def report(self,due_within_days=2):
        if type(due_within_days) is not int or not 0<=due_within_days<=365:
            raise ValueError('期限接近日数は0～365の整数です。')
        day=self.g.context()['date']
        _,entities=self.m.snapshot()
        cases=WelfareCases(self.g)._rows()
        plans=self._entries()
        result=[]
        for case in cases:
            plan=plans.get(case['case_id'])
            resolved=case['status']=='resolved'
            assignee_id=(plan['assignee_id'] if plan else
                         case['assigned_to'])
            person=entities.get(assignee_id) if assignee_id else None
            qualified=bool(person and person['entity_type']=='person'
                and person['state'].get('employment')=='active'
                and person['state'].get('organization_id')=='ingen'
                and person['state'].get('alive') is True)
            due=plan['due_date'] if plan else None
            days=(date.fromisoformat(due)-date.fromisoformat(day)).days if due else None
            if resolved:
                attention='resolved'
            elif not assignee_id or not qualified:
                attention='assignment_required'
            elif due is None:
                attention='due_date_required'
            elif days<0:
                attention='overdue'
            elif days<=due_within_days:
                attention='due_soon'
            else:
                attention='scheduled'
            result.append({
                'case_id':case['case_id'],'dinosaur_id':case['dinosaur_id'],
                'flag':case['flag'],'status':case['status'],
                'assignee_id':assignee_id,'assignee_available':qualified,
                'due_date':due,'days_to_due':days,
                'instruction':plan['instruction'] if plan else None,
                'attention':attention,'care_executed':False})
        counts={status:sum(x['attention']==status for x in result)
                for status in ('assignment_required','due_date_required',
                    'overdue','due_soon','scheduled','resolved')}
        return {'date':day,'due_within_days':due_within_days,
                'cases':result,'counts':counts,
                'auto_followup_enabled':False,'automatic_care_enabled':False,
                'read_only':True,'action_executed':False,'api_calls':0}
