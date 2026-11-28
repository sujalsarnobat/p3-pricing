"""Reproduce a persisted quote using its historical inputs, not live facts."""
import hashlib
import json
from app.engine.model import Facts, build_cart
from app.engine.price import price, DEFAULT_MAX_NODES


def digest(value):
    data = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(data.encode()).hexdigest()


def replay_quote(row, snapshot):
    if snapshot.version != row['version']:
        raise ValueError('Replay requires the original ruleset version')
    facts = Facts.from_dict(row['facts'])
    result = price(build_cart(row['cart']), snapshot, facts,
                   row['facts'].get('search_max_nodes', DEFAULT_MAX_NODES))
    replay_hash = digest(result)
    return {'match': replay_hash == row['result_hash'],
            'stored_hash': row['result_hash'], 'replay_hash': replay_hash,
            'replay': result}
