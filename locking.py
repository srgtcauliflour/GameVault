"""Cross-platform process-level storage lock."""
import os,time
from contextlib import contextmanager
@contextmanager
def storage_lock(path,timeout=30):
    if timeout is not None and timeout<0:raise ValueError('timeout')
    deadline=None if timeout is None else time.monotonic()+timeout
    with open(path,'a+b') as f:
        if os.name=='nt':
            import msvcrt
            f.seek(0,2)
            if not f.tell():f.write(b'0');f.flush()
            while True:
                f.seek(0)
                try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1);break
                except OSError:
                    if deadline is not None and time.monotonic()>=deadline:raise TimeoutError('storage lock timeout')
                    time.sleep(.05)
            try:yield
            finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            while True:
                try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);break
                except BlockingIOError:
                    if deadline is not None and time.monotonic()>=deadline:raise TimeoutError('storage lock timeout')
                    time.sleep(.05)
            try:yield
            finally:fcntl.flock(f,fcntl.LOCK_UN)
