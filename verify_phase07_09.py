"""Phase 07-09 complete regression: delegation, restoration and priorities.

All regression test worlds use memory/temporary SQLite; no gameplay save
or Gemini request is made by this runner.
"""
import sys
import unittest
from pathlib import Path

EXPECTED_MINIMUM=358


def main():
    suite=unittest.TestLoader().discover(str(Path(__file__).resolve().parent/'tests'))
    total=suite.countTestCases()
    print('[START] Phase 07-09: staff task handoff + full offline regression',flush=True)
    print('[INFO] Test worlds are temporary; no existing save or Gemini calls',flush=True)
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(suite)
    if result.wasSuccessful() and total>=EXPECTED_MINIMUM:
        print(f'[PASS] Phase 07-09 acceptance: {total} tests passed.',flush=True)
        return 0
    print(f'[FAIL] Phase 07-09: found {total} (expected >= {EXPECTED_MINIMUM}), '
          f'failures={len(result.failures)}, errors={len(result.errors)}',flush=True)
    return 1


if __name__=='__main__':
    raise SystemExit(main())
