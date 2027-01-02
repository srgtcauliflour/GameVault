"""Opt-in lifecycle-managed packed audit worker."""
import threading,math
from pack_audit import step
class PackedWorker:
    def __init__(self,store,interval=30,budget=64):
        if not math.isfinite(interval) or interval<=0 or type(budget) is not int or not 1<=budget<=4096:raise ValueError('audit settings')
        self.store=store;self.interval=interval;self.budget=budget
        self.stop=threading.Event();self.error=None;self.last=None
        self.thread=threading.Thread(target=self.run,name='gamevault-packed-audit',daemon=True)
    def run(self):
        while not self.stop.wait(self.interval):
            try:self.last=step(self.store,self.stop,self.budget);self.error=None
            except Exception as e:self.error=str(e)
    def __enter__(self):
        self.thread.start();return self
    def __exit__(self,*exc):
        self.stop.set();self.thread.join()
