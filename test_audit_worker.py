import unittest,threading
from unittest.mock import patch
from audit_worker import AuditWorker
class WorkerTests(unittest.TestCase):
    def test_lifecycle(self):
        called=threading.Event()
        with patch('partition_reconcile.step'), patch('audit_worker.scrub',side_effect=lambda *a,**k:called.set()) as refresh:
            with AuditWorker(object(),interval=.01) as worker:
                self.assertTrue(called.wait(2))
            self.assertFalse(worker.thread.is_alive())
            self.assertIsNone(worker.error)
            self.assertIsNone(refresh.call_args.kwargs['budget'])
