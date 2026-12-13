"""连续阅读水位。业务写入与关联状态变更共享一个事务。"""

from domain.bookmarks import BookmarksRecord as Model
from runtime.validation import require, shape, check

TABLE = 'bookmarks'
COMMAND = 'finish'
TITLE = '连续阅读水位'
INPUTS = {
    'sub': 'str',
    'chapter': 'str',
    'tick': 'int',
}
OUTPUTS = ['through']


def apply(_u, body):
    shape(body, INPUTS)
    sub = check('sub', body['sub'], str)
    chapter = check('chapter', body['chapter'], str)
    tick = check('tick', body['tick'], int)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, sub)
    s = one('serials', sub)
    c = one('chapters', chapter)
    require(s and s['following'] and c and (c['series'] == s['series']), 'wrong_subscription')
    require(c['visible'] and c['published'] <= tick, 'hidden')
    require(not old or tick >= old['tick'], 'late_progress')
    through = (old['through'] if old else 0) + 1
    require(c['episode'] == through, 'reading_gap')
    require(any((o['sub'] == sub and o['chapter'] == chapter and (o['edition'] == c['rev']) and (o['subscription'] == s['rev']) and (o['opened'] <= tick) for o in rows('openings'))), 'open_first')
    return _u.save(TABLE, {
        'sub': sub,
        'chapter': chapter,
        'tick': tick,
        'through': through,
    })
