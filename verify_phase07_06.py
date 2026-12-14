"""Single-command Phase 07-06 acceptance: full offline regression.

Only in-memory/temporary database fixtures are used; no Gemini, network,
or mutation of the player's gameplay database.
"""
import sys
import unittest
from pathlib import Path

EXPECTED_MINIMUM = 303


def main():
    root=Path(__file__).resolve().parent
    suite=unittest.TestLoader().discover(str(root/'tests'))
    total=suite.countTestCases()
    print('[START] Phase 07-06: full offline regression and staffed daily internal work',flush=True)
    print('[INFO] Temporary test worlds only; gameplay save files remain untouched',flush=True)
    outcome=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(suite)
    if total>=EXPECTED_MINIMUM and outcome.wasSuccessful():
        print(f'[PASS] Phase 07-06 acceptance: {total} tests passed.',flush=True)
        return 0
    print(f'[FAIL] Phase 07-06 tests: expected >= {EXPECTED_MINIMUM}, found {total}.',flush=True)
    return 1

if __name__=='__main__':
    raise SystemExit(main())
