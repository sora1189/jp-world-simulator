"""Phase 03 executive operations. External agreements are recorded, not simulated."""
from .simulation import Simulation


class Management(Simulation):
    def post(self, day, company, delta, category, reference, **details):
        if not isinstance(reference, str) or not reference.strip():
            raise ValueError('Nonempty transaction reference required')
        if any(e['event_type'] == 'cash_transaction' and e['payload']['reference'] == reference
               for e in self.store.get_events(self.world_id)):
            raise ValueError('Transaction reference already used')
        before = company['state']['cash_cents']
        if before + delta < 0:
            raise ValueError('Insufficient funds')
        company['state']['cash_cents'] = before + delta
        self.save(company)
        self.event(day, 'cash_transaction', dict(reference=reference, category=category,
                   delta_cents=delta, before_cents=before, cash_cents=before+delta, **details))
        return company['state']['cash_cents']

    def receipt(self, cents, reference, category):
        self.positive(cents, 'amount')
        if category not in ('sales', 'equity'):
            raise ValueError('Use sales or equity')
        with self.transaction():
            w, es = self.snapshot()
            return self.post(w['current_date'], es['ingen'], cents, category, reference)

    def buy_stock(self, resource, quantity, unit_price_cents, reference):
        self.positive(quantity, 'quantity')
        self.positive(unit_price_cents, 'unit price')
        if resource not in ('lab_supplies', 'building_materials'):
            raise ValueError('Unknown resource')
        with self.transaction():
            w, es = self.snapshot()
            company = es['ingen']
            inventory = company['state'].setdefault('inventory', {})
            inventory[resource] = inventory.get(resource, 0) + quantity
            self.post(w['current_date'], company, -quantity*unit_price_cents, 'stock_purchase',
                      reference, resource=resource, quantity=quantity, unit_price_cents=unit_price_cents)
            return dict(inventory)

    def hire(self, person_id, signing_cost_cents, reference):
        self.nonnegative(signing_cost_cents, 'signing cost')
        with self.transaction():
            w, es = self.snapshot()
            p = es.get(person_id)
            if not p or p['entity_type'] != 'person' or person_id == 'player':
                raise ValueError('Unknown candidate')
            if p['state'].get('alive') is False or p['state'].get('employment') == 'active':
                raise ValueError('Candidate is unavailable')
            if p['state'].get('organization_id') not in (None, 'ingen'):
                raise ValueError('Candidate belongs to another organization')
            company = es['ingen']
            company['state']['staff_count'] += 1
            self.post(w['current_date'], company, -signing_cost_cents, 'hire', reference, person_id=person_id)
            p['state'].update(employment='active', organization_id='ingen', alive=True)
            self.save(p)
            self.event(w['current_date'], 'person_hired', {'person_id':person_id, 'agreement_ref':reference})
            return company['state']['staff_count']

    def appoint(self, person_id, department_id):
        with self.transaction():
            w, es = self.snapshot()
            p, dept = es.get(person_id), es.get(department_id)
            if (not p or p['entity_type'] != 'person' or person_id == 'player'
                or p['state'].get('employment') != 'active' or p['state'].get('organization_id') != 'ingen'
                or p['state'].get('alive') is not True):
                raise ValueError('Active InGen employee required')
            if not dept or dept['entity_type'] != 'organization' or dept['definition'].get('parent_id') != 'ingen':
                raise ValueError('Unknown InGen department')
            if dept['state'].get('status') not in ('active', 'preparing'):
                raise ValueError('Department not established')
            if any(e['entity_id'] != department_id and e['entity_type'] == 'organization'
                   and e['state'].get('head_id') == person_id for e in es.values()):
                raise ValueError('Employee already heads another department')
            dept['state'].update(head_id=person_id, status='active')
            self.save(dept)
            self.event(w['current_date'], 'department_head_appointed', {'person_id':person_id,'department_id':department_id})
            return dict(dept['state'])

    def record_land_agreement(self, location_id, rights, cents, reference):
        self.positive(cents, 'land cost')
        if rights not in ('owned','leased'):
            raise ValueError('Invalid land rights')
        with self.transaction():
            w, es = self.snapshot()
            loc = es.get(location_id)
            if location_id not in ('nublar','sorna') or not loc or loc['entity_type'] != 'location':
                raise ValueError('Not an eligible island')
            if loc['state'].get('land_rights') in ('owned','leased'):
                raise ValueError('Land rights already recorded')
            self.post(w['current_date'], es['ingen'], -cents, 'land_agreement', reference,
                      location_id=location_id, rights=rights)
            loc['state'].update(land_rights=rights, agreement_ref=reference)
            self.save(loc)
            return dict(loc['state'])

    def ledger(self):
        self.snapshot()
        rows = []
        for e in self.store.get_events(self.world_id):
            p = e['payload']
            if e['event_type'] == 'cash_transaction':
                rows.append(dict(game_date=e['game_date'], **p))
            elif e['event_type'] == 'daily_accounting':
                rows.append(dict(game_date=e['game_date'], category='daily_operations',
                                 delta_cents=-p['total_cents'], before_cents=p['cash_cents']+p['total_cents'], **p))
        return rows
