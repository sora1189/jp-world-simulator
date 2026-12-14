"""Phase 07-14: one command, complete offline 477-case regression.

Long-running simulations, persistence, two-world consistency, transaction
rollback and audit all use in-memory/temporary SQLite; no gameplay save or
Gemini request is touched.
"""
import sys
import unittest
from pathlib import Path

EXPECTED_MINIMUM=477


def main():
    suite=unittest.defaultTestLoader.discover(
        str(Path(__file__).resolve().parent/'tests'))
    count=suite.countTestCases()
    print('[START] Phase 07-14: long-run autonomous world + world audit + full offline regression',flush=True)
    print('[INFO] Temporary/in-memory worlds only; no existing saves or external AI calls',flush=True)
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(suite)
    if result.wasSuccessful() and count>=EXPECTED_MINIMUM:
        print(f'[PASS] Phase 07-14 acceptance: {count} tests passed.',flush=True)
        return 0
    print(f'[FAIL] Phase 07-14: total={count}, expected>={EXPECTED_MINIMUM}, '
          f'failures={len(result.failures)}, errors={len(result.errors)}',flush=True)
    return 1


if __name__=='__main__':
    raise SystemExit(main())
