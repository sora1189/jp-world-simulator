"""Phase 07-10 one-shot full offline regression.

Unittest discovery uses only ephemeral test-world SQLite stores. This does not
open real save files or invoke Gemini, and returns nonzero on any failure.
"""
import sys
import unittest
from pathlib import Path

EXPECTED_MINIMUM=376


def main():
    tests=unittest.TestLoader().discover(str(Path(__file__).resolve().parent/'tests'))
    total=tests.countTestCases()
    print('[START] Phase 07-10: automated staff planning + full offline regression',flush=True)
    print('[INFO] Temporary/in-memory test worlds only; no gameplay save or Gemini calls',flush=True)
    results=unittest.TextTestRunner(stream=sys.stdout,verbosity=1).run(tests)
    if results.wasSuccessful() and total>=EXPECTED_MINIMUM:
        print(f'[PASS] Phase 07-10 acceptance: {total} tests passed.',flush=True)
        return 0
    print(f'[FAIL] Phase 07-10: found {total} (expected >= {EXPECTED_MINIMUM}), '
          f'failures={len(results.failures)}, errors={len(results.errors)}',flush=True)
    return 1


if __name__=='__main__':
    raise SystemExit(main())
