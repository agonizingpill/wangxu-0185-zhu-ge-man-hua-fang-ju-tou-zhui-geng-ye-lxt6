"""连载订阅的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class SerialsRecord:
    sub: str
    reader: str
    series: str
    title: str
    pinned: bool
    following: bool
    rev: int

    identity = 'sub'
    schema = """
CREATE TABLE IF NOT EXISTS "serials" (
    "sub" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("sub")) > 0),
    "reader" TEXT NOT NULL CHECK(length(trim("reader")) > 0),
    "series" TEXT NOT NULL CHECK(length(trim("series")) > 0),
    "title" TEXT NOT NULL CHECK(length(trim("title")) > 0),
    "pinned" INTEGER NOT NULL CHECK("pinned" IN (0, 1)),
    "following" INTEGER NOT NULL CHECK("following" IN (0, 1)),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "serials_reader" ON "serials"("reader", "sub");
CREATE INDEX IF NOT EXISTS "serials_series" ON "serials"("series", "sub");
CREATE INDEX IF NOT EXISTS "serials_title" ON "serials"("title", "sub");
"""

    def __post_init__(self):
        self.sub = check('sub', self.sub, str)
        self.reader = check('reader', self.reader, str)
        self.series = check('series', self.series, str)
        self.title = check('title', self.title, str)
        self.pinned = check('pinned', self.pinned, bool)
        self.following = check('following', self.following, bool)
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
            self.reader,
            self.series,
            self.title,
            self.pinned,
            self.following,
            self.rev,
        )
        db.execute('''
            INSERT INTO "serials" ("sub", "reader", "series", "title", "pinned", "following", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("sub") DO UPDATE SET
                "reader" = excluded."reader",
                "series" = excluded."series",
                "title" = excluded."title",
                "pinned" = excluded."pinned",
                "following" = excluded."following",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            sub=row['sub'],
            reader=row['reader'],
            series=row['series'],
            title=row['title'],
            pinned=bool(row['pinned']),
            following=bool(row['following']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "serials" WHERE "sub" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "serials" ORDER BY "sub"')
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
        source = ' FROM "serials" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "sub" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
