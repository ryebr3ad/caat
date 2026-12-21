import json
import re

from .prices import PriceRepository, snapshot


def item_identity(item):
    parts = json.loads(item)
    if not isinstance(parts, list) or len(parts) != 2 or not all(isinstance(v, str) for v in parts):
        raise ValueError('Expected a sheet and item name')
    return tuple(parts)


def validate_match(item, link):
    if isinstance(link, str) and link:
        return  # Seller CSV SKU
    if not (isinstance(link, dict) and isinstance(link.get('id'), int)
            and isinstance(link.get('name'), str) and isinstance(link.get('variant'), str)
            and re.fullmatch('[0-9]{1,9}/[0-9]{1,9}', link.get('path', ''))):
        raise ValueError(f'Invalid product match for {item}')


class MatchRepository:
    def __init__(self, database):
        self.database = database
        self.prices = PriceRepository(database)
        database.initialize()

    def _read(self, db):
        rows = db.execute("""SELECT m.sheet, m.item, m.sku, p.*, h.*
            FROM inventory_match m LEFT JOIN product p ON p.id=m.product_id
            LEFT JOIN price_history h ON h.product_id=p.id AND h.checked_ms=(
                SELECT MAX(checked_ms) FROM price_history WHERE product_id=p.id
            )""")
        links = {}
        for row in rows:
            key = json.dumps([row['sheet'], row['item']], ensure_ascii=False, separators=(',', ':'))
            if row['sku'] is not None:
                links[key] = row['sku']
            else:
                links[key] = dict(path=f"{row['category_id']}/{row['group_id']}",
                                  id=row['tcgplayer_id'], variant=row['variant'], name=row['name'],
                                  search=row['search'], failed=bool(row['failed']), **snapshot(row))
        return links

    def _save(self, db, item, link, *, seed=False):
        sheet, name = item_identity(item)
        validate_match(item, link)
        product_id = sku = None
        if isinstance(link, str):
            sku = link
        else:
            category, group = map(int, link['path'].split('/'))
            product_id = db.execute("""INSERT INTO product
                (category_id, group_id, tcgplayer_id, variant, name, search)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(category_id, group_id, tcgplayer_id, variant)
                DO UPDATE SET name=excluded.name, search=excluded.search RETURNING id""",
                (category, group, link['id'], link['variant'], link['name'], link.get('search'))).fetchone()[0]
            self.prices.record(db, product_id, link, seed=seed)
        db.execute("""INSERT INTO inventory_match(sheet, item, product_id, sku) VALUES (?, ?, ?, ?)
            ON CONFLICT(sheet, item) DO UPDATE SET product_id=excluded.product_id, sku=excluded.sku""",
            (sheet, name, product_id, sku))

    def update(self, action):
        operation = action['operation']
        reading = operation == 'import' and not action['links']
        with self.database.transaction(write=not reading) as db:
            if operation == 'import':
                for item, link in action['links'].items():
                    if not db.execute('SELECT 1 FROM inventory_match WHERE sheet=? AND item=?',
                                      item_identity(item)).fetchone():
                        self._save(db, item, link, seed=True)
            elif operation == 'save':
                if action['link'] is None:
                    db.execute('DELETE FROM inventory_match WHERE sheet=? AND item=?',
                               item_identity(action['item']))
                else:
                    self._save(db, action['item'], action['link'])
            elif operation == 'refresh':
                for item, link in action['links'].items():
                    validate_match(item, link)
                    if isinstance(link, str):
                        continue
                    row = db.execute("""SELECT p.id FROM inventory_match m
                        JOIN product p ON m.product_id=p.id
                        WHERE m.sheet=? AND m.item=? AND p.category_id=? AND p.group_id=?
                        AND p.tcgplayer_id=? AND p.variant=?""",
                        (*item_identity(item), *link['path'].split('/'), link['id'], link['variant'])).fetchone()
                    if row:
                        self.prices.record(db, row['id'], link)
            else:
                raise ValueError('Unknown operation')
            return self._read(db)
