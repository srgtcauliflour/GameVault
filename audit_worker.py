"""Lifecycle-managed periodic audit worker."""
import threading
from chunk_inventory import refresh

class AuditWorker:
    def __init__(self,v,interval=30,budget=256):
        if interval<=0 or type(budget) is not int or not 1<=budget<=4096:raise ValueError('audit settings')
        self.v=v;self.interval=interval;self.budget=budget
        self.stop=threading.Event()
        self.error=None
        self.thread=threading.Thread(target=self.run,name='gamevault-audit',daemon=True)
    def run(self):
        while not self.stop.wait(self.interval):
            try:
                refresh(self.v,budget=self.budget)
                self.error=None
            except Exception as e:
                self.error=str(e)
    def __enter__(self):
        self.thread.start()
        return self
    def __exit__(self,*exc):
        self.stop.set()
        self.thread.join()
