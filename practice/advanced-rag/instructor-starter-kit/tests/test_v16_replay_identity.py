from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
import pytest
from agentic.agents import RunCtx, restore_vectors, retrieval_embeddings


def test_embedding_replay_exact_identity():
    record = {"queries": ["a", "b"], "vectors": [[1.0], [2.0]]}
    assert restore_vectors(record, ["b", "a"]) == [[2.0], [1.0]]
    with pytest.raises(ValueError):
        restore_vectors(record, ["new", "b"])
    with pytest.raises(ValueError):
        restore_vectors({"queries": ["a", "a"], "vectors": [[1], [2]]}, ["a"])


def test_recovery_does_not_request_new_paid_vector():
    def forbidden(_):
        pytest.fail("unexpected embedding request")
    ctx = SimpleNamespace(batched=SimpleNamespace(cache={"old": [1]}), strategy="hybrid", vectors=forbidden)
    assert retrieval_embeddings(ctx, {"query": "new", "replan_of": "t1"}) is None
    ctx.strategy = "baseline"
    with pytest.raises(ValueError):
        retrieval_embeddings(ctx, {"query": "new", "replan_of": "t1"})


def test_parallel_events_unique_order():
    calls = []
    store = SimpleNamespace(put_event=lambda thread, attempt, seq, node, payload: calls.append(seq))
    ctx = RunCtx(store=store, backend=None, tools=None, harness=None, thread_id="test", owner="test")
    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(lambda n: ctx.event("test", {"n": n}), range(100)))
    assert calls == list(range(1, 101))
