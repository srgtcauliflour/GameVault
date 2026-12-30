"""Lifecycle-managed periodic audit worker."""
import threading
from storage_audit import scrub

class AuditWorker:
    def __init__(self,v,interval=30,budget=None):
        if interval<=0 or (budget is not None and (type(budget) is not int or not 1<=budget<=4096)):raise ValueError('audit settings')
        self.v=v;self.interval=interval;self.budget=budget
        self.stop=threading.Event()
        self.error=None
        self.thread=threading.Thread(target=self.run,name='gamevault-audit',daemon=True)
    def run(self):
        while not self.stop.wait(self.interval):
            try:
                scrub(self.v,self.stop,budget=self.budget)
                from partition_reconcile import step
                step(self.v,self.stop)
                self.error=None
            except Exception as e:
                self.error=str(e)
    def __enter__(self):
        self.thread.start()
        return self
    def __exit__(self,*exc):
        self.stop.set()
        self.thread.join()
