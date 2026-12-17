"""08-09 read-only welfare review + full 707-case offline regression."""
import sys
import unittest
from pathlib import Path

EXPECTED_MINIMUM=707


def main():
    suite=unittest.defaultTestLoader.discover(
        str(Path(__file__).resolve().parent/'tests'))
    count=suite.countTestCases()
    print('[START] Phase 08-09: dinosaur welfare record screening + full offline regression',flush=True)
    print('[INFO] Temporary/in-memory SQLite only; no production save, Gemini API or automatic health actions',flush=True)
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(suite)
    if result.wasSuccessful() and count>=EXPECTED_MINIMUM:
        print(f'[PASS] Phase 08-09 acceptance: {count} tests passed.',flush=True)
        return 0
    print(f'[FAIL] Phase 08-09: total={count}, expected>={EXPECTED_MINIMUM}, '
          f'failures={len(result.failures)}, errors={len(result.errors)}',flush=True)
    return 1


if __name__=='__main__':
    raise SystemExit(main())
