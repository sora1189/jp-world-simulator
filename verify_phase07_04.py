"""One-command acceptance for the current Phase 07-04 milestone.

The complete test suite uses disposable worlds in :memory: or temporary files.
Never connects to Gemini or writes to gameplay save databases.
"""
import sys
import unittest
from pathlib import Path

EXPECTED_MINIMUM = 275


def main():
    root = Path(__file__).resolve().parent
    suite = unittest.TestLoader().discover(str(root / 'tests'))
    count = suite.countTestCases()
    print('[START] Full offline regression + 07-04 scheduler integration', flush=True)
    print('[INFO] Disposable test worlds; no Gemini, no gameplay-save modifications', flush=True)
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=1).run(suite)
    if result.wasSuccessful() and count >= EXPECTED_MINIMUM:
        print(f'[PASS] Phase 07-04 acceptance: {count} tests passed.', flush=True)
        return 0
    if count < EXPECTED_MINIMUM:
        print(f'[FAIL] Expected at least {EXPECTED_MINIMUM} tests, discovered {count}.', flush=True)
    else:
        print('[FAIL] Phase 07-04 regression did not pass.', flush=True)
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
