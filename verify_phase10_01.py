"""10-01 local save catalog, world switching and complete offline regression + complete offline regression."""
import sys
import unittest
from pathlib import Path

EXPECTED_MINIMUM=1259


def main():
    suite=unittest.defaultTestLoader.discover(
        str(Path(__file__).resolve().parent/'tests'))
    count=suite.countTestCases()
    print('[START] Phase 10-01: local save catalog, world switching and complete offline regression + full offline regression',flush=True)
    print('[INFO] Temporary/in-memory worlds only; no production saves, Gemini API or real-world purchasing',flush=True)
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(suite)
    if result.wasSuccessful() and count>=EXPECTED_MINIMUM:
        print(f'[PASS] Phase 10-01 acceptance: {count} tests passed.',flush=True)
        return 0
    print(f'[FAIL] Phase 10-01: total={count}, expected>={EXPECTED_MINIMUM}, '
          f'failures={len(result.failures)}, errors={len(result.errors)}',flush=True)
    return 1


if __name__=='__main__':
    raise SystemExit(main())
