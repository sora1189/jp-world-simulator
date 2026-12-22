"""Phase 07-13 complete offline acceptance: 423 previous + 29 new."""
import sys
import unittest
from pathlib import Path

EXPECTED_MINIMUM=452


def main():
    suite=unittest.defaultTestLoader.discover(
        str(Path(__file__).resolve().parent/'tests'))
    n=suite.countTestCases()
    print('[START] Phase 07-13: causal chains + divergent history + full regression',
          flush=True)
    print('[INFO] In-memory/temporary worlds only; no production saves or AI calls',
          flush=True)
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(suite)
    if result.wasSuccessful() and n>=EXPECTED_MINIMUM:
        print(f'[PASS] Phase 07-13 acceptance: {n} tests passed.',flush=True)
        return 0
    print(f'[FAIL] Phase 07-13: total={n}, expected>={EXPECTED_MINIMUM}, '
          f'failures={len(result.failures)}, errors={len(result.errors)}',flush=True)
    return 1


if __name__=='__main__':
    raise SystemExit(main())
