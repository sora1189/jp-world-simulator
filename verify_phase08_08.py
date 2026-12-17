"""Phase 08-08: dinosaur food inventory, care and quarantine + full regression."""
import sys
import unittest
from pathlib import Path

EXPECTED_MINIMUM=689


def main():
    suite=unittest.defaultTestLoader.discover(
        str(Path(__file__).resolve().parent/'tests'))
    n=suite.countTestCases()
    print('[START] Phase 08-08: paid feeding inventory + individual care + quarantine + full offline regression',flush=True)
    print('[INFO] Temporary/in-memory worlds only; no production saves or Gemini API',flush=True)
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(suite)
    if result.wasSuccessful() and n>=EXPECTED_MINIMUM:
        print(f'[PASS] Phase 08-08 acceptance: {n} tests passed.',flush=True)
        return 0
    print(f'[FAIL] Phase 08-08: total={n}, expected>={EXPECTED_MINIMUM}, '
          f'failures={len(result.failures)}, errors={len(result.errors)}',flush=True)
    return 1


if __name__=='__main__':
    raise SystemExit(main())
