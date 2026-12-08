"""Synthetic local memory benchmark. No real save or API use."""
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
            with store.connection:
                store.connection.executemany(
                    "INSERT INTO dialogue_memory(world_id,speaker_id,game_date,question,reply,category,importance) VALUES(?,?,?,?,?,?,?)",
                    ((wid,'advisor','1985-01-01',f'研究記録 {i}', '試験用記憶','business',2) for i in range(count)))
            memory.append(wid,'advisor','1985-01-01','ドラゴン計画','試験用名称')
            insert_ms=(time.perf_counter()-start)*1000
            samples=[]
            for _ in range(10):
                start=time.perf_counter()
                found=memory.search(wid,'advisor','ドラゴン計画',exclude_recent=0)
                samples.append((time.perf_counter()-start)*1000)
            assert found and found[0]['question']=='ドラゴン計画'
            print(json.dumps({'synthetic_records':count+1,'insert_ms':round(insert_ms,2),'search_median_ms':round(median(samples),2),'search_max_ms':round(max(samples),2),'scan_limit':2000,'recent_target_found':True,'oldest_target_found':bool(memory.search(wid,'advisor','研究記録 0',exclude_recent=0) and any(x['question']=='研究記録 0' for x in memory.search(wid,'advisor','研究記録 0',exclude_recent=0)))},ensure_ascii=False))
        finally:
            store.close()
if __name__=='__main__':
    main()
