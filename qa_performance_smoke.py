"""Optional Phase 11-03 local, isolated, repeatable performance smoke report.

No real save path is accepted. Creates a disposable 1985 SQLite database and
prints per-operation latency samples in JSON. Does not define public SLAs.
"""
import argparse
import json
import math
import statistics
import tempfile
import time
from pathlib import Path

from jp_core.commands import CommandGateway
from jp_core.scenario import create_scenario
from jp_core.ui_dashboard import overview
from jp_core.ui_contacts import directory
from jp_core.ui_saves import catalog
from jp_core.ui_nublar_map import nublar_reference_map
from jp_core.release_diagnostics import inspect_release_world
from jp_core.ui_backups import create_backup
from jp_core.world import WorldStore


def _summary(samples):
    values=sorted(samples)
    if not values:
        return {}
    return {'iterations':len(values),
            'min_ms':round(values[0],2),
            'median_ms':round(statistics.median(values),2),
            'p95_ms':round(values[min(len(values)-1,
                            math.ceil(len(values)*.95)-1)],2),
            'max_ms':round(values[-1],2)}


def main():
    parser=argparse.ArgumentParser(
        description='Temporary-world-only JP operational latency smoke')
    parser.add_argument('--iterations',type=int,default=30)
    args=parser.parse_args()
    if not 5<=args.iterations<=200:
        parser.error('--iterations must be 5..200')
    with tempfile.TemporaryDirectory(prefix='jp-latency-smoke-') as workspace:
        store=WorldStore(Path(workspace)/'demo.db')
        try:
            wid=create_scenario(store,'Phase 11-03 throwaway performance world')
            gateway=CommandGateway(store,wid)
            calls={
                'overview':lambda:overview(gateway),
                'contact_directory':lambda:directory(gateway),
                'save_catalog':lambda:catalog(gateway),
                'reference_map':lambda:nublar_reference_map(gateway),
                'read_only_diagnostics':lambda:inspect_release_world(gateway),
            }
            times={name:[] for name in calls}
            before=store.connection.total_changes
            for _ in range(args.iterations):
                for name,fn in calls.items():
                    start=time.perf_counter()
                    value=fn()
                    times[name].append((time.perf_counter()-start)*1000)
                    if value is None:
                        raise RuntimeError(name+' returned no result')
            if store.connection.total_changes!=before:
                raise RuntimeError('Read-only benchmark unexpectedly modified DB')
            start=time.perf_counter()
            backup=create_backup(gateway)
            backup_ms=round((time.perf_counter()-start)*1000,2)
            result={
                'status':'ok',
                'description':'disposable SQLite file, no external API',
                'iterations':args.iterations,
                'operation_latency_ms':{name:_summary(s) for name,s in times.items()},
                'one_full_backup_ms':backup_ms,
                'backup_status':backup['status'],
                'read_only_operations_changed_world':False,
                'absolute_performance_target_defined':False,
                'public_release_ready':False,
                'files_deleted_at_exit':True,
            }
            print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
        finally:
            store.close()


if __name__=='__main__':
    main()
