"""Persistent per-world, per-speaker dialogue records. Never authoritative game facts."""
import json
import re
import unicodedata

def terms(text):
    normalized=unicodedata.normalize('NFKC',text).casefold()
    words=re.findall(r'[a-z0-9]+|[一-龯ぁ-んァ-ヶー]+',normalized)
    result=set()
    for word in words:
        if word.isascii():
            if len(word)>1: result.add(word)
        else:
            result.update(word[i:i+2] for i in range(len(word)-1))
    return result

def classify(question):
    if any(x in question for x in ('覚えて','記憶して','忘れない','約束','方針','計画名')):
        return 'policy_or_commitment',3
    if any(x in question for x in ('研究','財務','資金','施設','採用','契約','在庫')):
        return 'business',2
    return 'conversation',1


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
            columns={r[1] for r in self.conn.execute('PRAGMA table_info(dialogue_memory)')}
            if 'category' not in columns:
                self.conn.execute("ALTER TABLE dialogue_memory ADD COLUMN category TEXT NOT NULL DEFAULT 'conversation'")
            if 'importance' not in columns:
                self.conn.execute('ALTER TABLE dialogue_memory ADD COLUMN importance INTEGER NOT NULL DEFAULT 1')
            self.conn.execute("CREATE INDEX IF NOT EXISTS dialogue_scope ON dialogue_memory(world_id,speaker_id,id)")
    def append(self,world_id,speaker,game_date,question,reply,model=None):
        if not 1<=len(question.strip())<=2000 or not 1<=len(reply.strip())<=1000:
            raise ValueError('Invalid memory length')
        world=self.store.get_world(world_id)
        if not world or world['current_date']!=game_date:
            raise ValueError('World date changed')
        if speaker!='advisor' and not any(e['entity_id']==speaker and e['entity_type']=='person' for e in self.store.get_entities(world_id)):
            raise ValueError('Unknown speaker')
        category,importance=classify(question)
        with self.conn:
            self.conn.execute('INSERT INTO dialogue_memory(world_id,speaker_id,game_date,question,reply,model,category,importance) VALUES(?,?,?,?,?,?,?,?)',
                              (world_id,speaker,game_date,question,reply,model,category,importance))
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

    def search(self,world_id,speaker,query,limit=4,max_bytes=4000,exclude_recent=6):
        if type(limit) is not int or not 1<=limit<=20 or type(max_bytes) is not int or not 2<=max_bytes<=12000 or type(exclude_recent) is not int or not 0<=exclude_recent<=20:
            raise ValueError('Invalid search limits')
        q=terms(query)
        if not q: return []
        # Bounded scan, scoped before ranking; older records remain stored.
        rows=self.conn.execute('SELECT id,game_date,question,reply,category,importance FROM dialogue_memory WHERE world_id=? AND speaker_id=? ORDER BY id DESC LIMIT 2000 OFFSET ?',(world_id,speaker,exclude_recent))
        ranked=[]
        for row in rows:
            overlap=len(q & terms(row['question']+' '+row['reply']))
            if overlap:
                ranked.append((overlap,row['importance'],row['id'],dict(row)))
        ranked.sort(key=lambda x:x[:3],reverse=True)
        result=[]
        for _,_,_,item in ranked:
            item.pop('id')
            if len(json.dumps(result+[item],ensure_ascii=False).encode('utf-8'))<=max_bytes:
                result.append(item)
            if len(result)>=limit: break
        return result
