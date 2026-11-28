from datetime import datetime, timezone
from app.engine.model import Facts


def fetch_facts(c, customer, branch, cart, snapshot):
    month = datetime.now(timezone.utc).strftime('%Y-%m')
    relevant = snapshot.relevant_rules({u.sku for u in cart.units}, {u.category for u in cart.units})
    limits = {r.id: r.once_days for r in relevant if r.once_days is not None}
    if not limits and not any(r.nth_visit for r in relevant):
        return Facts(branch_id=branch, month=month)
    row = c.execute('''SELECT COALESCE((SELECT visits FROM customer_visits WHERE customer_id=%s AND month=%s),0)+1 AS visit_number,
        ARRAY(SELECT cl.offer_id FROM claims cl JOIN unnest(%s::text[],%s::int[]) AS lim(offer_id,days) USING(offer_id)
        WHERE cl.customer_id=%s AND ((cl.status='RESERVED' AND cl.expires_at>now()) OR
        (cl.status='CONFIRMED' AND cl.confirmed_at>now()-make_interval(days=>lim.days)))) AS blocked''',
        (customer,month,list(limits),list(limits.values()),customer)).fetchone()
    return Facts(visit_number=row['visit_number'],branch_id=branch,month=month,blocked_offers=frozenset(row['blocked']))
