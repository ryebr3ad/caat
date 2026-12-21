import csv
import sqlite3
from urllib.parse import parse_qs
import json
import re
import zipfile
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from xml.etree import ElementTree

from .seller_csv import read_prices

MAX_CSV_BYTES = 25 * 1024 * 1024
ROOT = Path(__file__).resolve().parent.parent
STATIC_FILES = {
    '/': (ROOT / 'inventory.html', 'text/html; charset=utf-8'),
    '/inventory.css': (ROOT / 'inventory.css', 'text/css; charset=utf-8'),
}
for module in ('app', 'history', 'api', 'store', 'pricing', 'matching', 'table', 'calculations', 'ui'):
    filename = f'js/{module}.js'
    STATIC_FILES['/' + filename] = (ROOT / filename, 'text/javascript; charset=utf-8')


def make_handler(workbook, catalog, matches):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, body, content_type, status=200):
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; "
                             "style-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, data, status=200):
            self.reply(json.dumps(data).encode(), 'application/json; charset=utf-8', status)

        def local_host(self):
            return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

        def do_GET(self):
            if not self.local_host():
                self.send_error(403)
            elif self.path in STATIC_FILES:
                path, content_type = STATIC_FILES[self.path]
                try:
                    body = path.read_bytes()
                except OSError:
                    self.send_error(500, f"Could not read {path.name} beside inventory_prices.py")
                    return
                self.reply(body, content_type)
            elif re.fullmatch(r'/feed/(categories|[0-9]{1,9}/(groups|[0-9]{1,9}/(products|prices)))', self.path):
                try:
                    self.send_json(catalog.fetch(self.path[len('/feed/'):]))
                except (OSError, HTTPException, ValueError, KeyError, TypeError) as error:
                    self.send_json({'error': f'TCGCSV unavailable ({error}). Try again later.'}, 502)
            elif self.path.startswith('/history?'):
                try:
                    query = parse_qs(self.path.partition('?')[2], keep_blank_values=True)
                    category, group = map(int, query['path'][0].split('/'))
                    self.send_json(matches.prices.daily(category, group, int(query['id'][0]),
                                                       query['variant'][0]))
                except (ValueError, KeyError, OverflowError, sqlite3.Error) as error:
                    self.send_json({'error': f'Could not load history: {error}'}, 422)
            elif self.path == '/inventory':
                try:
                    self.send_json(dict(rows=workbook.read(), storageKey='tcg-inventory:' + str(workbook.path)))
                except (OSError, ValueError, ElementTree.ParseError, zipfile.BadZipFile, KeyError) as error:
                    self.send_json({'error': f'Could not read workbook: {error}'}, 422)
            else:
                self.send_error(404)

        def do_POST(self):
            origin = f'http://127.0.0.1:{self.server.server_port}'
            if not self.local_host() or self.headers.get('Origin') not in (None, origin):
                self.send_error(403)
                return
            if self.path == '/matches':
                if self.headers.get_content_type() != 'application/json':
                    self.send_error(415)
                    return
                try:
                    size = int(self.headers.get('Content-Length', '0'))
                    if not 0 < size <= MAX_CSV_BYTES:
                        raise ValueError('Invalid match data size')
                    action = json.loads(self.rfile.read(size))
                    self.send_json(matches.update(action))
                except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, sqlite3.Error) as error:
                    self.send_json({'error': f'Could not update inventory.db: {error}'}, 422)
                return
            if self.path != '/prices':
                self.send_error(404)
                return
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 < size <= MAX_CSV_BYTES:
                    raise ValueError('Choose a nonempty CSV up to 25 MB. Try a filtered export for larger files.')
                self.send_json(read_prices(self.rfile.read(size)))
            except (ValueError, csv.Error) as error:
                self.send_json({'error': str(error)}, 422)

    return Handler
