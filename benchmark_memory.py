"""Synthetic full-archive local benchmark. No real save or API use."""
import json
import time
from statistics import median
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.memory import MemoryStore

def main():
    for count in (100,1000,10000,100000):
        store=WorldStore(':memory:')
        try:
            wid=create_scenario(store,'benchmark')
            memory=MemoryStore(store)
            start=time.perf_counter()
            memory.append(wid,'advisor','1985-01-01','琥珀の原始標本','最古の試験用名称')
            with store.connection:
                store.connection.executemany(
                    "INSERT INTO dialogue_memory(world_id,speaker_id,game_date,question,reply,category,importance) VALUES(?,?,?,?,?,?,?)",
                    ((wid,'advisor','1985-01-01',f'研究記録 {i}', '試験用記憶','business',2) for i in range(count-1)))
            memory.append(wid,'advisor','1985-01-01','ドラゴン計画','最新の試験用名称')
            insert_ms=(time.perf_counter()-start)*1000
            result={'synthetic_records':count+1,'insert_ms':round(insert_ms,2)}
            for label,query in [('recent','ドラゴン計画'),('oldest','琥珀の原始標本'),('broad','研究記録')]:
                samples=[]
                for _ in range(10 if label!='broad' else 3):
                    start=time.perf_counter()
                    found=memory.search(wid,'advisor',query,exclude_recent=0)
                    samples.append((time.perf_counter()-start)*1000)
                ok=bool(found) and (label=='broad' or found[0]['question']==query)
                assert ok,(label,count)
                result[label+'_found']=ok
                result[label+'_median_ms']=round(median(samples),2)
                result[label+'_max_ms']=round(max(samples),2)
            print(json.dumps(result,ensure_ascii=False))
        finally:
            store.close()
if __name__=='__main__':
    main()
