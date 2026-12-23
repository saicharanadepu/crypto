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
