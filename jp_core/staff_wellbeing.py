"""07-08 optional game-calendar attendance, approved leave and recoverable fatigue.

No statutory employment policy is claimed: weekdays and fatigue increments are
explicit game-balance assumptions. Existing worlds default to OFF. This engine
never alters employment, wages, money, inventory, or real-world schedules.
"""
import json
from datetime import date, timedelta
from .project_staffing import assignments, active_desk

WORK_FATIGUE=15
RECOVERY=25
FATIGUE_LIMIT=80
MAX_LEAVE_DAYS=30


def _exists(m,table):
    return bool(m.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                               (table,)).fetchone())


class StaffWellbeing:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    def _tables(self):
        c=self.m.conn
        c.execute("""CREATE TABLE IF NOT EXISTS staff_wellbeing_config(
            world_id TEXT PRIMARY KEY REFERENCES worlds(world_id) ON DELETE CASCADE,
            enabled INTEGER NOT NULL CHECK(enabled IN (0,1))
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS staff_wellbeing_state(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            person_id TEXT NOT NULL,
            fatigue INTEGER NOT NULL CHECK(fatigue BETWEEN 0 AND 100),
            updated_date TEXT NOT NULL,
            PRIMARY KEY(world_id,person_id)
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS staff_leave(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            person_id TEXT NOT NULL, from_day TEXT NOT NULL, until_day TEXT NOT NULL,
            PRIMARY KEY(world_id,person_id,from_day)
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS staff_attendance(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            person_id TEXT NOT NULL, game_date TEXT NOT NULL,
            status TEXT NOT NULL, fatigue_before INTEGER NOT NULL,
            fatigue_after INTEGER NOT NULL,
            PRIMARY KEY(world_id,person_id,game_date)
        )""")

    def enabled(self):
        if not _exists(self.m,'staff_wellbeing_config'):
            return False
        row=self.m.conn.execute("SELECT enabled FROM staff_wellbeing_config WHERE world_id=?",
                                (self.m.world_id,)).fetchone()
        return bool(row and row['enabled'])

    def set_enabled(self,enabled):
        if type(enabled) is not bool:
            raise ValueError('enabled must be boolean')
        with self.m.transaction():
            self.g.context()
            self._tables()
            prior=self.enabled()
            if prior==enabled:
                return self.status()
            self.m.conn.execute("""INSERT INTO staff_wellbeing_config(world_id,enabled)
                VALUES(?,?) ON CONFLICT(world_id) DO UPDATE SET enabled=excluded.enabled""",
                (self.m.world_id,int(enabled)))
            day=self.g.context()['date']
            self.m.event(day,'staff_wellbeing_setting',{
                'enabled':enabled,'action_executed':False})
            return self.status()

    def _members(self):
        if not _exists(self.m,'internal_staff_members'):
            return []
        return [dict(x) for x in self.m.conn.execute("""SELECT person_id,scope FROM
            internal_staff_members WHERE world_id=? ORDER BY person_id""",
            (self.m.world_id,))]

    def _fatigue(self,person_id):
        if not _exists(self.m,'staff_wellbeing_state'):
            return 0
        row=self.m.conn.execute("""SELECT fatigue FROM staff_wellbeing_state
            WHERE world_id=? AND person_id=?""",(self.m.world_id,person_id)).fetchone()
        return int(row['fatigue']) if row else 0

    def _leave(self,person_id,day):
        if not _exists(self.m,'staff_leave'):
            return False
        return bool(self.m.conn.execute("""SELECT 1 FROM staff_leave
            WHERE world_id=? AND person_id=? AND from_day<=? AND until_day>=?
            LIMIT 1""",(self.m.world_id,person_id,day,day)).fetchone())

    def status_for(self,person_id,day):
        """Single employee attendance; pure read, nonregistered staff are not managed."""
        if type(person_id) is not str or not person_id:
            raise ValueError('Invalid person ID')
        date.fromisoformat(day)
        if not self.enabled():
            return {'status':'legacy','can_work':True,'fatigue':0}
        if not any(m['person_id']==person_id for m in self._members()):
            return {'status':'unmanaged','can_work':True,'fatigue':0}
        if _exists(self.m,'staff_attendance'):
            row=self.m.conn.execute("""SELECT status,fatigue_before FROM staff_attendance
                WHERE world_id=? AND person_id=? AND game_date=?""",
                (self.m.world_id,person_id,day)).fetchone()
            if row:
                return {'status':row['status'],'can_work':row['status']=='working',
                        'fatigue':row['fatigue_before']}
        fatigue=self._fatigue(person_id)
        if date.fromisoformat(day).weekday()>=5:
            reason='weekend'
        elif self._leave(person_id,day):
            reason='leave'
        elif fatigue>=FATIGUE_LIMIT:
            reason='fatigue_recovery'
        else:
            reason='working'
        return {'status':reason,'can_work':reason=='working','fatigue':fatigue}

    def request_leave(self,person_id,from_day,until_day):
        if type(person_id) is not str or not person_id:
            raise ValueError('Invalid person')
        try:
            start=date.fromisoformat(from_day)
            end=date.fromisoformat(until_day)
        except (TypeError,ValueError):
            raise ValueError('Use YYYY-MM-DD for leave dates')
        if start>end or (end-start).days>=MAX_LEAVE_DAYS:
            raise ValueError('Leave must be 1-30 consecutive days')
        with self.m.transaction():
            now=date.fromisoformat(self.g.context()['date'])
            if start<=now:
                raise ValueError('Leave must start after the current game day')
            if not any(x['person_id']==person_id for x in self._members()):
                raise ValueError('Enroll this employee before scheduling leave')
            self._tables()
            overlap=self.m.conn.execute("""SELECT 1 FROM staff_leave WHERE world_id=?
                AND person_id=? AND from_day<=? AND until_day>=?""",
                (self.m.world_id,person_id,until_day,from_day)).fetchone()
            if overlap:
                raise ValueError('Leave period overlaps an existing leave')
            self.m.conn.execute("INSERT INTO staff_leave VALUES(?,?,?,?)",
                                (self.m.world_id,person_id,from_day,until_day))
            self.m.event(now.isoformat(),'staff_leave_scheduled',{
                'person_id':person_id,'from_day':from_day,'until_day':until_day,
                'action_executed':False})
            return {'status':'scheduled','person_id':person_id,
                    'from_day':from_day,'until_day':until_day}

    def cancel_leave(self,person_id,from_day):
        if type(person_id) is not str or not person_id:
            raise ValueError('Invalid person')
        try:
            date.fromisoformat(from_day)
        except (ValueError,TypeError):
            raise ValueError('Use YYYY-MM-DD')
        with self.m.transaction():
            now=self.g.context()['date']
            if from_day<=now or not _exists(self.m,'staff_leave'):
                raise ValueError('Only future scheduled leave may be cancelled')
            cursor=self.m.conn.execute("""DELETE FROM staff_leave WHERE world_id=?
                AND person_id=? AND from_day=?""",(self.m.world_id,person_id,from_day))
            if cursor.rowcount!=1:
                raise ValueError('No matching scheduled leave')
            self.m.event(now,'staff_leave_cancelled',{
                'person_id':person_id,'from_day':from_day,'action_executed':False})
            return {'status':'cancelled','person_id':person_id,'from_day':from_day}

    def status(self,person_id=None):
        day=self.g.context()['date']
        if person_id is not None and (type(person_id) is not str or not person_id):
            raise ValueError('Invalid person ID')
        people=self._members()
        if person_id is not None:
            people=[x for x in people if x['person_id']==person_id]
            if not people:
                raise ValueError('Employee is not enrolled')
        result=[]
        for p in people:
            pid=p['person_id']
            leaves=[]
            if _exists(self.m,'staff_leave'):
                leaves=[{'from_day':r['from_day'],'until_day':r['until_day']}
                        for r in self.m.conn.execute("""SELECT from_day,until_day
                        FROM staff_leave WHERE world_id=? AND person_id=?
                        AND until_day>=? ORDER BY from_day""",(self.m.world_id,pid,day))]
            result.append({'person_id':pid,'scope':p['scope'],
                           'fatigue':self._fatigue(pid),
                           'next_day':self.status_for(pid,(date.fromisoformat(day)+timedelta(days=1)).isoformat())['status'],
                           'leave':leaves})
        return {'enabled':self.enabled(),'game_date':day,'employees':result,
                'api_calls':0,'action_executed':False}

    def reconcile_reassignment(self,person_id,day,worked):
        """Correct same-day fatigue when a desk task changes hands after
        attendance was calculated. Repeated identical correction is a no-op.
        Must run inside the active world/day transaction.
        """
        if not self.enabled() or not _exists(self.m,'staff_attendance'):
            return False
        row=self.m.conn.execute("""SELECT status,fatigue_before,fatigue_after
            FROM staff_attendance WHERE world_id=? AND person_id=?
            AND game_date=?""",(self.m.world_id,person_id,day)).fetchone()
        if not row:
            return False
        should_work=bool(worked and row['status']=='working')
        target=(min(100,row['fatigue_before']+WORK_FATIGUE) if should_work
                else max(0,row['fatigue_before']-RECOVERY))
        if target==row['fatigue_after']:
            return False
        self.m.conn.execute("""UPDATE staff_attendance SET fatigue_after=?
            WHERE world_id=? AND person_id=? AND game_date=?""",
            (target,self.m.world_id,person_id,day))
        self.m.conn.execute("""UPDATE staff_wellbeing_state SET fatigue=?
            WHERE world_id=? AND person_id=? AND updated_date=?""",
            (target,self.m.world_id,person_id,day))
        self.m.event(day,'staff_attendance_reconciled',{
            'person_id':person_id,'worked':should_work,
            'fatigue_before':row['fatigue_before'],'fatigue_after':target,
            'reason':'same_day_internal_handoff','action_executed':False})
        return True

    def attendance_history(self,person_id,limit=30):
        self.g.context()
        if type(person_id) is not str or not person_id:
            raise ValueError('Invalid employee ID')
        if type(limit) is not int or not 1<=limit<=100:
            raise ValueError('件数は1～100の整数です。')
        if not any(p['person_id']==person_id for p in self._members()):
            raise ValueError('Employee is not enrolled')
        if not _exists(self.m,'staff_attendance'):
            return []
        return [dict(row) for row in self.m.conn.execute(
            """SELECT person_id,game_date,status,fatigue_before,fatigue_after
            FROM staff_attendance WHERE world_id=? AND person_id=?
            AND game_date<=? ORDER BY game_date DESC LIMIT ?""",
            (self.m.world_id,person_id,self.g.context()['date'],limit))]

    def daily_tick(self,day):
        """Executed inside a successful advance transaction, BEFORE project work.

        Running named-project people and currently running desk staff consume
        workday fatigue. Everyone else recovers; weekends/leave/threshold skip
        work. Same-day replay is idempotent even after restart.
        """
        if not self.enabled():
            return {'status':'disabled','day':day}
        self._tables()
        members=self._members()
        workers={x['person_id'] for x in assignments(self.m)}|active_desk(self.m)
        updates=[]
        for person in members:
            pid=person['person_id']
            record=self.m.conn.execute("""SELECT status FROM staff_attendance WHERE
                world_id=? AND person_id=? AND game_date=?""",
                (self.m.world_id,pid,day)).fetchone()
            if record:
                continue
            before=self._fatigue(pid)
            decision=self.status_for(pid,day)
            active=pid in workers and decision['can_work']
            after=(min(100,before+WORK_FATIGUE) if active else max(0,before-RECOVERY))
            self.m.conn.execute("""INSERT INTO staff_attendance
                (world_id,person_id,game_date,status,fatigue_before,fatigue_after)
                VALUES(?,?,?,?,?,?)""",
                (self.m.world_id,pid,day,decision['status'],before,after))
            self.m.conn.execute("""INSERT INTO staff_wellbeing_state
                (world_id,person_id,fatigue,updated_date) VALUES(?,?,?,?)
                ON CONFLICT(world_id,person_id) DO UPDATE SET
                fatigue=excluded.fatigue,updated_date=excluded.updated_date""",
                (self.m.world_id,pid,after,day))
            updates.append({'person_id':pid,'status':decision['status'],
                            'active_work':active,'fatigue_before':before,
                            'fatigue_after':after})
        if updates:
            self.m.event(day,'staff_attendance_daily',{
                'employees':updates,'api_calls':0,'action_executed':False})
        return {'status':'processed','day':day,'employees':updates}
