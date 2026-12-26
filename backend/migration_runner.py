import hashlib
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter_ns


@dataclass(frozen=True)
class Migration:
    version: int
    description: str
    filename: str
    checksum: str
    sql: str

VERSION_PATTERN = r'V([0-9]{3,})__'
DESCRIPTION_PATTERN = r'([A-Za-z0-9]+(?:_[A-Za-z0-9]+)*)'
EXTENSION_PATTERN = r'\.sql'

MIGRATION_PATTERN = re.compile(
    VERSION_PATTERN + 
    DESCRIPTION_PATTERN + 
    EXTENSION_PATTERN
)

def discover(directory: Path) -> list[Migration]:
    migrations = []
    for path in directory.iterdir():
        if path.suffix.lower() != '.sql':
            continue
        match = MIGRATION_PATTERN.fullmatch(path.name)
        if not match or not path.is_file():
            raise ValueError(f'Invalid migration filename: {path.name}')
        version = int(match[1])
        content = path.read_bytes()
        sql = content.decode('utf-8-sig')
        if not sql.strip():
            raise ValueError(f'Empty migration: {path.name}')
        migrations.append(Migration(
            version, match[2].replace('_', ' '), path.name,
            hashlib.sha256(content).hexdigest(), sql
        ))
    if not migrations:
        raise ValueError('Expected consecutive SQL migrations starting at V001')
    migrations.sort(key=lambda migration: migration.version)
    for expected, migration in enumerate(migrations, start=1):
        if 0 < migration.version < expected:
            raise ValueError(f'Duplicate migration version {migration.version}')
        if migration.version != expected:
            raise ValueError(f'Expected migration version {expected}, found {migration.version}')
    return migrations

# SQLite requires five arguments in this callback function, so preserve this method signature
def migration_permissions(action, first, second, database, source):
    # Only the runner may end the transaction or advance its bookkeeping.
    if action in (sqlite3.SQLITE_TRANSACTION, sqlite3.SQLITE_SAVEPOINT,
                  sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH, sqlite3.SQLITE_PRAGMA):
        return sqlite3.SQLITE_DENY
    if first == 'schema_history' and action != sqlite3.SQLITE_READ:
        return sqlite3.SQLITE_DENY
    # For ALTER TABLE, SQLite passes the database name first and the table name second.
    if action == sqlite3.SQLITE_ALTER_TABLE and second == 'schema_history':
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def execute_migration(db, migration):
    # executescript can implicitly commit. SQLite recognizes complete trigger bodies
    # and quoted semicolons, so only submit whole statements to execute().
    db.set_authorizer(migration_permissions)
    try:
        start = 0
        for end, char in enumerate(migration.sql, 1):
            if char == ';' and sqlite3.complete_statement(migration.sql[start:end]):
                db.execute(migration.sql[start:end])
                start = end
        if migration.sql[start:].strip():
            db.execute(migration.sql[start:])
    except sqlite3.Error as error:
        raise ValueError(f'{migration.filename}: {error}') from error
    finally:
        db.set_authorizer(None)


def schema(db):
    rows = db.execute("""SELECT name, sql FROM sqlite_schema
                         WHERE name NOT GLOB 'sqlite_*' AND name <> 'schema_history'""")
    return {name: ' '.join(sql.split()) for name, sql in rows}



def migrate(database, directory):
    migrations = discover(directory)
    with database.transaction(write=True) as db:
        current = db.execute('PRAGMA user_version').fetchone()[0]
        if not 0 <= current <= len(migrations):
            raise ValueError(f'Unsupported database version {current} or missing migration')
        history = db.execute("SELECT 1 FROM sqlite_schema WHERE name='schema_history'").fetchone()
        if not history:
            _bootstrap(db, current, migrations[0])
        _validate(db, current, migrations)
        for migration in migrations[current:]:
            start = perf_counter_ns()
            execute_migration(db, migration)
            elapsed = (perf_counter_ns() - start) // 1_000_000
            _record(db, migration, elapsed)
            db.execute(f'PRAGMA user_version = {migration.version}')

def _bootstrap(db, current, initial):
    if current == 1:
        with closing(sqlite3.connect(':memory:')) as reference:
            execute_migration(reference, initial)
            if schema(db) != schema(reference):
                raise ValueError('Existing schema differs from V001. Cannot baseline.')
    elif current != 0 or schema(db):
        raise ValueError('Cannot initialize an unrecognized database without schema history')
    db.execute(Path(__file__).with_name('schema_history.sql').read_text(encoding='utf-8'))
    if current == 1:
        _record(db, initial, 0, baseline=True)

def _validate(db, current, migrations):
    rows = db.execute('SELECT version, filename, checksum FROM schema_history ORDER BY version').fetchall()
    if [row[0] for row in rows] != list(range(1, current + 1)):
        raise ValueError('Schema history disagrees with PRAGMA user_version')
    for version, filename, checksum in rows:
        migration = migrations[version - 1]
        if migration.filename != filename or migration.checksum != checksum:
            raise ValueError(f'Applied migration renamed or modified: {filename}')

def _record(db, migration, elapsed, baseline=False):
    db.execute("""INSERT INTO schema_history
                  (version, description, filename, checksum, execution_time_ms, baseline)
                  VALUES (?, ?, ?, ?, ?, ?)""",
               (migration.version, migration.description, migration.filename,
                migration.checksum, elapsed, baseline))
