-- CONCURRENTLY keeps the table writable while the index is built
CREATE INDEX CONCURRENTLY IF NOT EXISTS orders_customer_id_idx
    ON orders (customer_id, id DESC);
