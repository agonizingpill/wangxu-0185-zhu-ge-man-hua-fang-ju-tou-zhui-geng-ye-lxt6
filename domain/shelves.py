"""追更入口混排的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ShelvesRecord:
    shelf: str
    reader: str
    tick: int
    entries: list
    labels: dict
    locks: dict
    rev: int

    identity = 'shelf'
    schema = """
CREATE TABLE IF NOT EXISTS "shelves" (
    "shelf" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("shelf")) > 0),
    "reader" TEXT NOT NULL CHECK(length(trim("reader")) > 0),
    "tick" INTEGER NOT NULL,
    "entries" TEXT NOT NULL CHECK(json_valid("entries") AND json_type("entries") = 'array'),
    "labels" TEXT NOT NULL CHECK(json_valid("labels") AND json_type("labels") = 'object'),
    "locks" TEXT NOT NULL CHECK(json_valid("locks") AND json_type("locks") = 'object'),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "shelves_reader" ON "shelves"("reader", "shelf");
"""

    def __post_init__(self):
        self.shelf = check('shelf', self.shelf, str)
        self.reader = check('reader', self.reader, str)
        self.tick = check('tick', self.tick, int)
        self.entries = check('entries', self.entries, list)
        self.labels = check('labels', self.labels, dict)
        self.locks = check('locks', self.locks, dict)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.shelf, 'different_record')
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
            self.shelf,
            self.reader,
            self.tick,
            encode(self.entries),
            encode(self.labels),
            encode(self.locks),
            self.rev,
        )
        db.execute('''
            INSERT INTO "shelves" ("shelf", "reader", "tick", "entries", "labels", "locks", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("shelf") DO UPDATE SET
                "reader" = excluded."reader",
                "tick" = excluded."tick",
                "entries" = excluded."entries",
                "labels" = excluded."labels",
                "locks" = excluded."locks",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            shelf=row['shelf'],
            reader=row['reader'],
            tick=row['tick'],
            entries=decode(row['entries']),
            labels=decode(row['labels']),
            locks=decode(row['locks']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "shelves" WHERE "shelf" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "shelves" ORDER BY "shelf"')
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
        source = ' FROM "shelves" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "shelf" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
