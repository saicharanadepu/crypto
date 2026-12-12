from worker_performance import measure_cycle

def test_measure_cycle():
    def fetch(step, asset):
        return (step, asset)
    def cycle(conn, fetch):
        assert fetch(180,"BTC")== (180,"BTC")
        fetch(180,"BTC")
        fetch(60,"ETH")
        return {"processed":3}, {}
    result, metrics = measure_cycle(None,fetch,cycle=cycle)
    assert result == ({"processed":3},{})
    assert metrics["provider_calls"] == 3
    assert metrics["calls_by_scope"] == {"BTC:180":2,"ETH:60":1}
    assert metrics["seconds"] >= 0
    assert metrics["python_peak_bytes"] >= 0
    assert metrics["process_lifetime_peak_rss_bytes"] > 0


def test_cycle_rss_and_owned_trace(monkeypatch):
    import tracemalloc
    import worker_performance as profiler
    assert not tracemalloc.is_tracing()
    samples = iter([1000, 1250])
    monkeypatch.setattr(profiler, "current_rss_bytes", lambda: next(samples))
    _, metrics = measure_cycle(None, None, cycle=lambda conn, fetch: bytearray(65536))
    assert metrics["rss_before_bytes"] == 1000
    assert metrics["rss_after_bytes"] == 1250
    assert metrics["rss_delta_bytes"] == 250
    assert metrics["python_peak_scope"] == "cycle"
    assert metrics["python_cycle_peak_growth_bytes"] >= 65536
    assert not tracemalloc.is_tracing()


def test_external_trace_preserved(monkeypatch):
    import tracemalloc
    import worker_performance as profiler
    monkeypatch.setattr(profiler, "current_rss_bytes", lambda: None)
    tracemalloc.start()
    try:
        _, metrics = measure_cycle(None, None, cycle=lambda conn, fetch: None)
        assert metrics["python_peak_scope"] == "existing_trace"
        assert metrics["python_cycle_peak_growth_bytes"] is None
        assert metrics["rss_delta_bytes"] is None
        assert tracemalloc.is_tracing()
    finally:
        tracemalloc.stop()


def test_trace_cleanup_on_failure():
    import pytest
    import tracemalloc
    def fail(conn, fetch):
        raise RuntimeError("cycle failed")
    with pytest.raises(RuntimeError, match="cycle failed"):
        measure_cycle(None, None, cycle=fail)
    assert not tracemalloc.is_tracing()
