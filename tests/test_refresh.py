from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_refresh_outcome(self):
        self.before(3)
        result = run(self.path, 'refresh', {'shelf': 'P', 'reader': '林', 'tick': 10})
        for column, expected in {'entries': ['C1'], 'labels': {'C1': '追风'}}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'shelves', 'P'))

    def test_shelves_filter(self):
        self.before(4)
        items = query(self.path, 'shelves', criteria={'shelf': 'P'})
        self.assertEqual(1, items['total'])
        self.assertEqual('P', items['items'][0]['shelf'])

    def test_refresh_idempotent_retry(self):
        self.before(3)
        body = {'shelf': 'P', 'reader': '林', 'tick': 10}
        result = run(self.path, 'refresh', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'refresh', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_refresh_stale_write(self):
        self.before(4)
        self.denied('refresh', {'shelf': 'P', 'reader': '林', 'tick': 10}, 'outdated', expected=0)

    def test_shelves_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'shelves', 'P')
        versions = query(self.path, 'shelves', 'P', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_shelf(self):
        self.before(3)
        body = {'shelf': 'P', 'reader': '林', 'tick': 10}
        del body['shelf']
        self.denied('refresh', body, 'missing')

    def test_shelf_identity_after_4(self):
        self.before(4)
        self.denied('refresh', {'shelf': 'P', 'reader': '林', 'tick': 15}, 'shelf_identity')
