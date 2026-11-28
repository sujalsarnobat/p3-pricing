from datetime import datetime, timezone
from uuid import UUID, uuid4
from fastapi import APIRouter, HTTPException
from app.config import CLAIM_TTL_SECONDS
from app.engine.model import Facts, build_cart
from app.engine.price import price, DEFAULT_MAX_NODES
from app.ruleset_cache import cache
from app.store.db import pool
from app.store.quotes import get_quote, save_quote
from app.store.claims import claim, applied_offers

router = APIRouter()

class LostOffers(Exception):
    def __init__(self, offers):
        self.offers = offers


def response(c, redemption):
    final = get_quote(c, redemption['final_quote_id'])
    original = get_quote(c, redemption['quote_id'])
    lost = sorted(set(final['facts'].get('blocked_offers', []))-set(original['facts'].get('blocked_offers', [])))
    return {**redemption, 'redemption_id':redemption['id'], 'quote':final, 'lost_offers':lost}


@router.post('/quotes/{quote_id}/redeem')
def redeem(quote_id: UUID):
    with pool.connection() as c:
        original = get_quote(c, quote_id)
    if original is None:
        raise HTTPException(404,'Quote not found')
    snapshot = cache.get(original['version'])
    if snapshot is None:
        raise HTTPException(503,'Historical ruleset unavailable')
    excluded = set()
    for _ in range(len(snapshot.offer_ids)+1):
        try:
            with pool.connection() as c:
                # Lock original quote to serialize duplicate requests, not other customers.
                c.execute('SELECT id FROM quotes WHERE id=%s FOR UPDATE',(quote_id,))
                existing = c.execute('SELECT * FROM redemptions WHERE quote_id=%s',(quote_id,)).fetchone()
                if existing:
                    return response(c,existing)
                current = original
                if excluded:
                    facts = Facts.from_dict(original['facts'])
                    updated = {**facts.to_dict(),'blocked_offers':sorted(facts.blocked_offers | excluded),
                               'search_max_nodes':original['facts'].get('search_max_nodes',DEFAULT_MAX_NODES)}
                    result = price(build_cart(original['cart']),snapshot,Facts.from_dict(updated),updated['search_max_nodes'])
                    current = save_quote(c,original['customer_id'],original['branch_id'],snapshot.version,original['cart'],updated,result,quote_id)
                row = c.execute('''INSERT INTO redemptions(id,quote_id,final_quote_id,customer_id,status,expires_at)
                    VALUES(%s,%s,%s,%s,'RESERVED',now()+make_interval(secs=>%s)) RETURNING *''',
                    (uuid4(),quote_id,current['id'],original['customer_id'],CLAIM_TTL_SECONDS)).fetchone()
                offers = applied_offers(current,snapshot)
                lost = [o for o in sorted(offers) if not claim(c,original['customer_id'],o,offers[o],row['id'])]
                if lost:
                    raise LostOffers(lost)  # rollback every claim and the tentative quote
                return response(c,row)
        except LostOffers as exc:
            excluded.update(exc.offers)
    raise HTTPException(409,'CLAIM_LOST')


@router.post('/redemptions/{redemption_id}/confirm')
def confirm(redemption_id: UUID):
    with pool.connection() as c:
        row = c.execute('SELECT * FROM redemptions WHERE id=%s FOR UPDATE',(redemption_id,)).fetchone()
        if row is None:
            raise HTTPException(404,'Redemption not found')
        if row['status']=='CONFIRMED':
            return response(c,row)
        if row['status']!='RESERVED' or row['expires_at']<=datetime.now(timezone.utc):
            raise HTTPException(409,'CLAIM_LOST')
        final = get_quote(c,row['final_quote_id'])
        # Compile historical version on this connection to avoid nested pool acquisition.
        from app.engine.compile import compile_rules
        raw = c.execute('SELECT rules FROM rule_sets WHERE version=%s',(final['version'],)).fetchone()
        expected = applied_offers(final,compile_rules(raw['rules'],final['version']))
        changed = c.execute("""UPDATE claims SET status='CONFIRMED',confirmed_at=now()
            WHERE redemption_id=%s AND status='RESERVED' AND expires_at>now() RETURNING offer_id""",(redemption_id,)).fetchall()
        if {x['offer_id'] for x in changed} != set(expected):
            raise HTTPException(409,'CLAIM_LOST')
        row = c.execute("UPDATE redemptions SET status='CONFIRMED',confirmed_at=now() WHERE id=%s RETURNING *",(redemption_id,)).fetchone()
        month = datetime.now(timezone.utc).strftime('%Y-%m')
        c.execute('''INSERT INTO customer_visits(customer_id,month,visits) VALUES(%s,%s,1)
            ON CONFLICT(customer_id,month) DO UPDATE SET visits=customer_visits.visits+1''',(row['customer_id'],month))
        return response(c,row)


@router.post('/redemptions/{redemption_id}/release')
def release(redemption_id: UUID):
    with pool.connection() as c:
        row = c.execute('SELECT * FROM redemptions WHERE id=%s FOR UPDATE',(redemption_id,)).fetchone()
        if row is None:
            raise HTTPException(404,'Redemption not found')
        if row['status']=='RELEASED':
            return response(c,row)
        if row['status']!='RESERVED':
            raise HTTPException(409,'CLAIM_LOST')
        c.execute("UPDATE claims SET status='RELEASED' WHERE redemption_id=%s AND status='RESERVED'",(redemption_id,))
        row = c.execute("UPDATE redemptions SET status='RELEASED',released_at=now() WHERE id=%s RETURNING *",(redemption_id,)).fetchone()
        return response(c,row)
