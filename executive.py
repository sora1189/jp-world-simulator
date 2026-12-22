"""Interactive executive CLI: model can propose, only user can approve."""
import argparse
import json
import time
from jp_core.reporting import render
from jp_core.memory import MemoryStore
from jp_core.history import history
from jp_core.dialogue import converse, speaker_context, interview
from jp_core.permissions import candidate_context
from jp_core.organization_memory import propose_note, approve_note, recall_notes
from jp_core.meetings import meeting, prepare, record_minutes, followup
from jp_core.negotiation import Negotiation, offer
from jp_core.duties import Duties
from jp_core.autonomy import Autonomy
from jp_core.activity_queue import ActivityQueue
from jp_core.goals import Goals
from jp_core.organization_goals import OrganizationGoals
from jp_core.department_plans import DepartmentPlans
from jp_core.work_allocation import WorkAllocation
from jp_core.department_requests import DepartmentRequests
from jp_core.budget_requests import BudgetRequests
from jp_core.organization_scheduler import OrganizationScheduler
from jp_core.department_desk_work import DepartmentDeskWork
from jp_core.staff_operations import StaffOperations, SKILLS
from jp_core.project_staffing import capacity_report, project_report
from jp_core.staff_wellbeing import StaffWellbeing
from jp_core.staff_handoff import StaffHandoff
from jp_core.staff_optimizer import StaffOptimizer
from jp_core.staff_demand import StaffDemand
from jp_core.world_incidents import WorldIncidents
from jp_core.causal_history import CausalHistory
from jp_core.world_audit import WorldAudit
from jp_core.park_operations import ParkOperations
from jp_core.power_grid import PowerGrid
from jp_core.containment import Containment
from jp_core.dino_research import DinoResearch
from jp_core.embryo_batches import EmbryoBatches
from jp_core.embryo_inventory import EmbryoInventory
from jp_core.dinosaur_lifecycle import DinosaurLifecycle
from jp_core.dinosaur_care import DinosaurCare
from jp_core.dinosaur_welfare import DinosaurWelfare
from jp_core.welfare_cases import WelfareCases
from jp_core.welfare_followup import WelfareFollowup
from jp_core.paddock_operations import PaddockOperations
from jp_core.dinosaur_biology import report as biology_report
from jp_core.autonomous_care import assign_site as care_assign_site, report as care_staff_report
from jp_core.feed_procurement import configure as feed_policy, report as feed_procurement_report
from jp_core.veterinary import assign_vet, purchase as vet_purchase, report as vet_report
from jp_core.reproduction import report as reproduction_report, developer_truth
from jp_core.dinosaur_behavior import report as behavior_report
from jp_core.ecosystem_interactions import report as ecosystem_report
from jp_core.dinosaur_personality import report as personality_report
from jp_core.dinosaur_social_dynamics import report as social_dynamics_report
from jp_core.dinosaur_observations import report as observation_report
from jp_core.dinosaur_care_cases import DinosaurCareCases
from jp_core.dinosaur_care_workplans import DinosaurCareWorkplans
from jp_core.dinosaur_care_work_reports import DinosaurCareWorkReports
from jp_core.dinosaur_care_followup import DinosaurCareFollowup
from jp_core.dinosaur_care_audit import audit as dinosaur_care_audit
from jp_core.plans import Plans, options as plan_options
from jp_core.plan_activities import PlanActivities
from jp_core.goal_cycle import GoalCycle
from jp_core.relationships import inspect as inspect_relationship, proposal as relationship_proposal, approve as approve_relationship, LABELS
from jp_core.world import WorldStore
from jp_core.commands import CommandGateway
from jp_core.ai import OfflineParser
from jp_core.gemini import GeminiParser, Usage, GeminiError
from jp_core.recovery import ResilientParser


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--db', default='jp_new_phase02.db')
    p.add_argument('world_id')
    p.add_argument('--gemini-model', help='Exact free-tier model ID confirmed in AI Studio')
    p.add_argument('--rpm', type=int, default=12)
    p.add_argument('--rpd', type=int, default=450)
    p.add_argument('--backup-model', choices=['gemini-3.1-flash-lite'])
    p.add_argument('--no-memory', action='store_true', help='Disable dialogue history reads and writes')
    p.add_argument('--profile-dialogue',action='store_true',help='Print context, model and save timing')
    p.add_argument('--json', action='store_true', help='Raw report output for debugging')
    args = p.parse_args()
    if args.backup_model and (args.gemini_model != 'gemini-3.5-flash-lite'):
        p.error('Backup supported only with confirmed Flash Lite primary')
    store = WorldStore(args.db)
    try:
        gateway = CommandGateway(store, args.world_id)
        memory = None if args.no_memory else MemoryStore(store)
        parser = OfflineParser()
        if args.gemini_model:
            usage = Usage()
            primary = GeminiParser(args.gemini_model, usage, rpm=args.rpm, rpd=args.rpd)
            backup = GeminiParser(args.backup_model, usage, rpm=args.rpm, rpd=args.rpd) if args.backup_model else None
            parser = ResilientParser(primary, backup)
        last_meeting=None
        negotiation=Negotiation(gateway)
        duties=Duties(gateway)
        autonomy=Autonomy(gateway)
        goals=Goals(gateway)
        organization_goals=OrganizationGoals(gateway)
        department_plans=DepartmentPlans(gateway)
        work_allocation=WorkAllocation(gateway)
        department_requests=DepartmentRequests(gateway)
        budget_requests=BudgetRequests(gateway)
        organization_scheduler=OrganizationScheduler(gateway)
        desk_work=DepartmentDeskWork(gateway)
        staff_operations=StaffOperations(gateway)
        staff_wellbeing=StaffWellbeing(gateway)
        staff_handoff=StaffHandoff(gateway)
        staff_optimizer=StaffOptimizer(gateway)
        staff_demand=StaffDemand(gateway)
        world_incidents=WorldIncidents(gateway)
        causal_history=CausalHistory(gateway)
        world_audit=WorldAudit(gateway)
        park_operations=ParkOperations(gateway)
        power_grid=PowerGrid(gateway)
        containment=Containment(gateway)
        dino_research=DinoResearch(gateway)
        embryo_batches=EmbryoBatches(gateway)
        embryo_inventory=EmbryoInventory(gateway)
        dinosaur_lifecycle=DinosaurLifecycle(gateway)
        dinosaur_care=DinosaurCare(gateway)
        dinosaur_welfare=DinosaurWelfare(gateway)
        dinosaur_care_cases=DinosaurCareCases(gateway)
        dinosaur_care_workplans=DinosaurCareWorkplans(gateway)
        dinosaur_care_work_reports=DinosaurCareWorkReports(gateway)
        dinosaur_care_followup=DinosaurCareFollowup(gateway)
        welfare_cases=WelfareCases(gateway)
        welfare_followup=WelfareFollowup(gateway)
        paddocks=PaddockOperations(gateway)
        plans=Plans(gateway)
        activities=ActivityQueue(gateway)
        activities.tick()
        personal=PlanActivities(gateway)
        personal.tick()
        cycles=GoalCycle(gateway)
        cycles.tick()
        print('InGen executive CLI / 終了: exit')
        while True:
            try:
                text = input('指示> ').strip()
                if text == 'exit':
                    break
                if text == '/reconnect':
                    if isinstance(parser, ResilientParser):
                        parser.reconnect()
                        print('一時停止を解除。次の指示で接続確認します。')
                    else:
                        print('オフラインモードです。')
                    continue
                if text == '/people':
                    print('advisor: 経営補佐（仮想アドバイザー）')
                    for e in gateway.context()['entities']:
                        if e['type']=='person' and e['id']!='player':
                            try:
                                speaker_context(gateway,e['id'])
                                available='会話可能'
                            except ValueError:
                                try:
                                    candidate_context(gateway.context(),gateway.m.snapshot()[1],e['id'])
                                    available='仮面談可能（未確認候補）'
                                except ValueError:
                                    available='会話不可'
                            print(e['id']+': '+e['name']+' / '+available)
                    continue
                if text=='/timeline' or text.startswith('/timeline '):
                    query=text[len('/timeline'):].strip()
                    print(json.dumps(history(gateway,query),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/events '):
                    parts=text.split(maxsplit=3)
                    if len(parts)<3:
                        print('使い方: /events YYYY-MM-DD YYYY-MM-DD [検索語]')
                        continue
                    print(json.dumps(history(gateway,parts[3] if len(parts)==4 else '',start=parts[1],end=parts[2]),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/memory-audit '):
                    speaker=text.split(maxsplit=1)[1]
                    speaker_context(gateway,speaker)
                    if memory is None:
                        print('記憶機能は無効です。')
                    else:
                        print(json.dumps(memory.audit(args.world_id,speaker),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/invalidate '):
                    parts=text.split(maxsplit=3)
                    if len(parts)!=4:
                        print('使い方: /invalidate advisor 記憶ID 訂正理由')
                        continue
                    speaker_context(gateway,parts[1])
                    if memory is None:
                        print('記憶機能は無効です。')
                        continue
                    memory_id=int(parts[2])
                    if input('記憶を無効化しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        memory.invalidate(args.world_id,parts[1],memory_id,parts[3])
                        print('記憶を無効化しました。元の記録は監査用に保持します。')
                    else:
                        print('取消。')
                    continue
                if text.startswith('/recall '):
                    parts=text.split(maxsplit=2)
                    if len(parts)!=3:
                        print('使い方: /recall advisor 検索語')
                        continue
                    speaker_context(gateway,parts[1])
                    if memory is None:
                        print('記憶機能は無効です。')
                    else:
                        matches=memory.search(args.world_id,parts[1],parts[2],exclude_recent=0)
                        print(json.dumps(matches,ensure_ascii=False,indent=2) if matches else '関連する記憶はありません。')
                    continue
                if text.startswith('/history '):
                    speaker=text.split(maxsplit=1)[1]
                    speaker_context(gateway,speaker)
                    if memory is None:
                        print('記憶機能は無効です。')
                    else:
                        for turn in memory.recent(args.world_id,speaker):
                            print('#'+str(turn['id'])+' / '+turn['game_date']+' / '+turn['question']+'\n  '+turn['reply'])
                    continue
                if text=='/goal-cycles':
                    personal.tick()
                    print(json.dumps(cycles.tick(),ensure_ascii=False,indent=2))
                    continue
                if text=='/replan-requests':
                    personal.tick()
                    cycles.tick()
                    print(json.dumps(cycles.requests(),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/goal-cycle-history '):
                    print(json.dumps(cycles.history(text.split(maxsplit=1)[1]),ensure_ascii=False,indent=2))
                    continue
                if text=='/personal-activities':
                    print(json.dumps(personal.tick(),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/plan-approve '):
                    pid=text.split(maxsplit=1)[1]
                    expected=personal.preview(pid)
                    print(json.dumps(expected,ensure_ascii=False,indent=2))
                    if input('この業務を実行しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(personal.approve(pid,expected),ensure_ascii=False,indent=2))
                        autonomy.scan()
                        activities.tick()
                        personal.tick()
                        cycles.tick()
                    continue
                if text.startswith('/plan-reject '):
                    pid=text.split(maxsplit=1)[1]
                    if input('業務提案を却下しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(personal.reject(pid),ensure_ascii=False,indent=2))
                        cycles.tick()
                    continue
                if text.startswith('/plan-options '):
                    print(json.dumps(plan_options(gateway,text.split(maxsplit=1)[1]),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/plan-history '):
                    print(json.dumps([{k:v for k,v in p.items() if k!='signature'} for p in plans.history(text.split(maxsplit=1)[1])],ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/plan-current '):
                    print(json.dumps(plans.current(text.split(maxsplit=1)[1]),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/plan-review '):
                    speaker=text.split(maxsplit=1)[1]
                    if not plan_options(gateway,speaker):
                        print('現在、行動計画候補はありません。')
                        continue
                    if not isinstance(parser,ResilientParser):
                        print('計画の生成にはGemini接続が必要です。')
                        continue
                    if input('人物に計画を求めますか？（通常最大1回の生成、業務実行なし） (yes/はい)> ').strip().lower() in ('yes','はい'):
                        try:
                            print(json.dumps(plans.propose(parser,speaker),ensure_ascii=False,indent=2))
                            personal.tick()
                            cycles.tick()
                        except GeminiError as exc:
                            print('計画を取得できません: '+str(exc))
                    continue
                if text=='/dinosaur-care-audit' or text.startswith('/dinosaur-care-audit '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /dinosaur-care-audit [停滞判定日数 0～365]')
                    else:
                        try:
                            days=int(parts[1]) if len(parts)==2 else 7
                            print(json.dumps(dinosaur_care_audit(gateway,days),
                                ensure_ascii=False,indent=2))
                        except ValueError as exc:
                            print(str(exc))
                    continue
                if text=='/dinosaur-care-followup':
                    print(json.dumps(dinosaur_care_followup.status(),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dinosaur-care-verified-resolve '):
                    parts=text.split(maxsplit=3)
                    if len(parts)!=4:
                        print('使い方: /dinosaur-care-verified-resolve 案件番号 職員ID 判断根拠')
                    else:
                        try:
                            print(json.dumps(dinosaur_care_followup.verified_resolve(
                                int(parts[1]),parts[2],parts[3]),ensure_ascii=False,indent=2))
                        except ValueError as exc:
                            print(str(exc))
                    continue
                if text=='/dinosaur-care-work-reports':
                    print(json.dumps(dinosaur_care_work_reports.status(),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dinosaur-care-work-report '):
                    parts=text.split(maxsplit=3)
                    if len(parts)!=4:
                        print('使い方: /dinosaur-care-work-report 案件番号 職員ID 作業確認内容')
                    else:
                        try:
                            print(json.dumps(dinosaur_care_work_reports.attest(
                                int(parts[1]),parts[2],parts[3]),ensure_ascii=False,indent=2))
                        except ValueError as exc:
                            print(str(exc))
                    continue
                if text=='/dinosaur-care-workplans':
                    print(json.dumps(dinosaur_care_workplans.status(),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dinosaur-care-workplan '):
                    parts=text.split(maxsplit=4)
                    if len(parts)!=5:
                        print('使い方: /dinosaur-care-workplan 案件番号 職員ID YYYY-MM-DD 対応指示')
                    else:
                        try:
                            print(json.dumps(dinosaur_care_workplans.schedule(
                                int(parts[1]),parts[2],parts[3],parts[4]),
                                ensure_ascii=False,indent=2))
                        except ValueError as exc:
                            print(str(exc))
                    continue
                if text=='/dinosaur-care-cases':
                    print(json.dumps(dinosaur_care_cases.status(),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dinosaur-care-case '):
                    parts=text.split(maxsplit=4)
                    if len(parts)!=5:
                        print('使い方: /dinosaur-care-case 案件番号 assign|resolve 職員ID 根拠')
                    else:
                        try:
                            print(json.dumps(dinosaur_care_cases.decide(
                                int(parts[1]),parts[2],parts[3],parts[4]),
                                ensure_ascii=False,indent=2))
                        except ValueError as exc:
                            print(str(exc))
                    continue
                if text=='/dinosaur-observations' or text.startswith('/dinosaur-observations '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /dinosaur-observations [nublar|sorna]')
                    else:
                        print(json.dumps(observation_report(gateway,parts[1] if len(parts)==2 else None),ensure_ascii=False,indent=2))
                    continue
                if text=='/dinosaur-social':
                    print(json.dumps(social_dynamics_report(gateway),ensure_ascii=False,indent=2))
                    continue
                if text=='/dinosaur-personality':
                    print(json.dumps(personality_report(gateway),ensure_ascii=False,indent=2))
                    continue
                if text=='/ecosystem':
                    print(json.dumps(ecosystem_report(gateway),ensure_ascii=False,indent=2))
                    continue
                if text=='/dinosaur-behavior':
                    print(json.dumps(behavior_report(gateway),ensure_ascii=False,indent=2))
                    continue
                if text=='/reproduction-reports':
                    print(json.dumps(reproduction_report(gateway),ensure_ascii=False,indent=2))
                    continue
                if text=='/debug-reproduction' and args.json:
                    print(json.dumps(developer_truth(gateway),ensure_ascii=False,indent=2))
                    continue
                if text=='/veterinary':
                    print(json.dumps(vet_report(gateway),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/vet-assign '):
                    parts=text.split()
                    if len(parts)!=3:
                        print('使い方: /vet-assign 職員ID nublar|sorna')
                    elif input('ゲーム内獣医職への任命を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(assign_vet(gateway,parts[1],parts[2]),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text.startswith('/vet-supply-buy '):
                    parts=text.split()
                    if len(parts)!=5:
                        print('使い方: /vet-supply-buy 島 数量 単価セント 伝票番号')
                    elif input('医療資材の購入を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(vet_purchase(gateway,parts[1],int(parts[2]),int(parts[3]),parts[4]),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text=='/feed-procurement':
                    print(json.dumps(feed_procurement_report(gateway),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/feed-policy '):
                    parts=text.split()
                    if len(parts)!=7:
                        print('使い方: /feed-policy 島 餌種 在庫目標日数 単価セント 残予算セント 配送日数')
                    elif input('この残予算内の自動発注を承認しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(feed_policy(gateway,parts[1],parts[2],*map(int,parts[3:])),
                                         ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text=='/care-staff':
                    print(json.dumps(care_staff_report(gateway),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/care-staff-site '):
                    parts=text.split()
                    if len(parts)!=3:
                        print('使い方: /care-staff-site 職員ID nublar|sorna')
                    elif input('飼育業務の担当島を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(care_assign_site(gateway,parts[1],parts[2]),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text=='/dinosaur-biology':
                    print(json.dumps(biology_report(gateway),ensure_ascii=False,indent=2))
                    continue
                if text=='/paddocks' or text.startswith('/paddocks '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /paddocks [nublar|sorna]')
                    else:
                        print(json.dumps(paddocks.status(parts[1] if len(parts)==2 else None),
                                         ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/paddock-config '):
                    parts=text.split(maxsplit=5)
                    if len(parts)!=6:
                        print('使い方: /paddock-config 区画ID 種ID 定員 担当者ID 根拠')
                    elif input('暫定のゲーム内収容条件を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(paddocks.configure(parts[1],parts[2],int(parts[3]),parts[4],parts[5]),
                                         ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text.startswith('/paddock-force-release '):
                    parts=text.split(maxsplit=3)
                    if len(parts)!=4:
                        print('使い方: /paddock-force-release 個体ID 区画ID 強行理由')
                    else:
                        print('重大警告: 柵・電力・給餌・職員・定員が不足していても移動します。')
                        print('脱走や事故はこの命令だけでは確定しません。')
                        if input('危険を承知で強行しますか？ (override/強行)> ').strip().lower() in ('override','強行'):
                            print(json.dumps(paddocks.force_release(parts[1],parts[2],parts[3]),
                                             ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text.startswith(('/paddock-transfer ','/paddock-return ')):
                    parts=text.split(maxsplit=4)
                    if len(parts)!=5:
                        print('使い方: /paddock-transfer または /paddock-return 個体ID 施設ID 担当者ID 根拠')
                    elif input('ゲーム内の収容先変更を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        move=paddocks.transfer if parts[0]=='/paddock-transfer' else paddocks.return_to_lab
                        print(json.dumps(move(parts[1],parts[2],parts[3],parts[4]),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text=='/welfare-followups' or text.startswith('/welfare-followups '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /welfare-followups [期限接近日数 0～365]')
                    else:
                        print(json.dumps(welfare_followup.report(
                            int(parts[1]) if len(parts)==2 else 2),
                            ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/welfare-schedule '):
                    parts=text.split(maxsplit=4)
                    if len(parts)!=5:
                        print('使い方: /welfare-schedule 案件番号 担当者ID YYYY-MM-DD 対応方針')
                    else:
                        print('警告案件にゲーム内の対応期限と担当者を設定します。自動給餌・治療は行いません。')
                        if input('担当者と期限を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(welfare_followup.schedule(
                                int(parts[1]),parts[2],parts[3],parts[4]),
                                ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text=='/welfare-cases':
                    print(json.dumps(welfare_cases.status(),ensure_ascii=False,indent=2))
                    continue
                if text=='/welfare-capture' or text.startswith('/welfare-capture '):
                    parts=text.split()
                    if len(parts)>3:
                        print('使い方: /welfare-capture [nublar|sorna] [確認間隔日数]')
                    else:
                        print('現在の記録にある警告を案件台帳へ保存します。給餌・治療などは実行しません。')
                        if input('警告を記録しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(welfare_cases.capture(
                                parts[1] if len(parts)>=2 else None,
                                int(parts[2]) if len(parts)==3 else 7),
                                ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text.startswith('/welfare-decision '):
                    parts=text.split(maxsplit=4)
                    if len(parts)!=5:
                        print('使い方: /welfare-decision 案件番号 acknowledge|resolve 担当者ID 判断根拠')
                    else:
                        print('警告の担当者・判断を記録します。対応の実行や健康の自動変更は行いません。')
                        if input('案件の判断を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(welfare_cases.decide(
                                int(parts[1]),parts[2],parts[3],parts[4]),
                                ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text=='/dinosaur-welfare' or text.startswith('/dinosaur-welfare '):
                    parts=text.split()
                    if len(parts)>3:
                        print('使い方: /dinosaur-welfare [nublar|sorna] [餌記録確認間隔1～365ゲーム日]')
                    else:
                        site=parts[1] if len(parts)>=2 else None
                        days=int(parts[2]) if len(parts)==3 else 7
                        print(json.dumps(dinosaur_welfare.review(site,days),
                                         ensure_ascii=False,indent=2))
                    continue
                if text=='/dinosaur-care' or text.startswith('/dinosaur-care '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /dinosaur-care [nublar|sorna]')
                    else:
                        print(json.dumps(dinosaur_care.status(
                            parts[1] if len(parts)==2 else None),
                            ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dinosaur-feed-buy '):
                    parts=text.split()
                    if len(parts)!=6:
                        print('使い方: /dinosaur-feed-buy nublar|sorna meat|plants|fish 数量 単価USDセント 取引参照')
                    else:
                        print('餌の購入はInGenの現金残高を減額し、指定島の在庫を増加させます。')
                        if input('購入・支出を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(dinosaur_care.purchase(
                                parts[1],parts[2],int(parts[3]),int(parts[4]),parts[5]),
                                ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text.startswith('/dinosaur-feed '):
                    parts=text.split(maxsplit=5)
                    if len(parts)!=6:
                        print('使い方: /dinosaur-feed 個体ID meat|plants|fish 数量 担当者ID 記録根拠')
                    else:
                        print('実ゲーム内の餌在庫を消費し給餌履歴を保存します。健康状態は自動変更しません。')
                        if input('給餌と在庫消費を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(dinosaur_care.feed(
                                parts[1],parts[2],int(parts[3]),parts[4],parts[5]),
                                ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text.startswith('/dinosaur-quarantine '):
                    parts=text.split(maxsplit=4)
                    if len(parts)!=5:
                        print('使い方: /dinosaur-quarantine 個体ID 移動先研究室ID 担当者ID 根拠')
                    else:
                        print('同じ島の稼働中研究室への隔離移送のみ許可。飼育囲いへの移送はできません。')
                        if input('隔離研究室を変更しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(dinosaur_care.relocate_quarantine(
                                parts[1],parts[2],parts[3],parts[4]),
                                ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text=='/dinosaurs' or text.startswith('/dinosaurs '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /dinosaurs [個体ID]')
                    else:
                        result=dinosaur_lifecycle.status()
                        if len(parts)==2:
                            result['dinosaurs']=[d for d in result['dinosaurs']
                                if d['dinosaur_id']==parts[1]]
                        print(json.dumps(result,ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dinosaur-hatch '):
                    parts=text.split(maxsplit=4)
                    if len(parts)!=5:
                        print('使い方: /dinosaur-hatch 胚ID 新個体ID 研究担当者ID 孵化確認根拠')
                    else:
                        print('孵化を経営者が明示申告し、生きたゲーム内個体を隔離研究施設に登録します。')
                        print('孵化・安全認定の自動化や囲いへの移送は行いません。')
                        if input('個体生成と種別個体数増加を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(dinosaur_lifecycle.hatch(
                                parts[1],parts[2],parts[3],parts[4]),
                                ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text.startswith('/dinosaur-health '):
                    parts=text.split(maxsplit=4)
                    if len(parts)!=5:
                        print('使い方: /dinosaur-health 個体ID unknown|stable|needs_care|critical|deceased 担当者ID 根拠')
                    else:
                        print('個体の健康状態を申告更新します。deceased指定は種別個体数を1減らす不可逆処理です。')
                        if input('健康記録を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(dinosaur_lifecycle.health(
                                parts[1],parts[2],parts[3],parts[4]),
                                ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text=='/embryo-specimens' or text.startswith('/embryo-specimens '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /embryo-specimens [バッチID]')
                    else:
                        print(json.dumps(embryo_inventory.status(
                            parts[1] if len(parts)==2 else None),
                            ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/embryo-register '):
                    parts=text.split(maxsplit=4)
                    if len(parts)!=5:
                        print('使い方: /embryo-register 胚ID 承認済バッチID 研究者ID 根拠')
                    else:
                        print('胚の存在を人が申告するゲーム内台帳です。生物の生成・孵化は行いません。')
                        if input('申告記録を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(embryo_inventory.register(
                                parts[1],parts[2],parts[3],parts[4]),
                                ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text.startswith('/embryo-stage '):
                    parts=text.split(maxsplit=4)
                    if len(parts)!=5:
                        print('使い方: /embryo-stage 胚ID registered|incubating|viability_review|nonviable 研究者ID 根拠')
                    else:
                        print('胚台帳の申告状態のみ更新します。孵化や恐竜個体生成は行いません。')
                        if input('状態変更を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(embryo_inventory.transition(
                                parts[1],parts[2],parts[3],parts[4]),
                                ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text=='/embryo-plans' or text.startswith('/embryo-plans '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /embryo-plans [計画ID]')
                    else:
                        print(json.dumps(embryo_batches.status(parts[1]
                            if len(parts)==2 else None),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/embryo-plan '):
                    parts=text.split(maxsplit=7)
                    if len(parts)!=8:
                        print('使い方: /embryo-plan 計画ID 種ID nublar|sorna 研究施設ID 研究者ID 数量 計画目的')
                    else:
                        print('これは胚の製造計画の登録のみであり、生体や胚は生成しません。')
                        if input('計画を登録しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(embryo_batches.create(parts[1],parts[2],
                                 parts[3],parts[4],parts[5],int(parts[6]),parts[7]),
                                 ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text.startswith('/embryo-decide '):
                    parts=text.split()
                    if len(parts)!=3:
                        print('使い方: /embryo-decide 計画ID approve|cancel')
                    else:
                        print('計画の承認または取消だけを確定します。胚の作製や孵化は実行しません。')
                        if input('この判断を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(embryo_batches.decide(parts[1],parts[2]),
                                             ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text=='/dna-status':
                    print(json.dumps(dino_research.overview(),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dna-species '):
                    parts=text.split()
                    if len(parts)!=2:
                        print('使い方: /dna-species 種ID')
                    else:
                        print(json.dumps(dino_research.species(parts[1]),
                                         ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dna-review '):
                    parts=text.split(maxsplit=4)
                    if len(parts)!=5:
                        print('使い方: /dna-review 種ID specimen|ancient_dna|sequence|genome|embryo|hatch_preparation 研究者ID 根拠')
                    else:
                        print('研究段階の書類上の確認のみを記録します。胚・恐竜の生成、研究の自動完了、支出は行いません。')
                        if input('種別研究記録を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(dino_research.record(parts[1],
                                parts[2],parts[3],parts[4]),ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text=='/containment-status':
                    print(json.dumps(containment.overview(),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/containment-site '):
                    parts=text.split()
                    if len(parts)!=2:
                        print('使い方: /containment-site nublar|sorna')
                    else:
                        print(json.dumps(containment.site(parts[1]),
                                         ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/containment-inspect '):
                    parts=text.split(maxsplit=5)
                    if len(parts)!=6:
                        print('使い方: /containment-inspect 囲いID barrier|gate|backup|emergency_access pass|fail 担当社員ID 点検根拠')
                    else:
                        print('点検結果を自己申告として記録します。物理的安全認証・通電・恐竜の移動は実施しません。')
                        if input('点検記録を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(containment.record(parts[1],parts[2],
                                parts[3],parts[4],parts[5]),ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text=='/power-status':
                    print(json.dumps(power_grid.overview(),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/power-site '):
                    parts=text.split()
                    if len(parts)!=2:
                        print('使い方: /power-site nublar|sorna')
                    else:
                        print(json.dumps(power_grid.site(parts[1]),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/power-generator '):
                    parts=text.split()
                    if len(parts)!=3:
                        print('使い方: /power-generator 施設ID 計画容量kW')
                    else:
                        print('計画上の発電容量を登録します。実際の発電・建設・通電操作は行いません。')
                        if input('登録を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(power_grid.generator(parts[1],int(parts[2])),
                                             ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text.startswith('/power-connect '):
                    parts=text.split()
                    if len(parts)!=4:
                        print('使い方: /power-connect 需要施設ID 発電設備ID 計画需要kW')
                    else:
                        print('計画上の配電先を登録します。実配線工事や通電は行いません。')
                        if input('登録を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(power_grid.connect(parts[1],parts[2],
                                                                  int(parts[3])),
                                             ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text.startswith('/power-disconnect '):
                    parts=text.split()
                    if len(parts)!=2:
                        print('使い方: /power-disconnect 需要施設ID')
                    else:
                        print('計画上の供給元の設定だけ削除します。実配線の切断は行いません。')
                        if input('解除を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(power_grid.disconnect(parts[1]),
                                             ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text=='/park-status':
                    print(json.dumps(park_operations.overview(),
                                     ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/park-site '):
                    parts=text.split()
                    if len(parts)!=2:
                        print('使い方: /park-site nublar|sorna')
                    else:
                        print(json.dumps(park_operations.site(parts[1]),
                                         ensure_ascii=False,indent=2))
                    continue
                if text=='/world-audit' or text.startswith('/world-audit '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /world-audit [最大指摘数1～1000]')
                    else:
                        print(json.dumps(world_audit.run(
                            int(parts[1]) if len(parts)==2 else 100),
                            ensure_ascii=False,indent=2))
                    continue
                if text=='/causal-history' or text.startswith('/causal-history '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /causal-history [件数1～100]')
                    else:
                        print(json.dumps(causal_history.status(
                            int(parts[1]) if len(parts)==2 else 30),
                            ensure_ascii=False,indent=2))
                    continue
                if text in ('/causal-on','/causal-off'):
                    enabled=text.endswith('-on')
                    print('因果イベントの観測を'+('有効化' if enabled else '停止')+'します。')
                    print('歴史分岐は記録上の選択のみで、資金支出や施設への実害はありません。')
                    if input('設定を変更しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(causal_history.set_enabled(enabled),
                                         ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text=='/causal-timeline' or text.startswith('/causal-timeline '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /causal-timeline [件数1～100]')
                    else:
                        print(json.dumps(causal_history.timeline(
                            int(parts[1]) if len(parts)==2 else 30),
                            ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/causal-paths '):
                    parts=text.split()
                    if len(parts)!=4:
                        print('使い方: /causal-paths 種別 対象ID 発生回数')
                    else:
                        print(json.dumps(causal_history.branches(
                            parts[1],parts[2],int(parts[3])),
                            ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/causal-choose '):
                    parts=text.split()
                    if len(parts)!=5:
                        print('使い方: /causal-choose 種別 対象ID 発生回数 monitor|prioritize_review')
                    else:
                        print('これは物理的な対応指示ではなく、歴史上の方針を記録します。')
                        if input('選択を確定しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(causal_history.choose(
                                parts[1],parts[2],int(parts[3]),parts[4]),
                                ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text=='/world-events' or text.startswith('/world-events '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /world-events [件数1～100]')
                    else:
                        print(json.dumps(world_incidents.status(
                            int(parts[1]) if len(parts)==2 else 30),ensure_ascii=False,indent=2))
                    continue
                if text in ('/world-events-on','/world-events-off'):
                    enabled=text.endswith('-on')
                    print('ゲーム内の条件連動イベントを'+('有効化' if enabled else '停止')+'します。')
                    print('イベントは観測と警告のみで、設備破壊や資金移動は行いません。')
                    if input('設定を変更しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(world_incidents.set_enabled(enabled),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text=='/world-event-history' or text.startswith('/world-event-history '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /world-event-history [件数1～100]')
                    else:
                        print(json.dumps(world_incidents.history(
                            int(parts[1]) if len(parts)==2 else 30),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/world-event-ack '):
                    parts=text.split()
                    if len(parts)!=3:
                        print('使い方: /world-event-ack イベント種別 対象ID')
                    else:
                        print('内容を確認済みにします。設備修理・事故対応などの実行ではありません。')
                        if input('確認済みとして記録しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(world_incidents.acknowledge(parts[1],parts[2]),
                                             ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text=='/staff-demand' or text.startswith('/staff-demand '):
                    parts=text.split()
                    if len(parts)>3:
                        print('使い方: /staff-demand [予測日数1～30] [部門ID]')
                    else:
                        horizon=int(parts[1]) if len(parts)>=2 else 7
                        scope=parts[2] if len(parts)==3 else None
                        print(json.dumps(staff_demand.analyze(horizon,scope),ensure_ascii=False,indent=2))
                    continue
                if text=='/staff-hiring-proposals' or text.startswith('/staff-hiring-proposals '):
                    parts=text.split()
                    if len(parts)>3:
                        print('使い方: /staff-hiring-proposals [予測日数1～30] [部門ID]')
                    else:
                        horizon=int(parts[1]) if len(parts)>=2 else 7
                        scope=parts[2] if len(parts)==3 else None
                        print(json.dumps(staff_demand.analyze(horizon,scope)['proposals'],
                                         ensure_ascii=False,indent=2))
                    continue
                if text=='/staff-demand-history' or text.startswith('/staff-demand-history '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /staff-demand-history [件数1～100]')
                    else:
                        print(json.dumps(staff_demand.proposal_history(
                            int(parts[1]) if len(parts)==2 else 30),ensure_ascii=False,indent=2))
                    continue
                if text=='/staff-demand-record' or text.startswith('/staff-demand-record '):
                    parts=text.split()
                    if len(parts)>3:
                        print('使い方: /staff-demand-record [予測日数1～30] [部門ID]')
                    else:
                        horizon=int(parts[1]) if len(parts)>=2 else 7
                        scope=parts[2] if len(parts)==3 else None
                        print('人員不足の改善提案のみ履歴に保存します。採用・異動・予算承認は行いません。')
                        if input('提案を記録しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(staff_demand.record_proposal(horizon,scope),
                                             ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text=='/staff-optimizer':
                    print(json.dumps(staff_optimizer.status(),ensure_ascii=False,indent=2))
                    continue
                if text in ('/staff-optimizer-on','/staff-optimizer-off'):
                    enable=text.endswith('-on')
                    print('社内文書業務の優先順位・担当最適化を'+('有効化' if enable else '停止')+'します。')
                    if input('設定を変更しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(staff_optimizer.set_enabled(enable),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text.startswith('/staff-opt-preview '):
                    parts=text.split()
                    if len(parts)!=2:
                        print('使い方: /staff-opt-preview 部門ID')
                    else:
                        print(json.dumps(staff_optimizer.preview(parts[1]),ensure_ascii=False,indent=2))
                    continue
                if text=='/staff-opt-history' or text.startswith('/staff-opt-history '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /staff-opt-history [件数1～100]')
                    else:
                        print(json.dumps(staff_optimizer.history(
                            int(parts[1]) if len(parts)==2 else 30),ensure_ascii=False,indent=2))
                    continue
                if text=='/staff-handoff':
                    print(json.dumps(staff_handoff.status(),ensure_ascii=False,indent=2))
                    continue
                if text in ('/staff-handoff-on','/staff-handoff-off'):
                    enable=text.endswith('-on')
                    print('内部文書業務の自動代行・元担当者への復帰を'+('有効化' if enable else '停止')+'します。')
                    if input('設定を変更しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(staff_handoff.set_enabled(enable),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text.startswith('/staff-priority '):
                    parts=text.split()
                    if len(parts)!=3:
                        print('使い方: /staff-priority 部門ID 1～5（5が最優先）')
                    else:
                        print(json.dumps(staff_handoff.set_priority(parts[1],int(parts[2])),ensure_ascii=False,indent=2))
                    continue
                if text=='/staff-handoffs' or text.startswith('/staff-handoffs '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /staff-handoffs [件数1～100]')
                    else:
                        print(json.dumps(staff_handoff.history(int(parts[1]) if len(parts)==2 else 30),
                                         ensure_ascii=False,indent=2))
                    continue
                if text=='/staff-wellbeing':
                    print(json.dumps(staff_wellbeing.status(),ensure_ascii=False,indent=2))
                    continue
                if text=='/staff-wellbeing-on' or text=='/staff-wellbeing-off':
                    enable=text.endswith('-on')
                    print('ゲーム内の週末・休暇・疲労管理を'+('有効化' if enable else '停止')+'します。')
                    if input('設定を変更しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(staff_wellbeing.set_enabled(enable),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text.startswith('/staff-leave-cancel '):
                    parts=text.split()
                    if len(parts)!=3:
                        print('使い方: /staff-leave-cancel 職員ID 開始日YYYY-MM-DD')
                    else:
                        print('将来の休暇予定を取り消します。')
                        if input('取り消しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(staff_wellbeing.cancel_leave(parts[1],parts[2]),ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text.startswith('/staff-leave '):
                    parts=text.split()
                    if len(parts)!=4:
                        print('使い方: /staff-leave 職員ID 開始日YYYY-MM-DD 終了日YYYY-MM-DD')
                    else:
                        print('職員のゲーム内休暇を指定します（最大30日）。')
                        if input('休暇を登録しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                            print(json.dumps(staff_wellbeing.request_leave(parts[1],parts[2],parts[3]),ensure_ascii=False,indent=2))
                        else:
                            print('取消。')
                    continue
                if text.startswith('/staff-attendance '):
                    parts=text.split()
                    if len(parts) not in (2,3):
                        print('使い方: /staff-attendance 職員ID [件数1～100]')
                    else:
                        print(json.dumps(staff_wellbeing.attendance_history(parts[1],int(parts[2]) if len(parts)==3 else 30),ensure_ascii=False,indent=2))
                    continue
                if text=='/staff-capacity':
                    print(json.dumps(capacity_report(gateway),ensure_ascii=False,indent=2))
                    continue
                if text=='/project-staff' or text.startswith('/project-staff '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /project-staff [プロジェクトID]')
                    else:
                        print(json.dumps(project_report(gateway,parts[1] if len(parts)==2 else None),ensure_ascii=False,indent=2))
                    continue
                if text=='/staff-roster' or text.startswith('/staff-roster '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /staff-roster [部門ID]')
                    else:
                        print(json.dumps(staff_operations.roster(parts[1] if len(parts)==2 else None),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/staff-enroll '):
                    parts=text.split()
                    if len(parts)!=5:
                        print('使い方: /staff-enroll 職員ID 部門ID analysis|administration|technical|operations 能力値1～5')
                        continue
                    print('実在する雇用済み職員を内部業務に配属します。能力値はゲーム設定です。給与の増減はありません。')
                    if input('この職員の部門所属と能力値を登録しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(staff_operations.enroll(parts[1],parts[2],parts[3],int(parts[4])),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text.startswith('/staff-release '):
                    parts=text.split()
                    if len(parts)!=2:
                        print('使い方: /staff-release 職員ID')
                        continue
                    print('現在の内部業務登録を解除します（解雇ではありません）。')
                    if input('解除しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(staff_operations.release(parts[1]),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text.startswith('/staff-task-cancel '):
                    parts=text.split()
                    if len(parts)!=3:
                        print('使い方: /staff-task-cancel 計画ID step-番号')
                        continue
                    print('進行中の内部文書作業を中止します。費用や外部業務には作用しません。')
                    if input('作業を中止しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(staff_operations.cancel_task(parts[1],parts[2]),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text=='/staff-reports':
                    print(json.dumps(staff_operations.completed_reports(),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/staff-report-ack '):
                    parts=text.split()
                    if len(parts)!=3:
                        print('使い方: /staff-report-ack 計画ID step-番号')
                    else:
                        print(json.dumps(staff_operations.acknowledge(parts[1],parts[2]),ensure_ascii=False,indent=2))
                    continue
                if text=='/staff-tasks' or text.startswith('/staff-tasks '):
                    parts=text.split()
                    if len(parts)>3:
                        print('使い方: /staff-tasks [部門ID] [件数1～100]')
                    else:
                        print(json.dumps(staff_operations.tasks(parts[1] if len(parts)>=2 else None,int(parts[2]) if len(parts)==3 else 30),ensure_ascii=False,indent=2))
                    continue
                if text=='/desk-work' or text.startswith('/desk-work '):
                    parts=text.split()
                    if len(parts)>3:
                        print('使い方: /desk-work [部門ID] [件数1～100]')
                    else:
                        scope=parts[1] if len(parts)>=2 else None
                        limit=int(parts[2]) if len(parts)==3 else 30
                        print(json.dumps(desk_work.list(scope,limit),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/desk-ack '):
                    parts=text.split()
                    if len(parts)!=3:
                        print('使い方: /desk-ack 計画ID step-番号')
                    else:
                        print(json.dumps(desk_work.acknowledge(parts[1],parts[2]),ensure_ascii=False,indent=2))
                    continue
                if text=='/org-schedule-status':
                    print(json.dumps(organization_scheduler.status(),ensure_ascii=False,indent=2))
                    continue
                if text=='/org-schedule-on' or text=='/org-schedule-off':
                    enable=text.endswith('-on')
                    print('組織の日次観測・週次報告だけを'+('有効化' if enable else '無効化')+'します。支出・人員異動・AI生成はありません。')
                    if input('この設定を変更しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(organization_scheduler.set_enabled(enable),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text=='/org-cycle-tick':
                    print(json.dumps(organization_scheduler.tick(),ensure_ascii=False,indent=2))
                    continue
                if text=='/org-inbox' or text.startswith('/org-inbox '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /org-inbox [1～100]')
                    else:
                        print(json.dumps(organization_scheduler.inbox(int(parts[1]) if len(parts)==2 else 30),ensure_ascii=False,indent=2))
                    continue
                if text=='/org-cycle-history' or text.startswith('/org-cycle-history '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /org-cycle-history [1～100]')
                    else:
                        print(json.dumps(organization_scheduler.history(int(parts[1]) if len(parts)==2 else 20),ensure_ascii=False,indent=2))
                    continue
                if text=='/budget-requests' or text.startswith('/budget-requests '):
                    parts=text.split()
                    if len(parts)>3:
                        print('使い方: /budget-requests [部門ID] [件数1～100]')
                    else:
                        scope=parts[1] if len(parts)>=2 else None
                        limit=int(parts[2]) if len(parts)==3 else 20
                        print(json.dumps(budget_requests.list(scope,limit),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/budget-preview '):
                    parts=text.split()
                    if len(parts)!=2:
                        print('使い方: /budget-preview 部門ID')
                    else:
                        print(json.dumps(budget_requests.preview(parts[1]),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/budget-submit '):
                    parts=text.split()
                    if len(parts)!=2:
                        print('使い方: /budget-submit 部門ID')
                        continue
                    draft=budget_requests.preview(parts[1])
                    print(json.dumps(draft,ensure_ascii=False,indent=2))
                    print('これは予算要求の提出記録のみです。引当・購入・支出は行いません。')
                    if input('この予算要求を提出しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(budget_requests.submit(draft),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text.startswith('/budget-decision '):
                    parts=text.split(maxsplit=3)
                    if len(parts)<3:
                        print('使い方: /budget-decision 要求ID approve|reject [理由]')
                        continue
                    request_id,decision=parts[1:3]
                    print('承認は予算審査の記録のみです。資金は引き当てず、支出も実行しません。')
                    if input('この判断を記録しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(budget_requests.decide(request_id,decision,parts[3] if len(parts)==4 else ''),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text=='/dept-requests' or text.startswith('/dept-requests '):
                    parts=text.split()
                    if len(parts)>3:
                        print('使い方: /dept-requests [部門ID] [件数1～100]')
                    else:
                        scope=parts[1] if len(parts)>=2 else None
                        limit=int(parts[2]) if len(parts)==3 else 20
                        print(json.dumps(department_requests.list(scope,limit),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dept-request-preview '):
                    parts=text.split()
                    if len(parts)!=4:
                        print('使い方: /dept-request-preview 依頼元部門ID 依頼先部門ID step-番号')
                    else:
                        print(json.dumps(department_requests.preview(parts[1],parts[2],parts[3]),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dept-request-send '):
                    parts=text.split()
                    if len(parts)!=4:
                        print('使い方: /dept-request-send 依頼元部門ID 依頼先部門ID step-番号')
                        continue
                    draft=department_requests.preview(parts[1],parts[2],parts[3])
                    print(json.dumps(draft,ensure_ascii=False,indent=2))
                    print('部門間の情報共有・協議依頼の記録です。資材調達・予算支出・業務実行は発生しません。')
                    if input('この依頼を記録しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(department_requests.send(draft),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text.startswith('/dept-request-respond '):
                    parts=text.split()
                    if len(parts)!=3:
                        print('使い方: /dept-request-respond 依頼ID accept または decline')
                        continue
                    details=next((r for r in department_requests.list(limit=100) if r['request_id']==parts[1]),None)
                    if details:
                        print(json.dumps(details,ensure_ascii=False,indent=2))
                    print('回答は協議・情報提供への応諾または辞退の記録のみで、業務実行ではありません。')
                    if input('この回答を記録しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(department_requests.respond(parts[1],parts[2]),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text.startswith('/dept-staff '):
                    parts=text.split()
                    if len(parts)!=2:
                        print('使い方: /dept-staff 部門ID')
                    else:
                        print(json.dumps(work_allocation.options(parts[1]),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dept-work-history '):
                    parts=text.split()
                    if len(parts) not in (2,3):
                        print('使い方: /dept-work-history 部門ID [件数1～100]')
                    else:
                        limit=int(parts[2]) if len(parts)==3 else 20
                        print(json.dumps(work_allocation.history(parts[1],limit),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dept-work-propose '):
                    parts=text.split()
                    if len(parts)!=4:
                        print('使い方: /dept-work-propose 部門ID step-番号 職員ID')
                        continue
                    preview=work_allocation.preview(parts[1],parts[2],parts[3])
                    print(json.dumps({k:v for k,v in preview.items() if k!='signature'},ensure_ascii=False,indent=2))
                    print('これは担当の提案記録のみです。実際の配属・勤務・予算・業務実行はありません。')
                    if input('この検討案を記録しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(work_allocation.record(preview),ensure_ascii=False,indent=2))
                    else:
                        print('取消。')
                    continue
                if text.startswith('/dept-plan-options '):
                    parts=text.split()
                    if len(parts)!=2:
                        print('使い方: /dept-plan-options 部門ID')
                    else:
                        print(json.dumps(department_plans.options(parts[1]),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dept-plan-current '):
                    parts=text.split()
                    if len(parts)!=2:
                        print('使い方: /dept-plan-current 部門ID')
                    else:
                        print(json.dumps(department_plans.current(parts[1]),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dept-plan-history '):
                    parts=text.split()
                    if len(parts) not in (2,3):
                        print('使い方: /dept-plan-history 部門ID [件数1～100]')
                    else:
                        rows=department_plans.history(parts[1],int(parts[2]) if len(parts)==3 else 20)
                        print(json.dumps([{k:v for k,v in row.items() if k!='signature'} for row in rows],ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/dept-plan-review '):
                    parts=text.split()
                    if len(parts)!=2:
                        print('使い方: /dept-plan-review 部門ID')
                        continue
                    scope=parts[1]
                    scan=department_plans.options(scope)
                    if not scan['options']:
                        print('現在、担当部門の計画候補はありません。')
                        continue
                    if not isinstance(parser,ResilientParser):
                        print('計画生成にはGemini接続が必要です。')
                        continue
                    if input('部門責任者に計画を求めますか？（最大1回の生成、業務実行なし） (yes/はい)> ').strip().lower() in ('yes','はい'):
                        try:
                            print(json.dumps(department_plans.propose(parser,scope),ensure_ascii=False,indent=2))
                        except GeminiError as exc:
                            print('部門計画を取得できません: '+str(exc))
                    continue
                if text=='/org-goals' or text.startswith('/org-goals '):
                    parts=text.split()
                    if len(parts)>2:
                        print('使い方: /org-goals [ingen または部門ID]')
                    else:
                        result=organization_goals.list() if len(parts)==1 else organization_goals.view(parts[1])
                        print(json.dumps(result,ensure_ascii=False,indent=2))
                    continue
                if text=='/org-goal-review' or text.startswith('/org-goal-review '):
                    parts=text.split()
                    if len(parts)!=2:
                        print('使い方: /org-goal-review ingen または部門ID（評価記録のみ）')
                    else:
                        print(json.dumps(organization_goals.review(parts[1]),ensure_ascii=False,indent=2))
                    continue
                if text=='/org-goal-history' or text.startswith('/org-goal-history '):
                    parts=text.split()
                    if len(parts) not in (2,3):
                        print('使い方: /org-goal-history ingen または部門ID [件数1～100]')
                    else:
                        result=organization_goals.history(parts[1],int(parts[2]) if len(parts)==3 else 20)
                        print(json.dumps(result,ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/goals '):
                    print(json.dumps(goals.view(text.split(maxsplit=1)[1]),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/goal-review '):
                    print(json.dumps(goals.review(text.split(maxsplit=1)[1]),ensure_ascii=False,indent=2))
                    continue
                if text=='/activities':
                    print(json.dumps(activities.tick(),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/activity-ack '):
                    task_id=text.split(maxsplit=1)[1].strip()
                    if input('報告を確認済みにしますか？（業務実行なし） (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(activities.acknowledge(task_id),ensure_ascii=False,indent=2))
                    continue
                if text=='/autonomy':
                    print(json.dumps(autonomy.scan(),ensure_ascii=False,indent=2))
                    continue
                if text=='/autonomy-history':
                    print(json.dumps(autonomy.history(),ensure_ascii=False,indent=2))
                    continue
                if text=='/duties':
                    print(json.dumps(duties.scan(),ensure_ascii=False,indent=2))
                    continue
                if text=='/duty-review':
                    if not isinstance(parser,ResilientParser):
                        print('業務提案の評価にはGemini接続が必要です。')
                        continue
                    scan=duties.scan()
                    if not scan['options']:
                        print('現在、対応可能な研究部門の提案候補はありません。')
                        continue
                    print('研究部門の提案候補: '+str(len(scan['options']))+'件。通常1回のAPI呼び出し。')
                    if input('責任者に判断を求めますか？ (yes/はい)> ').strip().lower() not in ('yes','はい'):
                        continue
                    try:
                        result=duties.propose(parser)
                        print(json.dumps(result,ensure_ascii=False,indent=2))
                        if result['status']=='approval_required':
                            if input('業務提案を実行しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                                print(json.dumps(duties.approve(result['proposal_id']),ensure_ascii=False,indent=2))
                                observation=autonomy.scan()
                                activities.tick()
                                personal.tick()
                                cycles.tick()
                                if observation['changed']:
                                    print('自律観測を更新しました。 /autonomy-history で確認。')
                            else:
                                duties.reject()
                                print('取消。業務は実行されていません。')
                    except GeminiError as exc:
                        print('業務提案を取得できません: '+str(exc))
                    continue
                if text.startswith('/meeting '):
                    parts=text.split(maxsplit=2)
                    if len(parts)!=3:
                        print('使い方: /meeting wu,hammond 議題')
                        continue
                    if not isinstance(parser,ResilientParser):
                        print('会議にはGemini接続が必要です。')
                        continue
                    speakers=parts[1].split(',')
                    prepare(gateway,speakers,parts[2])
                    print('独立意見の収集：'+str(len(speakers))+'名（通常1名につき1回のAPI呼び出し）')
                    last_meeting=None
                    if input('会議を開始しますか？ (yes/はい)> ').strip().lower() not in ('yes','はい'):
                        print('取消。')
                        continue
                    try:
                        last_meeting=meeting(gateway,parser,speakers,parts[2])
                        print(json.dumps({k:v for k,v in last_meeting.items() if k!='fingerprint'},ensure_ascii=False,indent=2))
                    except GeminiError as exc:
                        print('会議を完了できません: '+str(exc))
                    continue
                if text.startswith('/meeting-next '):
                    if last_meeting is None:
                        print('先に会議を開催してください。')
                        continue
                    if not isinstance(parser,ResilientParser):
                        print('会議にはGemini接続が必要です。')
                        continue
                    shared=text.split(maxsplit=1)[1]
                    print('全参加者への共有内容: '+shared)
                    if input('共有して次のラウンドを開始しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        try:
                            last_meeting=followup(gateway,parser,last_meeting,shared)
                            print(json.dumps({k:v for k,v in last_meeting.items() if k!='fingerprint'},ensure_ascii=False,indent=2))
                        except GeminiError as exc:
                            print('追加ラウンドを完了できません: '+str(exc))
                    continue
                if text.startswith('/negotiation-history '):
                    speaker=text.split(maxsplit=1)[1]
                    print(json.dumps(negotiation.history(speaker),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/accept-counter '):
                    speaker=text.split(maxsplit=1)[1]
                    request=negotiation.counter_preview(speaker)
                    print(json.dumps({k:v for k,v in request.items() if k!='fingerprint'},ensure_ascii=False,indent=2))
                    if input('候補者の対案を承認して正式雇用しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(negotiation.approve_counter(request),ensure_ascii=False,indent=2))
                    else:
                        print('取消。雇用されていません。')
                    continue
                if text.startswith('/offer '):
                    negotiation.cancel()
                    parts=text.split()
                    if len(parts)!=5:
                        print('使い方: /offer 人物ID 年収USD 契約一時金USD staffまたは部門ID')
                        continue
                    if not isinstance(parser,ResilientParser):
                        print('交渉にはGemini接続が必要です。')
                        continue
                    salary,signing=int(parts[2])*100,int(parts[3])*100
                    request,_=offer(gateway,parts[1],salary,signing,parts[4])
                    print(json.dumps({k:v for k,v in request.items() if k!='fingerprint'},ensure_ascii=False,indent=2))
                    if input('採用条件を提示しますか？ (yes/はい)> ').strip().lower() not in ('yes','はい'):
                        continue
                    try:
                        result=negotiation.propose(parser,parts[1],salary,signing,parts[4])
                        print(json.dumps(result,ensure_ascii=False,indent=2))
                        if result['decision']=='counter':
                            print('対案を承認する場合: /accept-counter '+parts[1])
                        if result['decision']=='accept':
                            if input('正式に雇用しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                                print(json.dumps(negotiation.approve(),ensure_ascii=False,indent=2))
                            else:
                                negotiation.cancel()
                                print('取消。雇用されていません。')
                    except GeminiError as exc:
                        negotiation.cancel()
                        print('交渉を完了できません: '+str(exc))
                    continue
                if text.startswith('/minutes '):
                    parts=text.split(maxsplit=2)
                    if len(parts)!=3 or last_meeting is None:
                        print('会議を完了してから /minutes 組織ID 要約 を入力してください。')
                        continue
                    print('公開先: '+parts[1]+' / 共有内容: '+parts[2])
                    if input('この要約を組織記憶に公開しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(record_minutes(gateway,last_meeting,parts[1],parts[2]),ensure_ascii=False))
                        last_meeting=None
                    else:
                        print('取消。')
                    continue
                if text.startswith('/org-note '):
                    parts=text.split(maxsplit=2)
                    if len(parts)!=3:
                        print('使い方: /org-note ingen または部門ID 記録内容')
                        continue
                    request=propose_note(gateway,parts[1],parts[2])
                    print(json.dumps({k:request[k] for k in ('scope','body')},ensure_ascii=False,indent=2))
                    if input('組織記録として登録しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(approve_note(gateway,request),ensure_ascii=False,indent=2))
                    else:
                        print('取消。状態変更なし。')
                    continue
                if text.startswith('/org-recall '):
                    parts=text.split(maxsplit=2)
                    print(json.dumps(recall_notes(gateway,parts[1],parts[2] if len(parts)==3 else ''),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/relationship '):
                    parts=text.split()
                    if len(parts)!=3:
                        print('使い方: /relationship 評価する人物ID 対象人物ID')
                        continue
                    print(json.dumps(inspect_relationship(gateway,parts[1],parts[2]),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/relate '):
                    parts=text.split()
                    if len(parts)!=4:
                        print('使い方: /relate 評価する人物ID 対象人物ID 行動')
                        print(json.dumps(LABELS,ensure_ascii=False))
                        continue
                    request=relationship_proposal(gateway,parts[1],parts[2],parts[3])
                    print(json.dumps({k:v for k,v in request.items() if k!='fingerprint'},ensure_ascii=False,indent=2))
                    if input('関係変化を記録しますか？ (yes/はい)> ').strip().lower() in ('yes','はい'):
                        print(json.dumps(approve_relationship(gateway,request),ensure_ascii=False,indent=2))
                        personal.tick()
                        cycles.tick()
                    else:
                        print('取消。状態変更なし。')
                    continue
                if text.startswith('/permissions '):
                    speaker=text.split(maxsplit=1)[1]
                    print(json.dumps(speaker_context(gateway,speaker),ensure_ascii=False,indent=2))
                    continue
                if text.startswith('/interview '):
                    parts=text.split(maxsplit=2)
                    if len(parts)!=3:
                        print('使い方: /interview 人物ID 質問')
                        continue
                    if not isinstance(parser,ResilientParser):
                        print('面談にはGemini接続が必要です。')
                        continue
                    try:
                        reply=interview(gateway,parser,parts[1],parts[2])
                        print('仮面談（正式な接触・契約ではありません）')
                        print('AI: '+parser.last_model)
                        print(reply['speaker']+'：'+reply['reply'])
                    except GeminiError as exc:
                        print('面談を利用できません: '+str(exc))
                    continue
                if text.startswith('/talk '):
                    parts=text.split(maxsplit=2)
                    if len(parts)!=3:
                        print('使い方: /talk advisor 質問')
                        continue
                    if not isinstance(parser,ResilientParser):
                        print('会話にはGemini接続が必要です。')
                        continue
                    started=time.monotonic()
                    try:
                        profile={} if args.profile_dialogue else None
                        reply=converse(gateway,parser,parts[1],parts[2],memory,profile)
                        print('AI: '+parser.last_model)
                        print(reply['speaker']+'：'+reply['reply'])
                        print(f'応答処理時間: {time.monotonic()-started:.2f}秒')
                        if profile is not None:
                            print('処理内訳(ms): '+json.dumps(profile))
                    except GeminiError as exc:
                        print('会話を利用できません: '+str(exc))
                    continue
                if len(text) > 2000:
                    raise ValueError('Instruction too long')
                started = time.monotonic()
                try:
                    if text in ('研究の進捗と会社の財務状況を報告してください。','研究と財務状況を確認','財務状況を確認'):
                        raw = OfflineParser().parse(text,gateway.context())
                        print('ローカル定型報告')
                    else:
                        raw = parser.parse(text, gateway.context())
                    if isinstance(parser, ResilientParser) and text not in ('研究の進捗と会社の財務状況を報告してください。','研究と財務状況を確認','財務状況を確認'):
                        print('AI: '+parser.last_model)
                except Exception as exc:
                    print('AI接続失敗。限定的なオフライン操作に切替: '+(str(exc) if isinstance(exc,GeminiError) else type(exc).__name__))
                    raw = OfflineParser().parse(text, gateway.context())
                result = gateway.propose(raw)
                print(render(result,args.json))
                print(f'応答処理時間: {time.monotonic()-started:.2f}秒')
                if result['status'] == 'approval_required':
                    token = result['token']
                    while True:
                        answer = input('実行を承認しますか？ (yes/no/はい/いいえ)> ').strip().lower()
                        if answer in ('yes','はい','no','いいえ','取消','exit'):
                            break
                        print('yes / no / はい / いいえ を入力してください。')
                    if answer in ('yes','はい'):
                        before_event=store.connection.execute('SELECT COALESCE(MAX(id),0) FROM events WHERE world_id=?',(gateway.m.world_id,)).fetchone()[0]
                        executed=gateway.approve(token)
                        print(json.dumps(executed, ensure_ascii=False, indent=2))
                        if executed['action']=='advance':
                            for row in store.connection.execute("SELECT game_date,payload_json FROM events WHERE world_id=? AND id>? AND event_type='activity_transition' ORDER BY id",(gateway.m.world_id,before_event)):
                                p=json.loads(row['payload_json'])
                                print('活動通知: '+row['game_date']+' '+p['task_id']+' '+p['to'])
                        if executed['action']=='advance':
                            for row in store.connection.execute("SELECT game_date,payload_json FROM events WHERE world_id=? AND id>? AND event_type='personal_activity_transition' ORDER BY id",(gateway.m.world_id,before_event)):
                                p=json.loads(row['payload_json'])
                                print('個人活動通知: '+row['game_date']+' '+p['person_id']+' '+p['to'])
                        if executed['action']=='advance':
                            for row in store.connection.execute("SELECT game_date,payload_json FROM events WHERE world_id=? AND id>? AND event_type='personal_cycle_changed' ORDER BY id",(gateway.m.world_id,before_event)):
                                p=json.loads(row['payload_json'])
                                if p['state']=='planning_required':
                                    print('再計画通知: '+row['game_date']+' '+p['person_id']+' /replan-requests')
                        if executed['action'] in ('advance','start','buy_stock','appoint'):
                            observation=autonomy.scan()
                            activities.tick()
                            personal.tick()
                            cycles.tick()
                            if observation['changed']:
                                print('自律観測を更新しました。 /autonomy-history で確認。')
                            scan=duties.scan()
                            if scan['options']:
                                print('研究部門からの業務候補: '+str(len(scan['options']))+'件。 /duties で確認、/duty-review で責任者の判断を取得。')
                    else:
                        gateway.reject(token)
                        print('取消。状態変更なし。')
            except (ValueError, KeyError, TypeError) as exc:
                print('拒否: '+str(exc))
            except (EOFError, KeyboardInterrupt):
                break
    finally:
        store.close()

if __name__ == '__main__':
    main()
