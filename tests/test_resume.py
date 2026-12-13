from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_resume_outcome(self):
        self.before(5)
        result = run(self.path, 'resume', {'visit': 'V', 'shelf': 'P', 'chapter': 'C1', 'opened': 11})
        for column, expected in {'sub': 'S'}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'openings', 'V'))

    def test_openings_filter(self):
        self.before(6)
        items = query(self.path, 'openings', criteria={'visit': 'V'})
        self.assertEqual(1, items['total'])
        self.assertEqual('V', items['items'][0]['visit'])

    def test_resume_idempotent_retry(self):
        self.before(5)
        body = {'visit': 'V', 'shelf': 'P', 'chapter': 'C1', 'opened': 11}
        result = run(self.path, 'resume', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'resume', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_resume_stale_write(self):
        self.before(6)
        self.denied('resume', {'visit': 'V', 'shelf': 'P', 'chapter': 'C1', 'opened': 11}, 'outdated', expected=0)

    def test_openings_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'openings', 'V')
        versions = query(self.path, 'openings', 'V', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_visit(self):
        self.before(5)
        body = {'visit': 'V', 'shelf': 'P', 'chapter': 'C1', 'opened': 11}
        del body['visit']
        self.denied('resume', body, 'missing')

    def test_already_read_after_7(self):
        self.before(7)
        self.denied('resume', {'visit': 'Z', 'shelf': 'P', 'chapter': 'C1', 'opened': 15}, 'already_read')

    def test_already_read_after_7_case_1(self):
        self.before(7)
        self.denied('resume', {'visit': 'W', 'shelf': 'P', 'chapter': 'C1', 'opened': 13}, 'already_read')

    def test_entry_gone_after_12(self):
        self.before(12)
        self.denied('resume', {'visit': 'Z', 'shelf': 'R', 'chapter': 'C2', 'opened': 17}, 'entry_gone')
