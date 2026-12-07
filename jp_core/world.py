"""World-state store for the new JP simulator (v0.0.1). No AI dependency."""
import json
import sqlite3
from datetime import date
from pathlib import Path
from uuid import uuid4

SCHEMA_VERSION = 1

class WorldStore:
    def __init__(self, path='world.db'):
        self.path = str(path)
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute('PRAGMA foreign_keys=ON')
        self.connection.executescript('''
        CREATE TABLE IF NOT EXISTS worlds (
            world_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            current_date TEXT NOT NULL,
            schema_version INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS entities (
            world_id TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            name TEXT NOT NULL,
            definition_json TEXT NOT NULL DEFAULT '{}',
            state_json TEXT NOT NULL DEFAULT '{}',
            provenance TEXT NOT NULL DEFAULT 'game-original',
            certainty TEXT NOT NULL DEFAULT 'provisional',
            PRIMARY KEY (world_id, entity_id),
            FOREIGN KEY (world_id) REFERENCES worlds(world_id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            world_id TEXT NOT NULL,
            game_date TEXT NOT NULL,
            event_type TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            FOREIGN KEY (world_id) REFERENCES worlds(world_id) ON DELETE CASCADE
        );
        ''')
        self.connection.commit()

    def create_world(self, name, start_date='1985-01-01'):
        date.fromisoformat(start_date)
        world_id = str(uuid4())
        with self.connection:
            self.connection.execute('INSERT INTO worlds(world_id,name,current_date,schema_version) VALUES(?,?,?,?)',
                                    (world_id, name, start_date, SCHEMA_VERSION))
        return world_id

    def add_entity(self, world_id, entity_id, entity_type, name, *, definition=None, state=None,
                   provenance='game-original', certainty='provisional'):
        if not self.get_world(world_id):
            raise ValueError('Unknown world')
        valid_types = {'organization','person','dinosaur','facility','research','resource','location','technology','species','paddock'}
        if entity_type not in valid_types:
            raise ValueError(f'Unknown entity type: {entity_type}')
        with self.connection:
            self.connection.execute('''INSERT INTO entities
              (world_id,entity_id,entity_type,name,definition_json,state_json,provenance,certainty)
              VALUES(?,?,?,?,?,?,?,?)''',
              (world_id,entity_id,entity_type,name,json.dumps(definition or {},ensure_ascii=False),
               json.dumps(state or {},ensure_ascii=False),provenance,certainty))

    def get_world(self, world_id):
        row = self.connection.execute('SELECT * FROM worlds WHERE world_id=?',(world_id,)).fetchone()
        return dict(row) if row else None

    def get_entities(self, world_id, entity_type=None):
        if entity_type:
            rows=self.connection.execute('SELECT * FROM entities WHERE world_id=? AND entity_type=? ORDER BY entity_id',(world_id,entity_type))
        else:
            rows=self.connection.execute('SELECT * FROM entities WHERE world_id=? ORDER BY entity_id',(world_id,))
        result=[]
        for row in rows:
            obj=dict(row)
            obj['definition']=json.loads(obj.pop('definition_json'))
            obj['state']=json.loads(obj.pop('state_json'))
            result.append(obj)
        return result

    def record_event(self, world_id, event_type, payload):
        w=self.get_world(world_id)
        if not w:
            raise ValueError('Unknown world')
        with self.connection:
            self.connection.execute('INSERT INTO events(world_id,game_date,event_type,payload_json) VALUES(?,?,?,?)',
                                    (world_id,w['current_date'],event_type,json.dumps(payload,ensure_ascii=False)))

    def get_events(self, world_id):
        rows=self.connection.execute('SELECT game_date,event_type,payload_json FROM events WHERE world_id=? ORDER BY id',(world_id,))
        return [{'game_date':r['game_date'],'event_type':r['event_type'],'payload':json.loads(r['payload_json'])} for r in rows]

    def close(self):
        self.connection.close()
