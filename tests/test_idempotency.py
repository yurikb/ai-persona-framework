from persona_framework.persistence import idempotency


def test_dedup_within_ttl(runner):
    assert idempotency.check_and_set(runner.conn, "key", 60) is True
    assert idempotency.check_and_set(runner.conn, "key", 60) is False


def test_expired_key_allows_again(runner):
    assert idempotency.check_and_set(runner.conn, "k2", 0) is True
    assert idempotency.check_and_set(runner.conn, "k2", 0) is True