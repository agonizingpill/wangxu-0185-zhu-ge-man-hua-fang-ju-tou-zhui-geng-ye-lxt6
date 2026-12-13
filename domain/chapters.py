"""话次上下架的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ChaptersRecord:
    chapter: str
    series: str
    episode: int
    published: int
    spoiler_after: int
    cover: str
    visible: bool
    rev: int

    identity = 'chapter'
    schema = """
CREATE TABLE IF NOT EXISTS "chapters" (
    "chapter" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("chapter")) > 0),
    "series" TEXT NOT NULL CHECK(length(trim("series")) > 0),
    "episode" INTEGER NOT NULL,
    "published" INTEGER NOT NULL,
    "spoiler_after" INTEGER NOT NULL,
    "cover" TEXT NOT NULL CHECK(length(trim("cover")) > 0),
    "visible" INTEGER NOT NULL CHECK("visible" IN (0, 1)),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "chapters_series" ON "chapters"("series", "chapter");
CREATE INDEX IF NOT EXISTS "chapters_cover" ON "chapters"("cover", "chapter");
"""

    def __post_init__(self):
        self.chapter = check('chapter', self.chapter, str)
        self.series = check('series', self.series, str)
        self.episode = check('episode', self.episode, int)
        self.published = check('published', self.published, int)
        self.spoiler_after = check('spoiler_after', self.spoiler_after, int)
        self.cover = check('cover', self.cover, str)
        self.visible = check('visible', self.visible, bool)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.chapter, 'different_record')
            require(previous['rev'] + 1 == self.rev, 'revision_gap')
        else:
            require(self.rev == 1, 'no_predecessor')
        before = previous or {}
        changes = {}
        for field, value in self.as_record().items():
            if field in ('rev', self.identity):
                continue
            if field not in before or before[field] != value:
                changes[field] = {'from': before.get(field), 'to': value}
        return changes

    def write(self, db):
        parameters = (
            self.chapter,
            self.series,
            self.episode,
            self.published,
            self.spoiler_after,
            self.cover,
            self.visible,
            self.rev,
        )
        db.execute('''
            INSERT INTO "chapters" ("chapter", "series", "episode", "published", "spoiler_after", "cover", "visible", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("chapter") DO UPDATE SET
                "series" = excluded."series",
                "episode" = excluded."episode",
                "published" = excluded."published",
                "spoiler_after" = excluded."spoiler_after",
                "cover" = excluded."cover",
                "visible" = excluded."visible",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            chapter=row['chapter'],
            series=row['series'],
            episode=row['episode'],
            published=row['published'],
            spoiler_after=row['spoiler_after'],
            cover=row['cover'],
            visible=bool(row['visible']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "chapters" WHERE "chapter" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "chapters" ORDER BY "chapter"')
        return [cls.unpack(item) for item in cursor]

    @classmethod
    def select(cls, db, criteria, limit, offset):
        kinds = {column.name: column.type for column in fields(cls)}
        clauses = []
        parameters = []
        require(type(criteria) is dict, 'invalid_filter')
        for name, raw in criteria.items():
            require(name in kinds, 'unknown_filter', name)
            kind = kinds[name]
            value = check(name, raw, kind)
            if kind in (dict, list):
                value = encode(value)
            clauses.append(f'"{name}" = ?')
            parameters.append(value)
        condition = ' AND '.join(clauses) or '1'
        source = ' FROM "chapters" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "chapter" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
