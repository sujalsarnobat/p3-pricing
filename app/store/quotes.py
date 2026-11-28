from uuid import uuid4
from psycopg.types.json import Jsonb
from app.store.rulesets import digest

def save_quote(c, customer_id, branch_id, version, cart, facts, result, parent_quote_id=None):
    return c.execute('''INSERT INTO quotes(id,parent_quote_id,customer_id,branch_id,version,cart,facts,result,result_hash,total) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *''', (uuid4(),parent_quote_id,customer_id,branch_id,version,Jsonb(cart),Jsonb(facts),Jsonb(result),digest(result),result['total'])).fetchone()

def get_quote(c, quote_id):
    return c.execute('SELECT * FROM quotes WHERE id=%s',(quote_id,)).fetchone()
