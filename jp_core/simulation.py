"""Phase 03 prototype: deterministic daily simulation, no AI."""
import json
from calendar import monthrange
from datetime import date, timedelta
from contextlib import contextmanager

# Game-balance assumptions, not historical costs. All money in USD cents.
ANNUAL_SALARY = 6_000_000
DAILY_ACTIVE_FACILITY_COST = 100_000
MAX_ADVANCE_DAYS = 3660

class Simulation:
    def __init__(self, store, world_id):
        self.store = store
        self.conn = store.connection
        self.world_id = world_id

    @contextmanager
    def transaction(self):
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.conn.commit()
        except BaseException:
            self.conn.rollback()
            raise

    def snapshot(self):
        world = self.store.get_world(self.world_id)
        if not world:
            raise ValueError("Unknown world")
        entities = {e["entity_id"]: e for e in self.store.get_entities(self.world_id)}
        if "ingen" not in entities:
            raise ValueError("InGen scenario required")
        return world, entities

    def save(self, entity):
        self.conn.execute("UPDATE entities SET state_json=? WHERE world_id=? AND entity_id=?",
            (json.dumps(entity["state"], ensure_ascii=False), self.world_id, entity["entity_id"]))

    def event(self, day, kind, payload):
        self.conn.execute("INSERT INTO events(world_id,game_date,event_type,payload_json) VALUES(?,?,?,?)",
            (self.world_id, day, kind, json.dumps(payload, ensure_ascii=False)))

    @staticmethod
    def positive(value, label):
        if type(value) is not int or value <= 0:
            raise ValueError(label + " must be a positive integer")

    @staticmethod
    def nonnegative(value, label):
        if type(value) is not int or value < 0:
            raise ValueError(label + " must be a nonnegative integer")

    @staticmethod
    def allocated(entities):
        return sum(e["state"].get("assigned_staff", 0) for e in entities.values()
                   if e["entity_type"] in ("research", "facility") and
                   e["state"].get("status") in ("running", "building"))

    def start_project(self, entity_id, days, daily_cost_cents, staff=1, resource_units_per_day=0):
        self.positive(days, "days")
        self.positive(staff, "staff")
        self.nonnegative(daily_cost_cents, "daily cost")
        self.nonnegative(resource_units_per_day, "resource units")
        with self.transaction():
            world, entities = self.snapshot()
            company = entities["ingen"]["state"]
            e = entities.get(entity_id)
            if not e or e["entity_type"] not in ("research", "facility"):
                raise ValueError("Unknown project")
            state = e["state"]
            research = e["entity_type"] == "research"
            if state.get("status") != ("not_started" if research else "not_built"):
                raise ValueError("Project cannot be started in its current state")
            if research:
                tech = entities[e["definition"]["technology_id"]]
                if any(entities[p]["state"]["status"] != "available"
                       for p in tech["definition"].get("prerequisite_ids", [])):
                    raise ValueError("Missing prerequisite technology")
                if not any(x["entity_type"] == "facility" and x["entity_id"] == "lab_initial"
                           and x["state"]["status"] == "active" for x in entities.values()):
                    raise ValueError("Active research lab required")
            else:
                location = entities[e["definition"]["location_id"]]
                if location["state"].get("land_rights") not in ("owned", "leased"):
                    raise ValueError("Land rights not established")
            if self.allocated(entities) + staff > max(0, company["staff_count"] - 1):
                raise ValueError("Not enough unassigned staff (executive excluded)")
            # 07-07: internal work also occupies a real employee seat.
            # Named assignments are optional; legacy anonymous slots remain.
            from .project_staffing import reserve
            if daily_cost_cents > company["cash_cents"]:
                raise ValueError("Insufficient funds for first project day")
            named = reserve(self, entity_id, e["entity_type"], staff, entities,
                            world["current_date"])
            state.update(status="running" if research else "building", duration_days=days,
                         elapsed_days=0, effective_work_units=0,
                         qualified_work_days=0,
                         daily_cost_cents=daily_cost_cents,
                         assigned_staff=staff, progress=0, resource_units_per_day=resource_units_per_day)
            self.save(e)
            self.event(world["current_date"], "project_started",
                       {"entity_id":entity_id, "days":days, "staff":staff,
                        "daily_cost_cents":daily_cost_cents, "resource_units_per_day":resource_units_per_day})
            return dict(state)

    def after_day(self):
        """Optional trusted local extension; called inside the daily transaction."""
        return None

    def advance(self, days):
        self.positive(days, "days")
        if days > MAX_ADVANCE_DAYS:
            raise ValueError("Advance exceeds maximum")
        completed = 0
        stop = None
        for _ in range(days):
            with self.transaction():
                world, entities = self.snapshot()
                current = date.fromisoformat(world["current_date"])
                next_day = (current + timedelta(days=1)).isoformat()
                company = entities["ingen"]
                state = company["state"]
                projects = [e for e in entities.values() if
                    (e["entity_type"] == "research" and e["state"].get("status") == "running")
                    or (e["entity_type"] == "facility" and e["state"].get("status") == "building")]
                # Accrue exact annual salary over twelve months, distributing
                # each month's integer cents over its actual calendar days.
                annual = state["staff_count"] * ANNUAL_SALARY
                for person in entities.values():
                    ps=person["state"]
                    if (person["entity_type"]=="person" and person["entity_id"]!="player"
                        and ps.get("employment")=="active" and ps.get("alive") is True
                        and ps.get("organization_id")=="ingen" and "annual_salary_cents" in ps):
                        salary=ps["annual_salary_cents"]
                        self.positive(salary,"contract salary")
                        annual += salary-ANNUAL_SALARY
                monthly = annual * current.month // 12 - annual * (current.month-1) // 12
                n = monthrange(current.year, current.month)[1]
                payroll = monthly * current.day // n - monthly * (current.day-1) // n
                maintenance = DAILY_ACTIVE_FACILITY_COST * sum(
                    e["entity_type"] == "facility" and e["state"].get("status") == "active"
                    for e in entities.values())
                research_cost = sum(e["state"]["daily_cost_cents"] for e in projects if e["entity_type"] == "research")
                construction_cost = sum(e["state"]["daily_cost_cents"] for e in projects if e["entity_type"] == "facility")
                total = payroll + maintenance + research_cost + construction_cost
                inventory = state.get("inventory", {})
                needs = {"lab_supplies": sum(e["state"].get("resource_units_per_day", 0) for e in projects if e["entity_type"] == "research"),
                         "building_materials": sum(e["state"].get("resource_units_per_day", 0) for e in projects if e["entity_type"] == "facility")}
                shortages = {k: v-inventory.get(k, 0) for k,v in needs.items() if v > inventory.get(k, 0)}
                if shortages:
                    stop = "insufficient_resources"
                    self.event(world["current_date"], "advance_blocked", {"shortages":shortages})
                elif state["cash_cents"] < total:
                    stop = "insufficient_funds"
                    self.event(world["current_date"], "advance_blocked",
                               {"required_cents":total,"available_cents":state["cash_cents"]})
                else:
                    state["cash_cents"] -= total
                    for key, quantity in needs.items():
                        if quantity:
                            inventory[key] -= quantity
                    if inventory:
                        state["inventory"] = inventory
                    self.save(company)
                    # 07-08: attendance is calculated once per successful
                    # game day before project and internal work progress.
                    from .staff_wellbeing import StaffWellbeing
                    from .project_staffing import assignments, active_desk
                    wellbeing = StaffWellbeing(type('WorldGateway', (), {'m':self})())
                    wellbeing.daily_tick(next_day)
                    daily_assignments = assignments(self)
                    care_busy = active_desk(self) | {a['person_id'] for a in daily_assignments}
                    finished = []
                    from .project_staffing import bonus, release
                    for e in projects:
                        p = e["state"]
                        p["elapsed_days"] += 1
                        # Existing projects and anonymous staffing retain the
                        # original exactly-one-work-unit-per-calendar-day rule.
                        named=[a['person_id'] for a in daily_assignments
                               if a['project_id']==e['entity_id']]
                        anonymous=max(0,p.get('assigned_staff',0)-len(named))
                        active_named=(not wellbeing.enabled() or any(
                            wellbeing.status_for(pid,next_day)['can_work'] for pid in named))
                        base_work=(1 if anonymous or active_named else 0)
                        # The skill bonus is earned every third *qualified
                        # workday*, not every third calendar day. Weekends and
                        # leave do not accumulate bonus credit.
                        qualified_today = bool(base_work and bonus(self, e["entity_id"], next_day))
                        qualified_days = p.get("qualified_work_days", 0) + int(qualified_today)
                        p["qualified_work_days"] = qualified_days
                        extra = int(qualified_today and qualified_days % 3 == 0)
                        units = p.get("effective_work_units", p["elapsed_days"]-1) + base_work + extra
                        p["effective_work_units"] = units
                        p["progress"] = min(100, 100*units//p["duration_days"])
                        if extra:
                            self.event(next_day, "project_staff_skill_bonus", {
                                "project_id":e["entity_id"],"extra_units":extra,
                                "effective_work_units":units,
                                "action_executed":False})
                        if units >= p["duration_days"]:
                            p["status"] = "completed" if e["entity_type"] == "research" else "active"
                            p["assigned_staff"] = 0
                            if e["entity_type"] == "research":
                                tech = entities[e["definition"]["technology_id"]]
                                tech["state"]["status"] = "available"
                                self.save(tech)
                            finished.append(e["entity_id"])
                            release(self, e["entity_id"], next_day)
                            self.event(next_day, "project_completed", {"entity_id":e["entity_id"]})
                        self.save(e)
                    self.conn.execute("UPDATE worlds SET current_date=? WHERE world_id=?", (next_day,self.world_id))
                    self.event(next_day,"daily_accounting",{"payroll_cents":payroll,"maintenance_cents":maintenance,
                        "research_cents":research_cost,"construction_cents":construction_cost,
                        "total_cents":total,"cash_cents":state["cash_cents"], "resources_used":needs})
                    from .dinosaur_biology import daily_biology
                    daily_biology(self, next_day)
                    self.after_day()
                    from .autonomous_care import daily_care
                    daily_care(self, next_day, care_busy)
                    from .feed_procurement import daily_procurement
                    daily_procurement(self, next_day, care_busy)
                    from .veterinary import daily_veterinary
                    daily_veterinary(self, next_day, care_busy)
                    from .dinosaur_behavior import daily_behavior
                    daily_behavior(self, next_day)
                    from .ecosystem_interactions import daily_ecosystem
                    daily_ecosystem(self, next_day)
                    from .dinosaur_personality import daily_personality
                    daily_personality(self, next_day)
                    from .dinosaur_social_dynamics import daily_social_dynamics
                    daily_social_dynamics(self, next_day)
                    from .reproduction import daily_reproduction, discover
                    daily_reproduction(self, next_day)
                    discover(self, next_day)
                    from .dinosaur_observations import daily_observations
                    daily_observations(self, next_day)
                    from .dinosaur_care_cases import daily_cases
                    daily_cases(self, next_day)
                    completed += 1
                    if finished:
                        stop = "project_completed"
            if stop:
                break
        return {"requested_days":days,"advanced_days":completed,"stop_reason":stop,
                "current_date":self.store.get_world(self.world_id)["current_date"]}
