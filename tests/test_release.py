from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_release_outcome(self):
        self.before(1)
        result = run(self.path, 'release', {'chapter': 'C1', 'series': 'H', 'episode': 1, 'published': 5, 'spoiler_after': 1, 'cover': '终场', 'visible': True})
        for column, expected in {'episode': 1}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'chapters', 'C1'))

    def test_chapters_filter(self):
        self.before(2)
        items = query(self.path, 'chapters', criteria={'chapter': 'C1'})
        self.assertEqual(1, items['total'])
        self.assertEqual('C1', items['items'][0]['chapter'])

    def test_release_idempotent_retry(self):
        self.before(1)
        body = {'chapter': 'C1', 'series': 'H', 'episode': 1, 'published': 5, 'spoiler_after': 1, 'cover': '终场', 'visible': True}
        result = run(self.path, 'release', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'release', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_release_stale_write(self):
        self.before(2)
        self.denied('release', {'chapter': 'C1', 'series': 'H', 'episode': 1, 'published': 5, 'spoiler_after': 1, 'cover': '终场', 'visible': True}, 'outdated', expected=0)

    def test_chapters_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'chapters', 'C1')
        versions = query(self.path, 'chapters', 'C1', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_chapter(self):
        self.before(1)
        body = {'chapter': 'C1', 'series': 'H', 'episode': 1, 'published': 5, 'spoiler_after': 1, 'cover': '终场', 'visible': True}
        del body['chapter']
        self.denied('release', body, 'missing')

    def test_episode_collision_after_2(self):
        self.before(2)
        self.denied('release', {'chapter': 'F', 'series': 'H', 'episode': 1, 'published': 12, 'spoiler_after': 0, 'cover': '换话', 'visible': True}, 'episode_collision')

    def test_renumber_after_2(self):
        self.before(2)
        self.denied('release', {'chapter': 'C1', 'series': 'H', 'episode': 2, 'published': 12, 'spoiler_after': 1, 'cover': '换话', 'visible': True}, 'renumber')
