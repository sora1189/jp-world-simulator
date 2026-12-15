"""Review Phase 11-04 release gates against a disposable, local InGen world.

Never loads production saves or exposes a network listener. A JSON HOLD is an
expected result, so exit 0 means the assessment ran successfully, NOT "ship".
"""
import json
import tempfile
from pathlib import Path

from jp_core.commands import CommandGateway
from jp_core.scenario import create_scenario
from jp_core.world import WorldStore
from jp_core.release_assessment import assess_release


def main():
    with tempfile.TemporaryDirectory(prefix='jp11-04-decision-') as directory:
        store=WorldStore(Path(directory)/'demo.db')
        try:
            wid=create_scenario(store,'11-04 local preview test world')
            result=assess_release(CommandGateway(store,wid))
            print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
            if result['public_release_ready'] or result['public_release_decision']!='HOLD':
                raise RuntimeError('Unsafe public-release assessment')
        finally:
            store.close()


if __name__=='__main__':
    main()
