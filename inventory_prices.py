"""Local inventory viewer. Run with py -3 inventory_prices.py [inventory.ods]."""
import sys
import threading
import webbrowser
from http.server import ThreadingHTTPServer
from pathlib import Path

from backend.catalog import TcgCsvClient
from backend.database import Database
from backend.http_api import make_handler
from backend.matches import MatchRepository
from backend.migration_runner import MigrationRunner
from backend.workbook import InventoryWorkbook


def serve(workbook):
    root = Path(__file__).resolve().parent
    database = Database(root / 'inventory.db')
    MigrationRunner(database, root / 'migrations').upgrade()
    matches = MatchRepository(database)
    handler = make_handler(InventoryWorkbook(workbook), TcgCsvClient(), matches)
    with ThreadingHTTPServer(('127.0.0.1', 8765), handler) as server:
        url = f'http://127.0.0.1:{server.server_port}/'
        print(f'Inventory Pricing is running at {url}\nPress Ctrl+C to stop.', flush=True)
        threading.Timer(0.4, webbrowser.open, args=[url]).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    default_workbook = Path.home() / 'Desktop' / 'inventory.ods'
    source = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else default_workbook
    serve(source.resolve())
