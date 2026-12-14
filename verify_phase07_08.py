"""Phase 07-08 one-command complete offline regression.

Fresh in-memory and temporary test worlds only; never connects to the
user's gameplay save or Gemini.
"""
import sys
import unittest
from pathlib import Path

MIN_TESTS=340


def main():
    tests=unittest.TestLoader().discover(str(Path(__file__).resolve().parent/'tests'))
    n=tests.countTestCases()
    print('[START] Phase 07-08: full offline regression + opt-in staff wellbeing',flush=True)
    print('[INFO] In-memory/temporary test saves only; no Gemini requests',flush=True)
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(tests)
    if result.wasSuccessful() and n>=MIN_TESTS:
        print(f'[PASS] Phase 07-08 acceptance: {n} tests passed.',flush=True)
        return 0
    print(f'[FAIL] Phase 07-08: {n} discovered, {len(result.errors)} errors, '
          f'{len(result.failures)} failures; expected >= {MIN_TESTS}.',flush=True)
    return 1


if __name__=='__main__':
    raise SystemExit(main())
