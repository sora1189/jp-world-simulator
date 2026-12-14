"""Run Phase 07-03F integration acceptance independently.

Usage:
    python -X utf8 -u verify_phase07_03f.py

Safe by construction: only disposable in-memory and temporary-file worlds;
no gameplay save path, model key, Gemini usage or network access.
"""
import sys
import unittest
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    loader = unittest.TestLoader()
    suite = loader.discover(str(root / 'tests'),
                            pattern='test_phase07_integration.py',
                            top_level_dir=str(root))
    count = suite.countTestCases()
    print('[START] 07-03F offline integrated validation; test worlds only.', flush=True)
    print(f'[INFO] {count} integration tests; no Gemini requests and no gameplay saves.', flush=True)
    result = unittest.TextTestRunner(verbosity=2, stream=sys.stdout).run(suite)
    if result.wasSuccessful() and count == 8:
        print('[PASS] 07-03F: all 8 integrated checks passed.', flush=True)
        return 0
    print('[FAIL] 07-03F integration acceptance incomplete.', flush=True)
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
