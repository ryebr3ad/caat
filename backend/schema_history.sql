CREATE TABLE schema_history (
    version INTEGER PRIMARY KEY,
    description TEXT NOT NULL,
    filename TEXT NOT NULL UNIQUE,
    checksum TEXT NOT NULL,
    installed_on TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    execution_time_ms INTEGER NOT NULL,
    baseline INTEGER NOT NULL DEFAULT 0 CHECK (baseline IN (0, 1))
);
