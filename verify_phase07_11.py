"""07-11 full offline acceptance runner.

All tests use in-memory or temporary SQLite test worlds; no user save,
Gemini request, hiring, appointment or purchasing action is performed.
"""
import sys
import unittest
from pathlib import Path

EXPECTED_MINIMUM=395


def main():
    suite=unittest.TestLoader().discover(str(Path(__file__).resolve().parent/'tests'))
    total=suite.countTestCases()
    print('[START] Phase 07-11: staffing demand + proposals + full offline regression',flush=True)
    print('[INFO] Temporary/in-memory test worlds only; no gameplay save or Gemini requests',flush=True)
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(suite)
    if result.wasSuccessful() and total>=EXPECTED_MINIMUM:
        print(f'[PASS] Phase 07-11 acceptance: {total} tests passed.',flush=True)
        return 0
    print(f'[FAIL] Phase 07-11: discovered {total} (expected >= {EXPECTED_MINIMUM}), '
          f'failures={len(result.failures)}, errors={len(result.errors)}',flush=True)
    return 1


if __name__=='__main__':
    raise SystemExit(main())
