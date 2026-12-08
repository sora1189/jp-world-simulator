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

def normalized(text):
    return unicodedata.normalize('NFKC',text).casefold().strip()

def signature(item):
    return (item['game_date'],normalized(item['question']),normalized(item['reply']))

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
            if 'invalidated' not in columns:
                self.conn.execute('ALTER TABLE dialogue_memory ADD COLUMN invalidated INTEGER NOT NULL DEFAULT 0')
            if 'correction' not in columns:
                self.conn.execute('ALTER TABLE dialogue_memory ADD COLUMN correction TEXT')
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
        rows=self.conn.execute('SELECT id,game_date,question,reply FROM dialogue_memory WHERE world_id=? AND speaker_id=? AND invalidated=0 AND game_date<=(SELECT w.current_date FROM worlds AS w WHERE w.world_id=dialogue_memory.world_id) ORDER BY id DESC LIMIT ?',(world_id,speaker,limit))
        result=[]
        seen=set()
        for row in rows:
            item=dict(row)
            key=signature(item)
            if key in seen: continue
            seen.add(key)
            proposed=[item]+result
            if len(json.dumps(proposed,ensure_ascii=False).encode('utf-8'))>max_bytes:
                break
            result=proposed
        return result

    def search(self,world_id,speaker,query,limit=4,max_bytes=4000,exclude_recent=6):
        if type(limit) is not int or not 1<=limit<=20 or type(max_bytes) is not int or not 2<=max_bytes<=12000 or type(exclude_recent) is not int or not 0<=exclude_recent<=20:
            raise ValueError('Invalid search limits')
        q=terms(query)
        if not q or len(query)>2000: return []
        phrase=normalized(query)
        # Bounded scan, scoped before ranking; older records remain stored.
        rows=self.conn.execute('SELECT id,game_date,question,reply,category,importance FROM dialogue_memory WHERE world_id=? AND speaker_id=? AND invalidated=0 AND game_date<=(SELECT w.current_date FROM worlds AS w WHERE w.world_id=dialogue_memory.world_id) ORDER BY id DESC LIMIT 2000 OFFSET ?',(world_id,speaker,exclude_recent))
        ranked=[]
        for row in rows:
            text=normalized(row['question']+' '+row['reply'])
            exact=phrase in text
            overlap=len(q & terms(text))
            if exact or (overlap>=max(1,(len(q)+1)//2)):
                ranked.append((exact,overlap,row['importance'],row['id'],dict(row)))
        ranked.sort(key=lambda x:x[:4],reverse=True)
        result=[]
        seen=set()
        for _,_,_,_,item in ranked:
            key=signature(item)
            if key in seen: continue
            seen.add(key)
            if len(json.dumps(result+[item],ensure_ascii=False).encode('utf-8'))<=max_bytes:
                result.append(item)
            if len(result)>=limit: break
        return result

    def invalidate(self,world_id,speaker,memory_id,reason):
        if type(memory_id) is not int or memory_id<1 or not 1<=len(reason.strip())<=500:
            raise ValueError('Invalid memory correction')
        with self.conn:
            cur=self.conn.execute('UPDATE dialogue_memory SET invalidated=1,correction=? WHERE world_id=? AND speaker_id=? AND id=? AND invalidated=0',
                                  (reason,world_id,speaker,memory_id))
            if cur.rowcount!=1: raise ValueError('対象の有効な記憶がありません。')
    def audit(self,world_id,speaker,limit=20):
        if type(limit) is not int or not 1<=limit<=50: raise ValueError('Invalid audit limit')
        return [dict(r) for r in self.conn.execute('SELECT id,game_date,question,reply,invalidated,correction FROM dialogue_memory WHERE world_id=? AND speaker_id=? ORDER BY id DESC LIMIT ?',(world_id,speaker,limit))]
    def context_records(self,world_id,speaker,query):
        recent=self.recent(world_id,speaker)
        older=self.search(world_id,speaker,query,exclude_recent=0,limit=10,max_bytes=12000)
        seen={signature(r) for r in recent}
        selected=[]
        for item in older:
            if signature(item) in seen: continue
            if len(json.dumps(selected+[item],ensure_ascii=False).encode())<=4000:
                selected.append(item)
            if len(selected)>=4: break
        return recent,selected
