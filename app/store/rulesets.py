import hashlib
import json
from psycopg.types.json import Jsonb
from app.engine.compile import compile_rules

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)

def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()

def insert_ruleset(c, rules):
    compile_rules(rules, 0)
    return c.execute("INSERT INTO rule_sets(version,rules,checksum) VALUES(nextval('rule_set_version_seq'),%s,%s) RETURNING version", (Jsonb(rules),digest(rules))).fetchone()['version']

def get_ruleset(c, version):
    return c.execute('SELECT * FROM rule_sets WHERE version=%s',(version,)).fetchone()

def current(c):
    return c.execute('SELECT r.* FROM rule_sets r JOIN ruleset_pointer p ON r.version=p.version WHERE p.id=1').fetchone()

def publish(c, version):
    if not get_ruleset(c,version):
        return False
    c.execute('INSERT INTO ruleset_pointer(id,version) VALUES(1,%s) ON CONFLICT(id) DO UPDATE SET version=EXCLUDED.version,updated_at=now()', (version,))
    c.execute('UPDATE rule_sets SET published_at=now() WHERE version=%s',(version,))
    c.execute("SELECT pg_notify('ruleset_published',%s)",(str(version),))
    return True
