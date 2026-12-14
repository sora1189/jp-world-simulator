import unittest

from verify_gemini_0703a import run_checks


class GeminiLiveCheckTest(unittest.TestCase):
    def test_three_cases_use_current_role_and_no_state_changes(self):
        contexts = []
        class Model:
            def generate(self, text, context, system, validator):
                contexts.append(context)
                raw = '{"reply":"検証用の応答です。"}'
                validator(raw)
                return raw
        report = {'cases': []}
        run_checks(Model(), report, emit=lambda text: None)
        self.assertEqual(len(report['cases']), 3)
        self.assertEqual([len(c['organization_goals']) for c in contexts], [2, 1, 1])
        self.assertEqual(contexts[0]['organization_goals'][1]['goals'][0]['progress'], 16)
        self.assertEqual(contexts[2]['appointments'], [])
        self.assertTrue(all(case['world_unchanged'] for case in report['cases']))

    def test_failure_stops_without_retry(self):
        class Model:
            calls = 0
            def generate(self, *args):
                self.calls += 1
                raise ValueError('simulated failure')
        model = Model()
        report = {'cases': []}
        with self.assertRaises(ValueError):
            run_checks(model, report, emit=lambda text: None)
        self.assertEqual(model.calls, 1)
        self.assertEqual(report['cases'], [])
