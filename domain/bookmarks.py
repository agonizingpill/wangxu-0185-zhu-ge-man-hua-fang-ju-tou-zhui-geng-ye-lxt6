"""连续阅读水位的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class BookmarksRecord:
    sub: str
    chapter: str
    tick: int
    through: int
    rev: int

    identity = 'sub'
    schema = """
CREATE TABLE IF NOT EXISTS "bookmarks" (
    "sub" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("sub")) > 0),
    "chapter" TEXT NOT NULL CHECK(length(trim("chapter")) > 0),
    "tick" INTEGER NOT NULL,
    "through" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "bookmarks_chapter" ON "bookmarks"("chapter", "sub");
"""

    def __post_init__(self):
        self.sub = check('sub', self.sub, str)
        self.chapter = check('chapter', self.chapter, str)
        self.tick = check('tick', self.tick, int)
        self.through = check('through', self.through, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.sub, 'different_record')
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
            self.sub,
            self.chapter,
            self.tick,
            self.through,
            self.rev,
        )
        db.execute('''
            INSERT INTO "bookmarks" ("sub", "chapter", "tick", "through", "rev")
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT("sub") DO UPDATE SET
                "chapter" = excluded."chapter",
                "tick" = excluded."tick",
                "through" = excluded."through",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            sub=row['sub'],
            chapter=row['chapter'],
            tick=row['tick'],
            through=row['through'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "bookmarks" WHERE "sub" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "bookmarks" ORDER BY "sub"')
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
        source = ' FROM "bookmarks" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "sub" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
