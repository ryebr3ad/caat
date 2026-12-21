import zipfile
from xml.etree import ElementTree

TABLE = '{urn:oasis:names:tc:opendocument:xmlns:table:1.0}'
OFFICE = '{urn:oasis:names:tc:opendocument:xmlns:office:1.0}'
PARAGRAPH = '{urn:oasis:names:tc:opendocument:xmlns:text:1.0}p'


class InventoryWorkbook:
    def __init__(self, path):
        self.path = path

    def read(self):
        with zipfile.ZipFile(self.path) as book:
            root = ElementTree.fromstring(book.read('content.xml'))
        inventory = []
        for sheet in root.findall(f'{OFFICE}body/{OFFICE}spreadsheet/{TABLE}table'):
            name = sheet.get(TABLE + 'name')
            headers = None
            for row in sheet.findall(TABLE + 'table-row'):
                cells = []
                for cell in row:
                    if cell.tag not in (TABLE + 'table-cell', TABLE + 'covered-table-cell'):
                        continue
                    label = ' '.join(''.join(p.itertext()) for p in cell.findall(PARAGRAPH))
                    value = cell.get(OFFICE + 'value', label)
                    repeat = int(cell.get(TABLE + 'number-columns-repeated', '1'))
                    cells.extend([value] * min(repeat, 32 - len(cells)))
                    if len(cells) == 32:
                        break
                if not cells or not cells[0]:
                    continue
                if 'Item' in cells and 'Cost' in cells and 'Quantity Remaining' in cells:
                    headers = cells
                    continue
                if headers is None:
                    continue
                fields = dict(zip(headers, cells))
                if not fields.get('Item') or not fields.get('Cost'):
                    continue
                entry = dict(sheet=name, item=fields['Item'], cost=fields['Cost'],
                             quantity=fields.get('Quantity', ''), remaining=fields['Quantity Remaining'],
                             total=fields.get('Total Cost', ''),
                             remaining_cost=fields.get('Remaining Cost', fields.get('Remaining Total', '')))
                inventory.extend([entry] * int(row.get(TABLE + 'number-rows-repeated', '1')))
        if not inventory:
            raise ValueError('No inventory rows found. Expected Item, Cost and Quantity Remaining headers.')
        return inventory
