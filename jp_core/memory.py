"""Persistent per-world, per-speaker dialogue records. Never authoritative game facts."""
import json

class MemoryStore:
    def __init__(self,store):
        self.store=store
        self.conn=store.connection
        with self.conn:
            self.conn.execute("""CREATE TABLE IF NOT EXISTS dialogue_memory(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
                speaker_id TEXT NOT NULL,
                game_date TEXT NOT NULL,
                question TEXT NOT NULL,
                reply TEXT NOT NULL,
                model TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            self.conn.execute("CREATE INDEX IF NOT EXISTS dialogue_scope ON dialogue_memory(world_id,speaker_id,id)")
    def append(self,world_id,speaker,game_date,question,reply,model=None):
        if not 1<=len(question.strip())<=2000 or not 1<=len(reply.strip())<=1000:
            raise ValueError('Invalid memory length')
        world=self.store.get_world(world_id)
        if not world or world['current_date']!=game_date:
            raise ValueError('World date changed')
        if speaker!='advisor' and not any(e['entity_id']==speaker and e['entity_type']=='person' for e in self.store.get_entities(world_id)):
            raise ValueError('Unknown speaker')
        with self.conn:
            self.conn.execute('INSERT INTO dialogue_memory(world_id,speaker_id,game_date,question,reply,model) VALUES(?,?,?,?,?,?)',
                              (world_id,speaker,game_date,question,reply,model))
    def recent(self,world_id,speaker,limit=6,max_bytes=6000):
        if type(limit) is not int or not 1<=limit<=20 or type(max_bytes) is not int or not 1<=max_bytes<=12000:
            raise ValueError('Invalid memory limits')
        rows=self.conn.execute('SELECT game_date,question,reply FROM dialogue_memory WHERE world_id=? AND speaker_id=? ORDER BY id DESC LIMIT ?',(world_id,speaker,limit))
        result=[]
        for row in rows:
            item=dict(row)
            proposed=[item]+result
            if len(json.dumps(proposed,ensure_ascii=False).encode('utf-8'))>max_bytes:
                break
            result=proposed
        return result
