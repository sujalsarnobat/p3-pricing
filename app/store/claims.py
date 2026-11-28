from app.config import CLAIM_TTL_SECONDS


def applied_offers(quote, snapshot):
    applied = {x['rule'] for x in quote['result']['trace']['applied']}
    return {r.id:r.once_days for r in snapshot.rules if r.id in applied and r.once_days is not None}


def claim(c, customer, offer, days, redemption_id):
    return c.execute('''INSERT INTO claims(customer_id,offer_id,status,redemption_id,reserved_at,expires_at)
        VALUES(%s,%s,'RESERVED',%s,now(),now()+make_interval(secs=>%s))
        ON CONFLICT(customer_id,offer_id) DO UPDATE SET status='RESERVED',redemption_id=EXCLUDED.redemption_id,
        reserved_at=now(),expires_at=EXCLUDED.expires_at,confirmed_at=NULL
        WHERE claims.status='RELEASED' OR (claims.status='RESERVED' AND claims.expires_at<=now())
        OR (claims.status='CONFIRMED' AND claims.confirmed_at<=now()-make_interval(days=>%s))
        RETURNING redemption_id''',(customer,offer,redemption_id,CLAIM_TTL_SECONDS,days)).fetchone() is not None
