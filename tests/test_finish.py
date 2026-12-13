from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_finish_outcome(self):
        self.before(6)
        result = run(self.path, 'finish', {'sub': 'S', 'chapter': 'C1', 'tick': 12})
        for column, expected in {'through': 1}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'bookmarks', 'S'))

    def test_bookmarks_filter(self):
        self.before(7)
        items = query(self.path, 'bookmarks', criteria={'sub': 'S'})
        self.assertEqual(1, items['total'])
        self.assertEqual('S', items['items'][0]['sub'])

    def test_finish_idempotent_retry(self):
        self.before(6)
        body = {'sub': 'S', 'chapter': 'C1', 'tick': 12}
        result = run(self.path, 'finish', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'finish', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_finish_stale_write(self):
        self.before(7)
        self.denied('finish', {'sub': 'S', 'chapter': 'C1', 'tick': 12}, 'outdated', expected=0)

    def test_bookmarks_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'bookmarks', 'S')
        versions = query(self.path, 'bookmarks', 'S', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_sub(self):
        self.before(6)
        body = {'sub': 'S', 'chapter': 'C1', 'tick': 12}
        del body['sub']
        self.denied('finish', body, 'missing')

    def test_open_first_after_4(self):
        self.before(4)
        self.denied('finish', {'sub': 'S', 'chapter': 'C1', 'tick': 10}, 'open_first')

    def test_open_first_after_6(self):
        self.before(6)
        self.denied('finish', {'sub': 'S', 'chapter': 'C1', 'tick': 10}, 'open_first')

    def test_late_progress_after_7(self):
        self.before(7)
        self.denied('finish', {'sub': 'S', 'chapter': 'C1', 'tick': 11}, 'late_progress')

    def test_reading_gap_after_4(self):
        self.before(4)
        self.denied('finish', {'sub': 'S', 'chapter': 'C3', 'tick': 11}, 'reading_gap')
