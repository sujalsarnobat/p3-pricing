"""Bounded per-process memoization at the API boundary, not inside the engine.

Only persisted immutable ruleset versions may be supplied by the quotes API.
Customer facts are fetched on every request; quotes themselves are never cached.
"""
from collections import OrderedDict
from threading import Lock
import json
from app.engine.price import price


class PricingCache:
    def __init__(self, max_entries=128):
        if max_entries < 0:
            raise ValueError('max_entries must be non-negative')
        self.max_entries = max_entries
        self._entries = OrderedDict()
        self._lock = Lock()

    def evaluate(self, cart, snapshot, facts, max_nodes):
        # Versions are unique immutable rows in the service database. Include
        # every other pure-engine input; line order and IDs are significant.
        key = (snapshot.version, cart.lines, facts, max_nodes)
        if self.max_entries:
            with self._lock:
                payload = self._entries.get(key)
                if payload is not None:
                    self._entries.move_to_end(key)
            if payload is not None:
                return json.loads(payload), True
        result = price(cart, snapshot, facts, max_nodes)
        if self.max_entries:
            payload = json.dumps(result, separators=(',', ':'), ensure_ascii=False)
            with self._lock:
                self._entries[key] = payload
                self._entries.move_to_end(key)
                while len(self._entries) > self.max_entries:
                    self._entries.popitem(last=False)
        return result, False
