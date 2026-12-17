"""Phase 08-09: read-only individual welfare attention dashboard.

This is a *screening queue*, not veterinary diagnosis or evidence of hunger.
A provisional seven-day feeding-record review interval is a configurable
game-design assumption; neither nutrients nor species-specific requirements
are inferred. Every row is derived from existing authoritative dinosaur,
facility, and paid-feed data, without writing, notifying, killing, relocating,
or automatically feeding any dinosaur.
"""
from datetime import date
from .dinosaur_care import DinosaurCare, DIETS
from .park_operations import SITE_IDS
from .paddock_operations import PaddockOperations


class DinosaurWelfare:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    @staticmethod
    def _interval(days):
        if type(days) is not int or not 1<=days<=365:
            raise ValueError('確認間隔は1～365ゲーム日の整数です。')

    def review(self,site_id=None,feed_review_days=7):
        if site_id is not None and (type(site_id) is not str or site_id not in SITE_IDS):
            raise ValueError('島はnublarまたはsornaを指定してください。')
        self._interval(feed_review_days)
        today=self.g.context()['date']
        _,entities=self.m.snapshot()
        care=DinosaurCare(self.g).status(site_id)
        stocks={(x['site_id'],x['feed_type']):x['quantity']
                for x in care['stock']}
        paddocks={p['enclosure_id']:p for p in PaddockOperations(self.g).status(site_id)['paddocks']}
        records=[]
        for row in care['animals']:
            dinosaur=entities[row['dinosaur_id']]
            state=dinosaur['state']
            if state.get('alive') is not True:
                continue  # deceased animals remain in the main lifecycle ledger
            issues=[]
            health=state.get('health','unknown')
            if state.get('physical_condition',100)<=30:
                issues.append('physical_condition_critical')
            elif state.get('physical_condition',100)<65:
                issues.append('physical_condition_low')
            if state.get('illness_load',0)>=40:
                issues.append('simulated_illness_load_high')
            if state.get('nutrition',100)<50:
                issues.append('nutrition_low')
            if state.get('hunger',0)>=70:
                issues.append('hunger_high')
            if state.get('stress',0)>=75:
                issues.append('stress_high')
            if health=='critical':
                issues.append('critical_health_record')
            elif health=='needs_care':
                issues.append('needs_care_record')
            elif health=='unknown':
                issues.append('health_unassessed')
            elif health not in ('stable','deceased'):
                issues.append('health_state_unrecognized')
            if not row['feed_recorded']:
                issues.append('no_feeding_record')
            elif row['days_since_feed'] is None or row['days_since_feed']<0:
                issues.append('feeding_date_inconsistent')
            elif row['days_since_feed']>feed_review_days:
                issues.append('feeding_record_overdue')
            category=row['expected_feed_category']
            if category not in DIETS.values():
                issues.append('diet_category_unknown')
            elif stocks.get((row['site_id'],category),0)<=0:
                issues.append('feed_stock_empty')
            facility=entities.get(row['facility_id'])
            if (not facility or facility['entity_type']!='facility'
                or facility['state'].get('status')!='active'
                or facility['definition'].get('location_id')!=row['site_id']):
                issues.append('housing_facility_unavailable')
            if row['housing']=='paddock':
                paddock=paddocks.get(row['facility_id'])
                if (not paddock or paddock['operational_blockers']
                    or row['dinosaur_id'] not in paddock['occupant_ids']
                    or state.get('enclosure_placement_authorized') is not True):
                    issues.append('paddock_conditions_unmet')
            elif row['housing']!='lab_quarantine':
                issues.append('housing_status_unreviewed')
            priority=('urgent_review' if any(x in issues for x in
                ('critical_health_record','housing_facility_unavailable','paddock_conditions_unmet','physical_condition_critical'))
                else 'review' if issues else 'observed_no_flag')
            records.append({'dinosaur_id':row['dinosaur_id'],
                'species_id':row['species_id'],'site_id':row['site_id'],
                'health':health,'housing':row['housing'],
                'feed_type':category,
                'days_since_feed':row['days_since_feed'],
                'stock_units':stocks.get((row['site_id'],category),0)
                    if category in DIETS.values() else None,
                'attention':priority,'flags':issues,
                'biological_needs_verified':False,
                'clinically_diagnosed':False})
        records.sort(key=lambda x:x['dinosaur_id'])
        return {'date':today,'site_id':site_id,
            'feed_record_review_interval_days':feed_review_days,
            'animals':records,
            'living_count_reviewed':len(records),
            'urgent_count':sum(x['attention']=='urgent_review' for x in records),
            'review_count':sum(x['attention']=='review' for x in records),
            'no_flag_count':sum(x['attention']=='observed_no_flag' for x in records),
            'interpretation':'provisional_record_review_not_dietary_or_medical_assessment',
            'auto_feeding':False,'auto_treatment':False,
            'auto_health_change':True,
            'clinical_health_record_automatically_changed':False,'auto_starvation':True,
            'auto_enclosure_release':False,
            'action_executed':False,'read_only':True,'api_calls':0}
