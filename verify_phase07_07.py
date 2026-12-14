"""Single-command Phase 07-07 regression and project-staff capacity acceptance.

No Gemini, network, or real gameplay database access. All project work occurs
inside in-memory or temporary-file test scenarios.
"""
import sys
import unittest
from pathlib import Path

MIN_TESTS = 320


def main():
    suite = unittest.TestLoader().discover(str(Path(__file__).resolve().parent / 'tests'))
    count = suite.countTestCases()
    print('[START] 07-07 project staffing + desk-worker shared capacity acceptance',flush=True)
    print('[INFO] In-memory and temporary test databases only; no live saves or Gemini',flush=True)
    outcome = unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(suite)
    if outcome.wasSuccessful() and count >= MIN_TESTS:
        print(f'[PASS] Phase 07-07 acceptance: {count} tests passed.',flush=True)
        return 0
    print(f'[FAIL] Phase 07-07: {count} found, {len(outcome.failures)} failed, '
          f'{len(outcome.errors)} errors; expected at least {MIN_TESTS} passing.',flush=True)
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
