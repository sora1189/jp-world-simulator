"""08-10: player-controlled audit cases for provisional dinosaur welfare flags.

Capturing a welfare report opens a persistent issue for each observed flag.
The same active issue is not duplicated. Players may acknowledge it, assign
a person, and resolve it only once the source flag is no longer present.
These are *administrative records*, not automatic diagnosis, care, treatment
or delegated autonomous execution. No default daily scheduler is enabled.
"""
from .dinosaur_welfare import DinosaurWelfare
from .dinosaur_lifecycle import DinosaurLifecycle
from .dino_research import DinoResearch

STATES=('open','acknowledged','resolved')


class WelfareCases:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    @staticmethod
    def _id(x,label):
        if type(x) is not str or not x or len(x)>80:
            raise ValueError(label+'は1～80文字のIDで指定してください。')

    @staticmethod
    def _note(x):
        if type(x) is not str or not x.strip() or len(x)>500:
            raise ValueError('具体的な記録根拠が必要です。')
        return x.strip()

    def _exists(self):
        return bool(self.m.conn.execute("""SELECT 1 FROM sqlite_master
            WHERE type='table' AND name='dinosaur_welfare_cases'""").fetchone())

    def _tables(self):
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS dinosaur_welfare_cases(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            case_id INTEGER PRIMARY KEY AUTOINCREMENT,
            dinosaur_id TEXT NOT NULL,
            flag TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('open','acknowledged','resolved')),
            observed_date TEXT NOT NULL,
            updated_date TEXT NOT NULL,
            assigned_to TEXT,
            note TEXT NOT NULL DEFAULT '',
            resolved_date TEXT
        )""")
        self.m.conn.execute("""CREATE UNIQUE INDEX IF NOT EXISTS
            dinosaur_welfare_active_unique ON dinosaur_welfare_cases(
            world_id,dinosaur_id,flag) WHERE status!='resolved'""")

    def _rows(self):
        if not self._exists():
            return []
        return [dict(x) for x in self.m.conn.execute("""SELECT * FROM
            dinosaur_welfare_cases WHERE world_id=? ORDER BY case_id""",
            (self.m.world_id,))]

    def capture(self,site_id=None,feed_review_days=7):
        """An explicit executive action; never a background AI action."""
        with self.m.transaction():
            day=self.g.context()['date']
            report=DinosaurWelfare(self.g).review(site_id,feed_review_days)
            rows=self._rows()
            active={(x['dinosaur_id'],x['flag']) for x in rows
                    if x['status']!='resolved'}
            pending=[(x['dinosaur_id'],flag) for x in report['animals']
                     for flag in x['flags']
                     if (x['dinosaur_id'],flag) not in active]
            if not pending:
                return {'date':day,'created':0,'status':'unchanged',
                        'action_executed':False,'api_calls':0}
            self._tables()
            for dinosaur_id,flag in pending:
                self.m.conn.execute("""INSERT INTO dinosaur_welfare_cases(
                    world_id,dinosaur_id,flag,status,observed_date,updated_date)
                    VALUES(?,?,?,'open',?,?)""",
                    (self.m.world_id,dinosaur_id,flag,day,day))
                self.m.event(day,'welfare_case_opened',{
                    'dinosaur_id':dinosaur_id,'flag':flag,
                    'source':'08-09_read_only_screen',
                    'no_clinical_diagnosis':True,'action_executed':False,
                    'api_calls':0})
            return {'date':day,'created':len(pending),'status':'recorded',
                    'action_executed':True,'api_calls':0}

    def decide(self,case_id,action,assignee_id,evidence):
        if type(case_id) is not int or case_id<=0:
            raise ValueError('案件番号は正の整数です。')
        if type(action) is not str or action not in ('acknowledge','resolve'):
            raise ValueError('操作はacknowledgeまたはresolveです。')
        self._id(assignee_id,'担当者')
        evidence=self._note(evidence)
        with self.m.transaction():
            day=self.g.context()['date']
            _,entities=self.m.snapshot()
            DinoResearch._scientist(entities,assignee_id)
            row=next((x for x in self._rows() if x['case_id']==case_id),None)
            if row is None:
                raise ValueError('警告案件が存在しません。')
            if row['status']=='resolved':
                if action=='resolve':
                    return {'status':'unchanged','case_id':case_id,
                            'action_executed':False}
                raise ValueError('解決済みの案件は確認状態に戻せません。')
            destination='acknowledged' if action=='acknowledge' else 'resolved'
            if action=='resolve':
                report=DinosaurWelfare(self.g).review()
                target=next((x for x in report['animals']
                             if x['dinosaur_id']==row['dinosaur_id']),None)
                if target is not None and row['flag'] in target['flags']:
                    raise ValueError('現在の警告が解消されていません。')
            if (row['status']==destination and row['assigned_to']==assignee_id
                and row['note']==evidence):
                return {'status':'unchanged','case_id':case_id,
                        'action_executed':False}
            self.m.conn.execute("""UPDATE dinosaur_welfare_cases SET
                status=?,updated_date=?,assigned_to=?,note=?,resolved_date=?
                WHERE world_id=? AND case_id=?""",
                (destination,day,assignee_id,evidence,
                 day if action=='resolve' else None,self.m.world_id,case_id))
            self.m.event(day,'welfare_case_decision',{
                'case_id':case_id,'dinosaur_id':row['dinosaur_id'],
                'flag':row['flag'],'from':row['status'],'to':destination,
                'assignee_id':assignee_id,'evidence':evidence,
                'care_performed':False,'animal_state_modified':False,
                'api_calls':0})
            return {'status':destination,'case_id':case_id,
                    'action_executed':True,'care_performed':False}

    def status(self):
        day=self.g.context()['date']
        rows=self._rows()
        return {'date':day,'cases':rows,'open_count':sum(
            x['status']=='open' for x in rows),
            'acknowledged_count':sum(x['status']=='acknowledged' for x in rows),
            'resolved_count':sum(x['status']=='resolved' for x in rows),
            'background_collection_enabled':False,
            'automatic_care_enabled':False,
            'read_only':True,'action_executed':False,'api_calls':0}
