from datetime import datetime
from decimal import Decimal, InvalidOperation


def cents(value):
    if value is None:
        return None
    try:
        amount = Decimal(str(value)) * 100
    except InvalidOperation as error:
        raise ValueError('Invalid price') from error
    if not amount.is_finite() or not 0 <= amount <= 2**63 - 1 or amount != int(amount):
        raise ValueError(f'Invalid cent amount for price {value}')
    return int(amount)


def snapshot(row):
    result = {'checked': row['checked_ms']}
    for field in ('low', 'market', 'mid'):
        value = row[field + '_cents']
        result[field] = None if value is None else value / 100
    return result


class PriceRepository:
    def __init__(self, database):
        self.database = database

    def record(self, db, product_id, link, *, seed=False):
        checked = link.get('checked', 0)
        if type(checked) is not int or not 0 <= checked < 253402300800000:
            raise ValueError('Invalid observation timestamp')
        latest = db.execute('SELECT MAX(checked_ms) FROM price_history WHERE product_id=?',
                            (product_id,)).fetchone()[0]
        failed = bool(link.get('failed'))
        if latest is not None and checked < latest:
            return
        db.execute('UPDATE product SET failed=? WHERE id=?', (failed, product_id))
        # A failed refresh carries the previous snapshot. Only seed it during migration.
        if failed and not seed:
            return
        prices = [cents(link.get(field)) for field in ('low', 'market', 'mid')]
        db.execute("""INSERT INTO price_history
                      (product_id, checked_ms, low_cents, market_cents, mid_cents)
                      VALUES (?, ?, ?, ?, ?) ON CONFLICT(product_id, checked_ms) DO NOTHING""",
                   (product_id, checked, *prices))

    def daily(self, category, group, product, variant):
        with self.database.transaction() as db:
            rows = db.execute("""SELECT h.* FROM price_history h
                JOIN product p ON p.id=h.product_id
                WHERE p.category_id=? AND p.group_id=? AND p.tcgplayer_id=? AND p.variant=?
                ORDER BY h.checked_ms DESC""", (category, group, product, variant))
            days = {}
            for row in rows:
                day = datetime.fromtimestamp(row['checked_ms'] / 1000).date().isoformat()
                if day not in days:
                    days[day] = dict(day=day, **snapshot(row))
            return list(days.values())
