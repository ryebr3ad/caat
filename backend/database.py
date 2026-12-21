from contextlib import contextmanager
from pathlib import Path
import sqlite3


class Database:
    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def transaction(self, *, write=False):
        connection = sqlite3.connect(self.path, timeout=10)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute('PRAGMA foreign_keys = ON')
            with connection:
                connection.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
                yield connection
        finally:
            connection.close()

    def initialize(self):
        with self.transaction(write=True) as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version == 1:
                return
            if version != 0:
                raise ValueError(f'Unsupported database version {version}')
            db.execute("""CREATE TABLE product (
                id INTEGER PRIMARY KEY,
                category_id INTEGER NOT NULL,
                group_id INTEGER NOT NULL,
                tcgplayer_id INTEGER NOT NULL,
                variant TEXT NOT NULL,
                name TEXT NOT NULL,
                search TEXT,
                failed INTEGER NOT NULL DEFAULT 0,
                UNIQUE(category_id, group_id, tcgplayer_id, variant)
            )""")
            db.execute("""CREATE TABLE inventory_match (
                sheet TEXT NOT NULL,
                item TEXT NOT NULL,
                product_id INTEGER REFERENCES product(id),
                sku TEXT,
                PRIMARY KEY(sheet, item),
                CHECK ((product_id IS NULL) <> (sku IS NULL))
            )""")
            db.execute("""CREATE TABLE price_history (
                product_id INTEGER NOT NULL REFERENCES product(id),
                checked_ms INTEGER NOT NULL,
                low_cents INTEGER,
                market_cents INTEGER,
                mid_cents INTEGER,
                PRIMARY KEY(product_id, checked_ms)
            )""")
            db.execute('PRAGMA user_version = 1')
