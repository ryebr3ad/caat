import json
from urllib.request import Request, urlopen


class TcgCsvClient:
    def __init__(self, timeout=20):
        self.timeout = timeout

    def fetch(self, path):
        request = Request('https://tcgcsv.com/tcgplayer/' + path,
                          headers={'User-Agent': 'InventoryPricing/1.0', 'Accept': 'application/json'})
        with urlopen(request, timeout=self.timeout) as response:
            data = json.load(response)
        if not data.get('success') or not isinstance(data.get('results'), list):
            raise ValueError('Invalid TCGCSV response')
        if path == 'categories':
            return [[row['categoryId'], row.get('displayName') or row['name']] for row in data['results']]
        if path.endswith('/groups'):
            return [[row['groupId'], row['name']] for row in data['results']]
        if path.endswith('/products'):
            return [[row['productId'], row['name']] for row in data['results']]
        return [[row['productId'], row.get('subTypeName') or '', row.get('lowPrice'),
                 row.get('marketPrice'), row.get('midPrice')]
                for row in data['results']]
