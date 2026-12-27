import unittest
from churn import simulate
class ChurnTests(unittest.TestCase):
    def test_paired(self):
        r=simulate(100,100,3)
        self.assertEqual(r,simulate(100,100,3))
        for row in r['rows']:
            self.assertLessEqual(row['losses'][10],row['losses'][5])
            self.assertGreaterEqual(row['complete_trials'][10],row['complete_trials'][5])
