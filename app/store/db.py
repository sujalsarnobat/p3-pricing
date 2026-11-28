from psycopg_pool import ConnectionPool
from psycopg.rows import dict_row
from app.config import DATABASE_URL

pool = ConnectionPool(DATABASE_URL, min_size=1, max_size=10, open=False, kwargs={'row_factory': dict_row})
SCHEMA = '''
CREATE SEQUENCE IF NOT EXISTS rule_set_version_seq;
CREATE TABLE IF NOT EXISTS rule_sets(version INT PRIMARY KEY, rules JSONB NOT NULL, checksum TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), published_at TIMESTAMPTZ);
CREATE TABLE IF NOT EXISTS ruleset_pointer(id INT PRIMARY KEY CHECK(id=1), version INT NOT NULL REFERENCES rule_sets(version), updated_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS quotes(id UUID PRIMARY KEY, parent_quote_id UUID REFERENCES quotes(id), customer_id TEXT NOT NULL, branch_id TEXT NOT NULL, version INT NOT NULL REFERENCES rule_sets(version), cart JSONB NOT NULL, facts JSONB NOT NULL, result JSONB NOT NULL, result_hash TEXT NOT NULL, total BIGINT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS quotes_customer_idx ON quotes(customer_id, created_at);
CREATE TABLE IF NOT EXISTS customer_visits(customer_id TEXT NOT NULL, month TEXT NOT NULL, visits INT NOT NULL DEFAULT 0, PRIMARY KEY(customer_id,month));
CREATE TABLE IF NOT EXISTS redemptions(id UUID PRIMARY KEY, quote_id UUID NOT NULL UNIQUE REFERENCES quotes(id), final_quote_id UUID NOT NULL REFERENCES quotes(id), customer_id TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('RESERVED','CONFIRMED','RELEASED','EXPIRED')), expires_at TIMESTAMPTZ NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), confirmed_at TIMESTAMPTZ, released_at TIMESTAMPTZ);
CREATE TABLE IF NOT EXISTS claims(customer_id TEXT NOT NULL, offer_id TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('RESERVED','CONFIRMED','RELEASED')), redemption_id UUID NOT NULL REFERENCES redemptions(id) DEFERRABLE INITIALLY DEFERRED, reserved_at TIMESTAMPTZ NOT NULL DEFAULT now(), expires_at TIMESTAMPTZ NOT NULL, confirmed_at TIMESTAMPTZ, PRIMARY KEY(customer_id,offer_id));
'''
def migrate():
    from app.store.rulesets import insert_ruleset, publish
    import json
    from pathlib import Path
    with pool.connection() as c:
        c.execute('SELECT pg_advisory_xact_lock(20261128)')
        c.execute(SCHEMA)
        if not c.execute('SELECT 1 FROM ruleset_pointer').fetchone():
            row = c.execute('SELECT version FROM rule_sets ORDER BY version LIMIT 1').fetchone()
            if row is None:
                raw = json.loads((Path(__file__).resolve().parents[2]/'seed/ruleset_v1.json').read_text())
                version = insert_ruleset(c, raw['rules'])
            else:
                version = row['version']
            publish(c, version)
