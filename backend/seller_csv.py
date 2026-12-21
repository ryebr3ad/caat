import csv
import io
from decimal import Decimal, InvalidOperation


def csv_price(row, column, sku):
    raw = (row.get(column) or '').strip().lstrip('$')
    if raw.upper() in ('', 'N/A', 'NA', '-'):
        return None
    try:
        amount = Decimal(raw)
    except InvalidOperation as error:
        raise ValueError(f'Invalid {column} for SKU {sku}: {raw}') from error
    if not amount.is_finite() or amount < 0:
        raise ValueError(f'Invalid {column} for SKU {sku}: {raw}')
    return str(amount)


def read_prices(content):
    reader = csv.DictReader(io.StringIO(content.decode('utf-8-sig'), newline=''))
    if not reader.fieldnames:
        raise ValueError('The CSV is empty.')
    reader.fieldnames = [header.strip() for header in reader.fieldnames]
    required = {'TCGplayer ID', 'Product Name', 'TCG Low Price'}
    missing = required.difference(reader.fieldnames)
    if missing:
        raise ValueError('Missing CSV columns: ' + ', '.join(sorted(missing)))
    products = {}
    for row in reader:
        sku = (row.get('TCGplayer ID') or '').strip()
        name = (row.get('Product Name') or '').strip()
        if not sku or not name:
            continue
        product = dict(id=sku, name=name, low=csv_price(row, 'TCG Low Price', sku),
                       market=csv_price(row, 'TCG Market Price', sku),
                       mid=csv_price(row, 'TCG Mid Price', sku),
                       game=row.get('Product Line') or '',
                       set=row.get('Set Name') or '', condition=row.get('Condition') or '')
        if sku in products and products[sku] != product:
            raise ValueError(f'Conflicting rows for TCGplayer SKU {sku}. Export a fresh CSV.')
        products[sku] = product
    if not products:
        raise ValueError('The CSV contains no products.')
    return list(products.values())
