"""Phase 07-12 single-command full offline regression.

All tests use temporary or in-memory world stores; no existing gameplay
saves, Gemini requests or external weather services are used.
"""
import sys
import unittest
from pathlib import Path

EXPECTED_MINIMUM=422


def main():
    tests=unittest.TestLoader().discover(str(Path(__file__).resolve().parent/'tests'))
    count=tests.countTestCases()
    print('[START] Phase 07-12: autonomous causal world incidents + complete offline regression',flush=True)
    print('[INFO] Temporary/in-memory worlds only; no existing save, Gemini or weather API',flush=True)
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(tests)
    if result.wasSuccessful() and count>=EXPECTED_MINIMUM:
        print(f'[PASS] Phase 07-12 acceptance: {count} tests passed.',flush=True)
        return 0
    print(f'[FAIL] Phase 07-12: found {count} (expected >= {EXPECTED_MINIMUM}), '
          f'failures={len(result.failures)}, errors={len(result.errors)}',flush=True)
    return 1


if __name__=='__main__':
    raise SystemExit(main())
