"""08-05 embryo batch planning + complete offline regression (615)."""
import sys
import unittest
from pathlib import Path

EXPECTED_MINIMUM=615


def main():
    suite=unittest.defaultTestLoader.discover(
        str(Path(__file__).resolve().parent/'tests'))
    count=suite.countTestCases()
    print('[START] Phase 08-05: embryo batch plans, approvals and complete offline regression',flush=True)
    print('[INFO] In-memory/temporary SQLite only; no production saves, Gemini API, physical embryos or animals',flush=True)
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(suite)
    if result.wasSuccessful() and count>=EXPECTED_MINIMUM:
        print(f'[PASS] Phase 08-05 acceptance: {count} tests passed.',flush=True)
        return 0
    print(f'[FAIL] Phase 08-05: total={count}, expected>={EXPECTED_MINIMUM}, '
          f'failures={len(result.failures)}, errors={len(result.errors)}',flush=True)
    return 1


if __name__=='__main__':
    raise SystemExit(main())
