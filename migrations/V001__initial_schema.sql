CREATE TABLE product (
    id INTEGER PRIMARY KEY,
    category_id INTEGER NOT NULL,
    group_id INTEGER NOT NULL,
    tcgplayer_id INTEGER NOT NULL,
    variant TEXT NOT NULL,
    name TEXT NOT NULL,
    search TEXT,
    failed INTEGER NOT NULL DEFAULT 0,
    UNIQUE(category_id, group_id, tcgplayer_id, variant)
);

CREATE TABLE inventory_match (
    sheet TEXT NOT NULL,
    item TEXT NOT NULL,
    product_id INTEGER REFERENCES product(id),
    sku TEXT,
    PRIMARY KEY(sheet, item),
    CHECK ((product_id IS NULL) <> (sku IS NULL))
);

CREATE TABLE price_history (
    product_id INTEGER NOT NULL REFERENCES product(id),
    checked_ms INTEGER NOT NULL,
    low_cents INTEGER,
    market_cents INTEGER,
    mid_cents INTEGER,
    PRIMARY KEY(product_id, checked_ms)
);
