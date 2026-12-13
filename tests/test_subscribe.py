from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_subscribe_outcome(self):
        self.before(0)
        result = run(self.path, 'subscribe', {'sub': 'S', 'reader': '林', 'series': 'H', 'title': '追风', 'pinned': True, 'following': True})
        for column, expected in {'series': 'H'}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'serials', 'S'))

    def test_serials_filter(self):
        self.before(1)
        items = query(self.path, 'serials', criteria={'sub': 'S'})
        self.assertEqual(1, items['total'])
        self.assertEqual('S', items['items'][0]['sub'])

    def test_subscribe_idempotent_retry(self):
        self.before(0)
        body = {'sub': 'S', 'reader': '林', 'series': 'H', 'title': '追风', 'pinned': True, 'following': True}
        result = run(self.path, 'subscribe', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'subscribe', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_subscribe_stale_write(self):
        self.before(1)
        self.denied('subscribe', {'sub': 'S', 'reader': '林', 'series': 'H', 'title': '追风', 'pinned': True, 'following': True}, 'outdated', expected=0)

    def test_serials_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'serials', 'S')
        versions = query(self.path, 'serials', 'S', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_sub(self):
        self.before(0)
        body = {'sub': 'S', 'reader': '林', 'series': 'H', 'title': '追风', 'pinned': True, 'following': True}
        del body['sub']
        self.denied('subscribe', body, 'missing')

    def test_duplicate_subscription_after_1(self):
        self.before(1)
        self.denied('subscribe', {'sub': 'M', 'reader': '林', 'series': 'H', 'title': '追风', 'pinned': False, 'following': True}, 'duplicate_subscription')

    def test_identity_after_1(self):
        self.before(1)
        self.denied('subscribe', {'sub': 'S', 'reader': '吴', 'series': 'H', 'title': '追风', 'pinned': True, 'following': True}, 'identity')
