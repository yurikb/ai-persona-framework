"""File-based lock with stale-lock detection."""

import os
import time
from contextlib import contextmanager

from ..domain.errors import PersistenceError


@contextmanager
def file_lock(path: str, timeout: float = 30.0, stale_after: float = 120.0):
    lock_path = f"{path}.lock"
    started = time.time()
    fd = None
    while True:
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:
                age = time.time() - os.path.getmtime(lock_path)
                if age > stale_after:
                    try:
                        os.remove(lock_path)
                    except OSError:
                        pass
                    continue
            except FileNotFoundError:
                continue
            if time.time() - started > timeout:
                raise PersistenceError(f"could not acquire lock {lock_path}")
            time.sleep(0.05)
    try:
        yield
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            os.remove(lock_path)
        except OSError:
            pass