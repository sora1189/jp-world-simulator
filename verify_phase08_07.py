"""08-07: explicit hatch and living dinosaur identity + full offline regression."""
import sys
import unittest
from pathlib import Path

EXPECTED_MINIMUM=662


def main():
    suite=unittest.defaultTestLoader.discover(
        str(Path(__file__).resolve().parent/'tests'))
    n=suite.countTestCases()
    print('[START] Phase 08-07: attested hatch + individual dinosaur care ledger + full offline regression',flush=True)
    print('[INFO] Temporary/in-memory SQLite only; no production saves or Gemini API',flush=True)
    result=unittest.TextTestRunner(verbosity=1,stream=sys.stdout).run(suite)
    if result.wasSuccessful() and n>=EXPECTED_MINIMUM:
        print(f'[PASS] Phase 08-07 acceptance: {n} tests passed.',flush=True)
        return 0
    print(f'[FAIL] Phase 08-07: total={n}, expected>={EXPECTED_MINIMUM}, '
          f'failures={len(result.failures)}, errors={len(result.errors)}',flush=True)
    return 1


if __name__=='__main__':
    raise SystemExit(main())
