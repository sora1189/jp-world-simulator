"""Phase 08-08: authorized dinosaur feed inventory and quarantine care.

Concrete game-accounting effects (paid feed stocks and actual feed issue) use
existing executive cash ledger. Dietary allowances are provisional game design,
not verified biological needs. Feeding does not automatically change animal
health. No paddock release: enclosure inspection and power plans cannot prove
safe containment.
"""
from datetime import date
from .dinosaur_lifecycle import DinosaurLifecycle
from .reproduction import visible
from .dino_research import DinoResearch
from .park_operations import SITE_IDS

# Provisional diet categories, not real dietary prescriptions.
DIETS={
    'tyrannosaurus':'meat','velociraptor':'meat',
    'dilophosaurus':'meat','baryonyx':'fish',
    'metriacanthosaurus':'meat','proceratosaurus':'meat',
    'herrerasaurus':'meat','segisaurus':'meat',
    'brachiosaurus':'plants','triceratops':'plants',
    'gallimimus':'plants','parasaurolophus':'plants',
    'stegosaurus':'plants',
}
FEED_TYPES=('meat','plants','fish')
MAX_UNITS=100000


class DinosaurCare:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    def _exists(self,table):
        return bool(self.m.conn.execute("""SELECT 1 FROM sqlite_master
            WHERE type='table' AND name=?""",(table,)).fetchone())

    def _tables(self):
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS dinosaur_feed_stocks(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            site_id TEXT NOT NULL,
            feed_type TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity>=0),
            PRIMARY KEY(world_id,site_id,feed_type)
        )""")
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS dinosaur_feed_log(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
            dinosaur_id TEXT NOT NULL,
            site_id TEXT NOT NULL,
            feed_type TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            caretaker_id TEXT NOT NULL,
            game_date TEXT NOT NULL,
            evidence TEXT NOT NULL
        )""")

    @staticmethod
    def _quantity(units):
        if type(units) is not int or not 1<=units<=MAX_UNITS:
            raise ValueError('数量は1～100000の整数で指定してください。')

    @staticmethod
    def _feed_type(feed_type):
        if type(feed_type) is not str or feed_type not in FEED_TYPES:
            raise ValueError('餌の種類が不正です。')

    @staticmethod
    def _site(site_id):
        if type(site_id) is not str or site_id not in SITE_IDS:
            raise ValueError('島はnublarまたはsornaを指定してください。')

    @staticmethod
    def _animal(entities,dinosaur_id):
        DinosaurLifecycle._id(dinosaur_id,'恐竜ID')
        animal=entities.get(dinosaur_id)
        if not animal or not visible(animal) or animal['entity_type']!='dinosaur':
            raise ValueError('恐竜個体が登録されていません。')
        if animal['state'].get('alive') is not True:
            raise ValueError('死亡した個体には給餌・移動できません。')
        return animal

    def _stocks(self,site_id=None):
        if not self._exists('dinosaur_feed_stocks'):
            return []
        if site_id is None:
            query="""SELECT * FROM dinosaur_feed_stocks WHERE world_id=?
                     ORDER BY site_id,feed_type"""
            params=(self.m.world_id,)
        else:
            query="""SELECT * FROM dinosaur_feed_stocks
                WHERE world_id=? AND site_id=? ORDER BY feed_type"""
            params=(self.m.world_id,site_id)
        return [dict(r) for r in self.m.conn.execute(query,params)]

    def purchase(self,site_id,feed_type,units,unit_price_cents,reference):
        """Approved, explicitly priced acquisition from the existing cash ledger."""
        self._site(site_id)
        self._feed_type(feed_type)
        self._quantity(units)
        self.m.positive(unit_price_cents,'unit price')
        if type(reference) is not str or not reference.strip() or len(reference)>80:
            raise ValueError('重複しない購入伝票番号が必要です。')
        with self.m.transaction():
            day=self.g.context()['date']
            _,entities=self.m.snapshot()
            if entities[site_id]['state'].get('land_rights') not in ('owned','leased'):
                raise ValueError('土地使用権の確認されていない島へは購入できません。')
            current=next((r for r in self._stocks(site_id)
                          if r['feed_type']==feed_type),None)
            quantity=(current['quantity'] if current else 0)+units
            self.m.post(day,entities['ingen'],-units*unit_price_cents,
                        'animal_feed_purchase',reference,site_id=site_id,
                        resource=feed_type,quantity=units,
                        unit_price_cents=unit_price_cents)
            self._tables()
            self.m.conn.execute("""INSERT INTO dinosaur_feed_stocks(
                world_id,site_id,feed_type,quantity) VALUES(?,?,?,?)
                ON CONFLICT(world_id,site_id,feed_type)
                DO UPDATE SET quantity=excluded.quantity""",
                (self.m.world_id,site_id,feed_type,quantity))
            return {'site_id':site_id,'feed_type':feed_type,'quantity':quantity,
                    'spent_cents':units*unit_price_cents,'action_executed':True}

    def feed(self,dinosaur_id,feed_type,units,caretaker_id,evidence):
        DinosaurLifecycle._id(dinosaur_id,'恐竜ID')
        self._feed_type(feed_type)
        self._quantity(units)
        DinosaurLifecycle._id(caretaker_id,'担当者ID')
        evidence=DinosaurLifecycle._evidence(evidence)
        with self.m.transaction():
            day=self.g.context()['date']
            _,entities=self.m.snapshot()
            dinosaur=self._animal(entities,dinosaur_id)
            DinoResearch._scientist(entities,caretaker_id)
            species_id=dinosaur['definition'].get('species_id')
            if DIETS.get(species_id)!=feed_type:
                raise ValueError('この種の暫定食性に対応する餌ではありません。')
            site=dinosaur['state'].get('site_id')
            if site not in SITE_IDS:
                raise ValueError('所在地が不明です。')
            current=next((r for r in self._stocks(site)
                          if r['feed_type']==feed_type),None)
            if not current or current['quantity']<units:
                raise ValueError('島の餌在庫が不足しています。')
            # Never create a feeding event from stock that was not paid for.
            self.m.conn.execute("""UPDATE dinosaur_feed_stocks
                SET quantity=quantity-? WHERE world_id=? AND site_id=?
                AND feed_type=? AND quantity>=?""",
                (units,self.m.world_id,site,feed_type,units))
            self._tables()
            self.m.conn.execute("""INSERT INTO dinosaur_feed_log(
                world_id,dinosaur_id,site_id,feed_type,quantity,
                caretaker_id,game_date,evidence) VALUES(?,?,?,?,?,?,?,?)""",
                (self.m.world_id,dinosaur_id,site,feed_type,units,
                 caretaker_id,day,evidence))
            self.m.event(day,'dinosaur_feeding_recorded',{
                'dinosaur_id':dinosaur_id,'site_id':site,'feed_type':feed_type,
                'units':units,'caretaker_id':caretaker_id,'evidence':evidence,
                'stock_consumed':True,'health_changed':False,
                'action_executed':True,'api_calls':0})
            return {'status':'recorded','dinosaur_id':dinosaur_id,
                    'feed_type':feed_type,'units_consumed':units,
                    'health_changed':False,'action_executed':True}

    def relocate_quarantine(self,dinosaur_id,facility_id,caretaker_id,evidence):
        """Only an operating laboratory on the same island; never a paddock."""
        DinosaurLifecycle._id(dinosaur_id,'恐竜ID')
        DinosaurLifecycle._id(facility_id,'収容施設ID')
        DinosaurLifecycle._id(caretaker_id,'担当者ID')
        evidence=DinosaurLifecycle._evidence(evidence)
        with self.m.transaction():
            day=self.g.context()['date']
            _,entities=self.m.snapshot()
            dinosaur=self._animal(entities,dinosaur_id)
            DinoResearch._scientist(entities,caretaker_id)
            facility=entities.get(facility_id)
            if (not facility or facility['entity_type']!='facility'
                or facility['definition'].get('park_role')!='lab'
                or facility['definition'].get('location_id')!=
                   dinosaur['state'].get('site_id')
                or facility['state'].get('status')!='active'):
                raise ValueError('同じ島の稼働中の研究室にのみ隔離移動できます。')
            if dinosaur['state'].get('housing')!='lab_quarantine':
                raise ValueError('現在の隔離状態が不正です。')
            if dinosaur['state'].get('location_id')==facility_id:
                return {'status':'unchanged','dinosaur_id':dinosaur_id,
                        'action_executed':False}
            previous=dinosaur['state']['location_id']
            dinosaur['state']['location_id']=facility_id
            self.m.save(dinosaur)
            self.m.event(day,'dinosaur_quarantine_relocated',{
                'dinosaur_id':dinosaur_id,'previous_facility_id':previous,
                'facility_id':facility_id,'caretaker_id':caretaker_id,
                'evidence':evidence,'enclosure_release':False,
                'action_executed':True,'api_calls':0})
            return {'status':'relocated','dinosaur_id':dinosaur_id,
                    'facility_id':facility_id,'housing':'lab_quarantine',
                    'enclosure_release':False,'action_executed':True}

    def status(self,site_id=None):
        day=self.g.context()['date']
        if site_id is not None:
            self._site(site_id)
        _,entities=self.m.snapshot()
        animals=sorted(
            (e for e in entities.values()
             if e['entity_type']=='dinosaur' and visible(e) and
             (site_id is None or e['state'].get('site_id')==site_id)),
            key=lambda e:e['entity_id'])
        feed_events=[]
        if self._exists('dinosaur_feed_log'):
            sql="""SELECT * FROM dinosaur_feed_log WHERE world_id=?
                   ORDER BY entry_id"""
            feed_events=[dict(r) for r in self.m.conn.execute(
                sql,(self.m.world_id,))]
            if site_id is not None:
                feed_events=[r for r in feed_events if r['site_id']==site_id]
        last={}
        for r in feed_events:
            last[r['dinosaur_id']]=r
        care=[]
        for a in animals:
            entry=last.get(a['entity_id'])
            age=(date.fromisoformat(day)-date.fromisoformat(
                 entry['game_date'])).days if entry else None
            care.append({'dinosaur_id':a['entity_id'],
                'species_id':a['definition'].get('species_id'),
                'alive':a['state'].get('alive'),
                'site_id':a['state'].get('site_id'),
                'facility_id':a['state'].get('location_id'),
                'housing':a['state'].get('housing'),
                'expected_feed_category':DIETS.get(
                    a['definition'].get('species_id')),
                'last_feed_date':entry['game_date'] if entry else None,
                'days_since_feed':age,
                'feed_recorded':entry is not None,
                'enclosure_release_authorized':a['state'].get('enclosure_placement_authorized') is True,
                'welfare_verified':False})
        return {'date':day,'site_id':site_id,'stock':self._stocks(site_id),
                'animals':care,'feeding_records':len(feed_events),
                'feeding_requirement_verified':False,
                'automatic_disease_or_starvation':False,
                'automatic_enclosure_release':False,
                'action_executed':False,'read_only':True,'api_calls':0}
