"""Phase 11-01: explicit, read-only game-world release QA diagnostics.

This is NOT a claim that the park simulation is complete or the game is
public-release ready. It deliberately distinguishes passing database checks
from outstanding manual and unimplemented product capabilities.
"""
from datetime import date

from .world import SCHEMA_VERSION
from .ui_dashboard import overview
from .ui_contacts import directory
from .ui_nublar_map import nublar_reference_map
from .ui_saves import catalog


# These are product-scope declarations, not inferred facts or live tests.
RELEASE_GATES = (
    ('manual_browser_journey','not_verified',
     'ブラウザでの実操作（指示の確認、バックアップ、復元、分岐）は通し確認待ち'),
    ('gemini_live','not_verified',
     'Gemini実通信・利用上限・応答品質はオフラインテストの対象外'),
    ('real_save_migration','not_verified',
     '実セーブのコピーを使う移行と復元の手動確認待ち'),
    ('park_opening','not_implemented',
     'B-01の開園許可管理は実装済み。来園者・観光収益と公開用の安全確認は未完成'),
    ('safety_incident_chain','not_implemented',
     '実用的な電力・フェンス安全・事故連鎖の統合シミュレーションは未完成'),
    ('isla_sorna_remote','not_implemented',
     'サイトBは遠隔通信のUI枠だけ。実通信・遠隔操作は未完成'),
    ('nublar_map_geometry','reference_only',
     'ヌブラルの参考16区画は画像上の相対座標でありゲーム内の実設備座標ではない'),
)


def inspect_release_world(gateway):
    """Inspect authoritative world and UI projections without editing SQLite.

    A failing check is reported in the response rather than silently "fixed".
    If the executive lacks authorization, gateway.context() fails closed.
    """
    context=gateway.context()
    store=gateway.m.store
    world=store.get_world(gateway.m.world_id)
    if not world:
        raise ValueError('世界が見つかりません。')
    conn=store.connection
    before=conn.total_changes
    rows=conn.execute('PRAGMA integrity_check').fetchall()
    sqlite_ok=(len(rows)==1 and rows[0][0]=='ok')
    foreign_key_issues=conn.execute('PRAGMA foreign_key_check').fetchall()
    overview_data=overview(gateway)
    people=directory(gateway)
    map_data=nublar_reference_map(gateway)
    saves=catalog(gateway)
    checks=[]

    def check(check_id,ok,description):
        checks.append({'id':check_id,'passed':bool(ok),'description':description})

    try:
        date.fromisoformat(world['current_date'])
        date_valid=True
    except (TypeError,ValueError):
        date_valid=False

    check('sqlite_integrity',sqlite_ok,'SQLiteデータベースの完全性')
    check('foreign_key_integrity',not foreign_key_issues,'外部キーの整合性')
    check('schema_version',world['schema_version']==SCHEMA_VERSION,
          'サポート対象の保存形式であること')
    check('world_date',date_valid and
          world['current_date']==context['date']==overview_data['date']
          ==people['date'],'ゲーム内日付の整合性')
    check('company_finance',context['cash_cents']==overview_data['cash_cents'],
          '会社残高の表示整合性')
    check('staff_count',context['staff_count']==overview_data['staff_count'],
          '会社人員数の表示整合性')
    check('selected_world',saves['selected_world_id']==gateway.m.world_id
          and sum(1 for w in saves['worlds'] if w['selected'])==1,
          '保存済み世界の選択状態')
    check('no_unverified_opening',
          overview_data['visitor_admission_enabled'] is False and
          all(site['visitor_admission_enabled'] is False
              for site in overview_data['sites']),
          'B-01の管理上の開園許可を来園者の営業開始・安全認証と混同しない')
    check('nublar_reference_only',
          map_data['site_id']=='nublar'
          and map_data['gps_coordinates'] is False
          and map_data['fence_closure_confirmed'] is False
          and len(map_data['areas'])==16
          and all(area['is_active_game_paddock'] is False
                  for area in map_data['areas']),
          '参照区画図を実施設や安全認定として扱わない')
    check('sorna_remote_only',
          people['site_b']['map_available'] is False
          and people['site_b']['contactable'] is False,
          'ソルナの未実装地図・通信先を使用可能と表示しない')
    check('read_only',conn.total_changes==before,
          '診断と画面表示が世界データを書き換えない')

    all_pass=all(item['passed'] for item in checks)
    return {
        'world_id':gateway.m.world_id,
        'world_name':world['name'],
        'game_date':world['current_date'],
        'schema_version':world['schema_version'],
        'storage':'in_memory' if store.path==':memory:' else 'file_backed',
        'diagnostic_status':'pass' if all_pass else 'fail',
        'checks':checks,
        'passed_count':sum(item['passed'] for item in checks),
        'failed_count':sum(not item['passed'] for item in checks),
        'foreign_key_violation_count':len(foreign_key_issues),
        'release_gates':[{'id':gate_id,'status':status,'reason':reason}
                         for gate_id,status,reason in RELEASE_GATES],
        'public_release_ready':False,
        'manual_validation_complete':False,
        'qa_scope':'internal_offline_diagnostics',
        'data_modified':False,
        'api_calls':0,
    }
