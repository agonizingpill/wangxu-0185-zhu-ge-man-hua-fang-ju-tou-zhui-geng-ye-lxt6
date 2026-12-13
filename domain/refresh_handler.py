"""追更入口混排。业务写入与关联状态变更共享一个事务。"""

from domain.shelves import ShelvesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'shelves'
COMMAND = 'refresh'
TITLE = '追更入口混排'
INPUTS = {
    'shelf': 'str',
    'reader': 'str',
    'tick': 'int',
}
OUTPUTS = ['entries', 'labels', 'locks']


def apply(_u, body):
    shape(body, INPUTS)
    shelf = check('shelf', body['shelf'], str)
    reader = check('reader', body['reader'], str)
    tick = check('tick', body['tick'], int)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, shelf)
    require(tick >= 0 and (not old), 'shelf_identity')
    labels = {}
    locks = {}
    options = []
    for s in rows('serials'):
        if s['reader'] != reader or not s['following']:
            continue
        mark = one('bookmarks', s['sub'])
        if mark and mark['tick'] > tick:
            continue
        water = mark['through'] if mark else 0
        unread = {c['episode']: c for c in rows('chapters') if c['series'] == s['series'] and c['visible'] and (c['published'] <= tick) and (c['episode'] > water)}
        if water + 1 not in unread:
            continue
        depth = 1
        while water + depth + 1 in unread:
            depth += 1
        nxt = unread[water + 1]
        code = nxt['chapter']
        labels[code] = nxt['cover'] if nxt['spoiler_after'] <= water else s['title']
        locks[code] = [s['sub'], s['rev'], water, nxt['rev']]
        options.append((not s['pinned'], -min(depth, 6), -nxt['published'], code))
    entries = [x[-1] for x in sorted(options)]
    return _u.save(TABLE, {
        'shelf': shelf,
        'reader': reader,
        'tick': tick,
        'entries': entries,
        'labels': labels,
        'locks': locks,
    })
