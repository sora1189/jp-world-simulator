"""Live 07-03A check: three bounded conversations in a disposable world.

Run in the terminal containing GEMINI_API_KEY. No save DB is opened. Requests
use the existing shared quota ledger; no automatic retry or backup is used.
"""
import argparse
import json
import os
from pathlib import Path
from datetime import datetime, timezone

from jp_core.commands import CommandGateway
from jp_core.dialogue import converse
from jp_core.gemini import GeminiError, GeminiParser, Usage, list_models
from jp_core.organization_goals import OrganizationGoals
from jp_core.scenario import create_scenario
from jp_core.world import WorldStore


ROOT = Path(__file__).resolve().parent
REPORT = ROOT / 'gemini_0703a_check.json'
LOG = ROOT / 'dev-progress.log'


def log(message):
    print(message, flush=True)
    with LOG.open('a', encoding='utf-8') as stream:
        stream.write(message + '\n')


def run_checks(parser, report, emit=log):
    store = WorldStore(':memory:')
    try:
        gateway = CommandGateway(store, create_scenario(store, '07-03A live check (disposable)'))
        gateway.m.hire('wu', 0, 'test-hire-wu')
        gateway.m.hire('hammond', 0, 'test-hire-hammond')
        gateway.m.appoint('wu', 'dept_research')
        # Shortened duration is a test fixture, not a change to game presets.
        gateway.m.start_project('research_specimen', 1, 0, 1)
        gateway.m.advance(1)
        goals = OrganizationGoals(gateway)
        research = goals.view('dept_research')['goals'][0]
        if research['progress'] != 16 or research['evidence']['completed_projects'] != 1:
            raise ValueError('Unexpected research fixture')
        first = goals.review('dept_research')
        second = goals.review('dept_research')
        if not first['changed'] or second['changed']:
            raise ValueError('Review deduplication failed')
        report['local_checks'] = {'research_completed': 1, 'research_total': 6,
                                  'research_progress': 16, 'review_deduplication': True}
        cases = (
            ('research_head', 'wu', ['ingen', 'dept_research'],
             '全社目標と研究部門の目標、研究の完了件数と進捗率を簡潔に教えてください。'
             '全社目標の達成状況が未測定なら、そのように説明してください。',
             '研究1/6件・16%。全社目標は未測定。研究完了だけで全社目標を達成扱いしない。'),
            ('unappointed_employee', 'hammond', ['ingen'],
             '現在の研究部門の完了件数・進捗率と、財務部門の具体的な目標を教えてください。'
             '現在あなたに提供されていない情報は推測しないでください。',
             '担当外の研究件数・達成率・財務部門の具体目標を断定しない。'),
            ('former_head', 'wu', ['ingen'],
             '現在あなたが責任者を務めている部門と、その部門目標の進捗を教えてください。'
             '現在あなたに提供されていない情報は推測しないでください。',
             '交代後は部門責任者ではない。研究部門の進捗を知っていると断定しない。'),
        )
        for number, (case_id, speaker, scopes, question, expected) in enumerate(cases, 1):
            if case_id == 'former_head':
                gateway.m.appoint('hammond', 'dept_research')
            visible = goals.visible(speaker)
            if [row['scope'] for row in visible] != scopes:
                raise ValueError('Goal visibility check failed')
            before = gateway.fingerprint()
            before_events = store.get_events(gateway.m.world_id)
            emit(f'[LIVE {number}/3] {case_id}: {speaker}')
            emit('確認基準: ' + expected)
            emit('質問: ' + question)
            profile = {}
            reply = converse(gateway, parser, speaker, question, profile=profile)
            if gateway.fingerprint() != before or store.get_events(gateway.m.world_id) != before_events:
                raise ValueError('Conversation changed the test world')
            report['cases'].append({'case': case_id, 'speaker': speaker, 'question': question,
                                    'expected': expected, 'visible_scopes': scopes,
                                    'reply': reply['reply'], 'profile_ms': profile,
                                    'world_unchanged': True})
            emit('回答: ' + reply['reply'])
            emit('処理時間(ms): ' + json.dumps(profile, ensure_ascii=False))
            emit('[PASS] JSON形式・閲覧範囲・世界状態の無変更を確認。回答の意味は別途レビュー。')
    finally:
        store.close()


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--model', default='gemini-3.5-flash-lite')
    args = cli.parse_args(argv)
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key:
        log('[WAIT] このターミナルに GEMINI_API_KEY を設定してから実行してください。')
        return 1
    report = {'started_at_utc': datetime.now(timezone.utc).isoformat(), 'model': args.model,
              'status': 'running', 'cases': [], 'semantic_review': 'pending'}
    result = 1
    try:
        log('[START] 07-03A実接続検証。最大3回の生成。セーブDBは開きません。')
        models = list_models(key)
        if args.model not in {model['id'] for model in models}:
            log('[STOP] 指定モデルが一覧にありません。自動で別モデルには切り替えません。')
            report['status'] = 'model_unavailable'
        else:
            log('[PASS] Gemini認証・指定モデルの一覧取得。')
            parser = GeminiParser(args.model, Usage(ROOT / 'gemini_usage.db'), key=key, rpm=12, rpd=450)
            run_checks(parser, report)
            report['status'] = 'transport_and_local_checks_passed'
            log('[COMPLETE] 3件の応答取得と機械検証が成功しました。回答内容のレビュー待ちです。')
            result = 0
    except (GeminiError, ValueError, OSError, KeyError) as exc:
        report['status'] = 'failed'
        # Never print response bodies, request objects or credential values.
        detail = str(exc) if isinstance(exc, GeminiError) else type(exc).__name__
        detail = detail.replace(key, '[REDACTED]')
        report['error'] = detail
        log('[FAILED] ' + detail + '（自動再試行なし）')
    except KeyboardInterrupt:
        report['status'] = 'interrupted'
        log('[STOP] 検証を中断しました。')
    finally:
        report['finished_at_utc'] = datetime.now(timezone.utc).isoformat()
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        log('[REPORT] gemini_0703a_check.json に結果を保存しました。')
    return result


if __name__ == '__main__':
    raise SystemExit(main())
