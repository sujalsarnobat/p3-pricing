"""Read-only what-if evaluation using the facts captured with each quote."""
from uuid import UUID

from app.engine.model import Facts, ValidationFailure, build_cart
from app.engine.price import DEFAULT_MAX_NODES, price

MAX_QUOTES = 200


def parse_request(body):
    """Validate mutually exclusive selectors; return normalized quote IDs."""
    if ('rules' in body) == ('version' in body):
        raise ValidationFailure(['Provide exactly one of rules or version'])
    if 'version' in body and (type(body['version']) is not int or body['version'] < 1):
        raise ValidationFailure(['version must be a positive integer'])
    if ('quote_ids' in body) == ('last_n' in body):
        raise ValidationFailure(['Provide exactly one of quote_ids or last_n'])
    if 'last_n' in body:
        n = body['last_n']
        if type(n) is not int or not 1 <= n <= MAX_QUOTES:
            raise ValidationFailure([f'last_n must be an integer from 1 to {MAX_QUOTES}'])
        return None
    raw = body['quote_ids']
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_QUOTES:
        raise ValidationFailure([f'quote_ids must contain 1 to {MAX_QUOTES} UUIDs'])
    try:
        ids = [UUID(x) for x in raw if isinstance(x, str)]
    except ValueError:
        raise ValidationFailure(['quote_ids must contain valid UUID strings']) from None
    if len(ids) != len(raw) or len(set(ids)) != len(ids):
        raise ValidationFailure(['quote_ids must contain unique UUID strings'])
    return ids


def simulate_quotes(rows, snapshot):
    """Compare stored totals with new totals; positive delta means higher price."""
    results = []
    for row in rows:
        result = price(build_cart(row['cart']), snapshot, Facts.from_dict(row['facts']),
                       row['facts'].get('search_max_nodes', DEFAULT_MAX_NODES))
        old = row['total']
        new = result['total']
        results.append({'quote_id': str(row['id']), 'original_version': row['version'],
                        'old_total': old, 'new_total': new, 'delta': new - old,
                        'truncated': result['trace']['search']['truncated']})
    old_total = sum(r['old_total'] for r in results)
    new_total = sum(r['new_total'] for r in results)
    return {'version': snapshot.version, 'quotes': results,
            'aggregate': {'count': len(results), 'old_total': old_total,
                          'new_total': new_total, 'delta': new_total - old_total,
                          'increased': sum(r['delta'] > 0 for r in results),
                          'decreased': sum(r['delta'] < 0 for r in results),
                          'unchanged': sum(r['delta'] == 0 for r in results),
                          'truncated': sum(r['truncated'] for r in results)}}
