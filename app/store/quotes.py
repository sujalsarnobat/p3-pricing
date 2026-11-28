from uuid import uuid4
from psycopg.types.json import Jsonb
from app.store.rulesets import digest

def save_quote(c, customer_id, branch_id, version, cart, facts, result, parent_quote_id=None):
    quote_id, result_hash = uuid4(), digest(result)
    # The payload is already in memory. Fetch only the DB-generated timestamp.
    row = c.execute('''INSERT INTO quotes(id,parent_quote_id,customer_id,branch_id,version,cart,facts,result,result_hash,total) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING created_at''', (quote_id,parent_quote_id,customer_id,branch_id,version,Jsonb(cart),Jsonb(facts),Jsonb(result),result_hash,result['total'])).fetchone()
    return {'id': quote_id, 'parent_quote_id': parent_quote_id, 'customer_id': customer_id,
            'branch_id': branch_id, 'version': version, 'cart': cart, 'facts': facts,
            'result': result, 'result_hash': result_hash, 'total': result['total'],
            'created_at': row['created_at']}

def get_quote(c, quote_id):
    return c.execute('SELECT * FROM quotes WHERE id=%s',(quote_id,)).fetchone()


def simulation_quotes(c, quote_ids=None, last_n=None):
    if quote_ids is None:
        return c.execute('SELECT * FROM quotes ORDER BY created_at DESC, id DESC LIMIT %s',
                         (last_n,)).fetchall()
    rows = c.execute('SELECT * FROM quotes WHERE id = ANY(%s)', (quote_ids,)).fetchall()
    by_id = {row['id']: row for row in rows}
    return [by_id[qid] for qid in quote_ids if qid in by_id]
