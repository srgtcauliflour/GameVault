import unittest
from limits import DownloadBudget
class LimitTests(unittest.TestCase):
    def test_admission(self):
        b=DownloadBudget(8,10,2)
        self.assertFalse(b.acquire(9,100))
        self.assertTrue(b.acquire(6,100))
        self.assertFalse(b.acquire(5,100))
        self.assertTrue(b.acquire(4,100))
        self.assertFalse(b.acquire(1,100))
        b.release(6);b.release(4)
        self.assertFalse(b.acquire(8,7))
        self.assertTrue(b.acquire(8,100))
