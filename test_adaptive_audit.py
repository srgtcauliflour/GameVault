import unittest
from storage_audit import adaptive_budget
class AdaptiveAuditTests(unittest.TestCase):
    def test_budget(self):
        self.assertEqual(adaptive_budget(100,0),0)
        self.assertEqual(adaptive_budget(100,10),10)
        self.assertEqual(adaptive_budget(1000000,100000),834)
        self.assertEqual(adaptive_budget(100000000,100000000),4096)
