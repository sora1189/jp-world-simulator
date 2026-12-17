"""One-command Phase 07-05 full offline acceptance run."""
import sys
import unittest
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    suite = unittest.TestLoader().discover(str(root / 'tests'))
    count = suite.countTestCases()
    print('[START] Complete offline regression and bounded autonomous desk work', flush=True)
    print('[INFO] Temporary/memory-only test worlds; no Gemini calls or gameplay-save writes', flush=True)
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=1).run(suite)
    if result.wasSuccessful() and count >= 283:
        print(f'[PASS] Phase 07-05 acceptance: {count} tests passed.', flush=True)
        return 0
    print(f'[FAIL] Expected at least 283 passing tests; discovered {count}.', flush=True)
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
