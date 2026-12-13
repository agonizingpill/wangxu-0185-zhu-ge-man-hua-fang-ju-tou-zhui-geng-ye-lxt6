"""连载订阅。业务写入与关联状态变更共享一个事务。"""

from domain.serials import SerialsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'serials'
COMMAND = 'subscribe'
TITLE = '连载订阅'
INPUTS = {
    'sub': 'str',
    'reader': 'str',
    'series': 'str',
    'title': 'str',
    'pinned': 'bool',
    'following': 'bool',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    sub = check('sub', body['sub'], str)
    reader = check('reader', body['reader'], str)
    series = check('series', body['series'], str)
    title = check('title', body['title'], str)
    pinned = check('pinned', body['pinned'], bool)
    following = check('following', body['following'], bool)
    rows = _u.rows
    save = _u.save
    old = _u.one(TABLE, sub)
    require(not old or (reader, series) == (old['reader'], old['series']), 'identity')
    require(not any((x['sub'] != sub and x['series'] == series and (x['reader'] == reader) for x in rows('serials'))), 'duplicate_subscription')
    require(not pinned or following, 'pin_unfollowed')
    if old:
        for feed in rows('shelves'):
            for code in list(feed['entries']):
                if feed['locks'][code][0] == sub:
                    feed['entries'].remove(code)
                    feed['labels'].pop(code)
                    feed['locks'].pop(code)
                    save('shelves', feed)
    return _u.save(TABLE, {
        'sub': sub,
        'reader': reader,
        'series': series,
        'title': title,
        'pinned': pinned,
        'following': following,
    })
