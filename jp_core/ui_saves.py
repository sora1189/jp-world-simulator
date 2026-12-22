"""Phase 10-01: safe world catalog and local-session-only world selection.

The caller controls which DB file is open via the trusted command line; the
browser cannot open filesystem paths, create worlds, restore, clone or delete.
Switching replaces the CommandGateway so unused one-time approvals expire.
"""
from .commands import CommandGateway


def catalog(gateway):
    gateway.context()  # current executive must be authorized
    db=gateway.m.conn
    # SQLite CURRENT_DATE is a built-in date literal; without quoting,
    # SELECT current_date yields today's wall-clock date instead of the
    # worlds.current_date value stored by the simulation.
    records=db.execute(
        """SELECT world_id,name,worlds."current_date" AS "current_date",
                  schema_version,created_at
           FROM worlds ORDER BY created_at DESC,world_id LIMIT 101"""
    ).fetchall()
    worlds=[]
    for item in records[:100]:
        data=dict(item)
        try:
            CommandGateway(gateway.m.store,data['world_id']).context()
            available=True
        except (ValueError,KeyError):
            available=False
        worlds.append({
            'world_id':data['world_id'],
            'name':data['name'],
            'current_date':data['current_date'],
            'schema_version':data['schema_version'],
            'created_at':data['created_at'],
            'selectable':available,
            'selected':data['world_id']==gateway.m.world_id,
        })
    return {
        'selected_world_id':gateway.m.world_id,
        'worlds':worlds,
        'truncated':len(records)>100,
        'selection_is_session_only':True,
        'can_create':False,'can_delete':False,'can_restore':False,
        'can_backup':False,
        'read_only':True,
    }


def choose(gateway,world_id):
    if type(world_id) is not str or not 1<=len(world_id)<=128:
        raise ValueError('世界IDが不正です。')
    if gateway.m.store.get_world(world_id) is None:
        raise ValueError('指定された世界はこの保存ファイルにありません。')
    selected=CommandGateway(gateway.m.store,world_id)
    selected.context()  # fail closed for invalid executive authority
    return selected
