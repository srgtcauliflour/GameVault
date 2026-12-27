"""Thread-safe temporary download admission control."""
import threading
class DownloadBudget:
    def __init__(self,max_file,total,slots):
        if min(max_file,total,slots)<=0:raise ValueError('invalid limits')
        self.max_file=max_file;self.total=total;self.slots=slots;self.used=0;self.active=0;self.lock=threading.Lock()
    def acquire(self,size,free):
        with self.lock:
            if size<=0 or size>self.max_file or self.used+size>min(self.total,free) or self.active>=self.slots:return False
            self.used+=size;self.active+=1;return True
    def release(self,size):
        with self.lock:self.used-=size;self.active-=1
