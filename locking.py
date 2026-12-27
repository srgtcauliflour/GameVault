"""Cross-platform process-level storage lock."""
import os,time
from contextlib import contextmanager
@contextmanager
def storage_lock(path):
    with open(path,'a+b') as f:
        if os.name=='nt':
            import msvcrt
            f.seek(0,2)
            if not f.tell():f.write(b'0');f.flush()
            deadline=time.monotonic()+30
            while True:
                f.seek(0)
                try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1);break
                except OSError:
                    if time.monotonic()>=deadline:raise
                    time.sleep(.05)
            try:yield
            finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX)
            try:yield
            finally:fcntl.flock(f,fcntl.LOCK_UN)
