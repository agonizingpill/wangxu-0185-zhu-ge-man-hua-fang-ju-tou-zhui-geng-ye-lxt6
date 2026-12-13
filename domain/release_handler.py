"""话次上下架。业务写入与关联状态变更共享一个事务。"""

from domain.chapters import ChaptersRecord as Model
from runtime.validation import require, shape, check

TABLE = 'chapters'
COMMAND = 'release'
TITLE = '话次上下架'
INPUTS = {
    'chapter': 'str',
    'series': 'str',
    'episode': 'int',
    'published': 'int',
    'spoiler_after': 'int',
    'cover': 'str',
    'visible': 'bool',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    chapter = check('chapter', body['chapter'], str)
    series = check('series', body['series'], str)
    episode = check('episode', body['episode'], int)
    published = check('published', body['published'], int)
    spoiler_after = check('spoiler_after', body['spoiler_after'], int)
    cover = check('cover', body['cover'], str)
    visible = check('visible', body['visible'], bool)
    rows = _u.rows
    save = _u.save
    old = _u.one(TABLE, chapter)
    require(episode > 0 and published >= 0 and (0 <= spoiler_after <= episode), 'chapter_range')
    require(not old or (series, episode) == (old['series'], old['episode']), 'renumber')
    require(not any((x['series'] == series and x['episode'] == episode and (x['chapter'] != chapter) for x in rows('chapters'))), 'episode_collision')
    if old:
        for feed in rows('shelves'):
            if chapter in feed['entries']:
                feed['entries'].remove(chapter)
                feed['labels'].pop(chapter)
                feed['locks'].pop(chapter)
                save('shelves', feed)
    return _u.save(TABLE, {
        'chapter': chapter,
        'series': series,
        'episode': episode,
        'published': published,
        'spoiler_after': spoiler_after,
        'cover': cover,
        'visible': visible,
    })
