"""Bounded opt-in process-local query embedding cache; no disk or plaintext query keys."""
from collections import OrderedDict
from concurrent.futures import Future
from hashlib import blake2b
from threading import Lock
from time import monotonic
import os
import secrets

from scripts.personal_postgres import vector_literal

class EmbeddingCache:
    def __init__(self, limit=128, ttl=300, clock=monotonic):
        if type(limit) is not int or not 1<=limit<=4096 or not 0<ttl<=3600:
            raise ValueError("invalid cache bounds")
        self.limit=limit
        self.ttl=ttl
        self.clock=clock
        self._salt=secrets.token_bytes(32)
        self._items=OrderedDict()
        self._lock=Lock()
        self._inflight={}

    def _key(self, scope, query):
        # Length-prefixed fields avoid ambiguous concatenation. Secret values are not retained.
        h=blake2b(key=self._salt,digest_size=32)
        for value in (*scope, query):
            field=str(value).encode("utf-8")
            h.update(len(field).to_bytes(8,"big"))
            h.update(field)
        return h.digest()

    def _purge(self, now):
        for key in list(self._items):
            if self._items[key][0] <= now:
                del self._items[key]

    def get(self, scope, query):
        key=self._key(scope,query)
        with self._lock:
            self._purge(self.clock())
            item=self._items.get(key)
            if item is None:
                return None
            self._items.move_to_end(key)
            return list(item[1])

    def put(self, scope, query, vector):
        vector_literal(vector)  # reject incorrect dimensions, non-finite, zero
        key=self._key(scope,query)
        with self._lock:
            now=self.clock()
            self._purge(now)
            self._items[key]=(now+self.ttl,tuple(vector))
            self._items.move_to_end(key)
            while len(self._items)>self.limit:
                self._items.popitem(last=False)

    def resolve(self, queries, scope, fetch):
        # Claim all missing keys atomically; perform owned fetches before waiting
        # for other owners so overlapping batches cannot deadlock each other.
        values={}
        owned={}
        waiting={}
        hits=0
        scope=tuple(scope)
        with self._lock:
            self._purge(self.clock())
            for query in dict.fromkeys(queries):
                key=self._key(scope,query)
                item=self._items.get(key)
                if item is not None:
                    self._items.move_to_end(key)
                    values[query]=list(item[1])
                    hits+=1
                elif key in self._inflight:
                    waiting[query]=self._inflight[key]
                else:
                    future=Future()
                    self._inflight[key]=future
                    owned[query]=(key,future)
        if owned:
            try:
                missing=list(owned)
                vectors=fetch(missing)
                if len(vectors)!=len(missing):
                    raise ValueError("Embedding count mismatch")
                for value in vectors:
                    vector_literal(value)
                for query,value in zip(missing,vectors):
                    self.put(scope,query,value)
                    values[query]=list(value)
                    key,future=owned[query]
                    with self._lock:
                        future.set_result(tuple(value))
                        self._inflight.pop(key,None)
            except BaseException as exc:
                with self._lock:
                    for key,future in owned.values():
                        if not future.done():
                            future.set_exception(exc)
                        if self._inflight.get(key) is future:
                            self._inflight.pop(key,None)
                raise
        for query,future in waiting.items():
            values[query]=list(future.result(timeout=30))
            hits+=1
        return [list(values[q]) for q in queries], hits, int(bool(owned))


def scope():
    # Partition by personal DB identity, provider endpoint, credential and model.
    # Key material is used only for the digest; never logged or returned.
    return ("text-embedding-3-small", *(os.getenv(k,"") for k in (
        "DB_HOST","DB_PORT","DB_NAME","DB_USER","DB_SCHEMA",
        "OPENAI_BASE_URL","OPENAI_API_BASE","OPENAI_API_KEY","OPENAI_ORGANIZATION","OPENAI_PROJECT")))

CACHE=EmbeddingCache()
