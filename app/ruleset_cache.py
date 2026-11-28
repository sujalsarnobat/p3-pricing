from collections import OrderedDict
from threading import Event, Lock, Thread
import logging
import psycopg
from app.config import DATABASE_URL
from app.engine.compile import compile_rules
from app.store.db import pool
from app.store import rulesets

class RuleSetCache:
    def __init__(self):
        self.current = None
        self._lock = Lock()
        self._history = OrderedDict()
        self._stop = Event()
        self._thread = None

    def get(self, version):
        with self._lock:
            if version in self._history:
                self._history.move_to_end(version)
                return self._history[version]
            with pool.connection() as c:
                row = rulesets.get_ruleset(c, version)
            if row is None:
                return None
            snap = compile_rules(row['rules'], version)
            self._history[version] = snap
            if len(self._history)>16:
                self._history.popitem(last=False)
            return snap

    def refresh(self):
        with pool.connection() as c:
            row = c.execute('SELECT version FROM ruleset_pointer WHERE id=1').fetchone()
        if row and (self.current is None or self.current.version != row['version']):
            self.current = self.get(row['version'])

    def start(self):
        self.refresh()
        self._stop.clear()
        self._thread = Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        while not self._stop.is_set():
            try:
                with psycopg.connect(DATABASE_URL, autocommit=True, connect_timeout=3) as conn:
                    conn.execute('LISTEN ruleset_published')
                    while not self._stop.is_set():
                        self.refresh()
                        for _ in conn.notifies(timeout=.25, stop_after=1):
                            pass
            except Exception:
                logging.exception('Snapshot refresh failed; retaining last snapshot')
                self._stop.wait(.25)

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

cache = RuleSetCache()
