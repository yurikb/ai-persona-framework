from persona_framework.persistence.atomic import atomic_write


def test_atomic_write_and_backup(tmp_path):
    path = tmp_path / "state.txt"
    atomic_write(str(path), "hello")
    assert path.read_text(encoding="utf-8") == "hello"

    atomic_write(str(path), "world")
    assert path.read_text(encoding="utf-8") == "world"
    assert (tmp_path / "state.txt.bak").read_text(encoding="utf-8") == "hello"


def test_stale_lock_reclaimed(tmp_path):
    import os
    import time

    from persona_framework.persistence.locks import file_lock

    lock_path = f"{tmp_path / 'res'}.lock"
    with open(lock_path, "w", encoding="utf-8") as handle:
        handle.write("stale")
    old = time.time() - 10_000
    os.utime(lock_path, (old, old))

    with file_lock(str(tmp_path / "res"), timeout=1.0, stale_after=60.0):
        pass  # acquired after reclaiming the stale lock
    assert not os.path.exists(lock_path)