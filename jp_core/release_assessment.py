"""Phase 11-04: conservative decision for the INITIAL local development preview.

This is a transparent *scope and readiness* report, not authorization to
publish, merge, expose network access, or start unfinished park operations.
Never infer completion of a release gate from passing SQLite checks alone.
"""
from .release_diagnostics import inspect_release_world


RELEASE_SCOPE = {
    'name':'1985 InGen internal local developer preview',
    'player_experience':(
        '中央管制室で経営状況を確認し、承認付きの一部経営指示、'
        '人物・部門状況、ヌブラル参考図、ローカルセーブ管理を試す'
    ),
    'requires_localhost':True,
    'supports_unattended_public_server':False,
    'browser_manual_qa_required':True,
    'network_publication_allowed':False,
}


def assess_release(gateway):
    """Return an explicit release HOLD, even if all internal checks pass."""
    diagnostic=inspect_release_world(gateway)
    gate_list=diagnostic['release_gates']
    unresolved=[{'id':g['id'],'status':g['status'],'reason':g['reason']}
                for g in gate_list if g['status']!='passed']
    internal_ok=diagnostic['diagnostic_status']=='pass'
    return {
        'world_id':diagnostic['world_id'],
        'game_date':diagnostic['game_date'],
        'scope':dict(RELEASE_SCOPE),
        'internal_diagnostic':{
            'status':diagnostic['diagnostic_status'],
            'passed':diagnostic['passed_count'],
            'failed':diagnostic['failed_count'],
            'total':len(diagnostic['checks'])
        },
        'development_preview':'available_in_disposable_local_demo'
            if internal_ok else 'blocked_by_internal_diagnostic',
        'public_release_decision':'HOLD',
        'public_release_ready':False,
        'unresolved_release_gates':unresolved,
        'unresolved_gate_count':len(unresolved),
        'manual_browser_qa':'not_verified',
        'multi_hour_qa':'not_verified',
        'gemini_live_qa':'not_verified',
        'real_save_migration':'not_verified',
        'does_not_authorize_any_mutation':True,
        'changes_to_world':False,
        'api_calls':0,
        'recommendation':(
            'ローカル使い捨てデモでの検証を継続し、'
            '手動23項目と未完成の開園・通信・事故連鎖を扱うまで一般公開を保留。'
        )
    }
