"""续读校验。业务写入与关联状态变更共享一个事务。"""

from domain.openings import OpeningsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'openings'
COMMAND = 'resume'
TITLE = '续读校验'
INPUTS = {
    'visit': 'str',
    'shelf': 'str',
    'chapter': 'str',
    'opened': 'int',
}
OUTPUTS = ['sub', 'edition', 'subscription']


def apply(_u, body):
    shape(body, INPUTS)
    visit = check('visit', body['visit'], str)
    shelf = check('shelf', body['shelf'], str)
    chapter = check('chapter', body['chapter'], str)
    opened = check('opened', body['opened'], int)
    one = _u.one
    old = _u.one(TABLE, visit)
    r = one('shelves', shelf)
    require(not old and r and (chapter in r['entries']) and (opened >= r['tick']), 'entry_gone')
    sub, subscription, water, edition = r['locks'][chapter]
    mark = one('bookmarks', sub)
    require(one('serials', sub)['rev'] == subscription, 'subscription_changed')
    require((mark['through'] if mark else 0) == water, 'already_read')
    c = one('chapters', chapter)
    require(c['rev'] == edition and c['visible'], 'edition_changed')
    return _u.save(TABLE, {
        'visit': visit,
        'shelf': shelf,
        'chapter': chapter,
        'opened': opened,
        'sub': sub,
        'edition': edition,
        'subscription': subscription,
    })
