"""续读校验的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class OpeningsRecord:
    visit: str
    shelf: str
    chapter: str
    opened: int
    sub: str
    edition: int
    subscription: int
    rev: int

    identity = 'visit'
    schema = """
CREATE TABLE IF NOT EXISTS "openings" (
    "visit" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("visit")) > 0),
    "shelf" TEXT NOT NULL CHECK(length(trim("shelf")) > 0),
    "chapter" TEXT NOT NULL CHECK(length(trim("chapter")) > 0),
    "opened" INTEGER NOT NULL,
    "sub" TEXT NOT NULL CHECK(length(trim("sub")) > 0),
    "edition" INTEGER NOT NULL,
    "subscription" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "openings_shelf" ON "openings"("shelf", "visit");
CREATE INDEX IF NOT EXISTS "openings_chapter" ON "openings"("chapter", "visit");
"""

    def __post_init__(self):
        self.visit = check('visit', self.visit, str)
        self.shelf = check('shelf', self.shelf, str)
        self.chapter = check('chapter', self.chapter, str)
        self.opened = check('opened', self.opened, int)
        self.sub = check('sub', self.sub, str)
        self.edition = check('edition', self.edition, int)
        self.subscription = check('subscription', self.subscription, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.visit, 'different_record')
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
            self.visit,
            self.shelf,
            self.chapter,
            self.opened,
            self.sub,
            self.edition,
            self.subscription,
            self.rev,
        )
        db.execute('''
            INSERT INTO "openings" ("visit", "shelf", "chapter", "opened", "sub", "edition", "subscription", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("visit") DO UPDATE SET
                "shelf" = excluded."shelf",
                "chapter" = excluded."chapter",
                "opened" = excluded."opened",
                "sub" = excluded."sub",
                "edition" = excluded."edition",
                "subscription" = excluded."subscription",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            visit=row['visit'],
            shelf=row['shelf'],
            chapter=row['chapter'],
            opened=row['opened'],
            sub=row['sub'],
            edition=row['edition'],
            subscription=row['subscription'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "openings" WHERE "visit" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "openings" ORDER BY "visit"')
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
        source = ' FROM "openings" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "visit" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
