import unittest
from simulation import simulate
class SimulationTests(unittest.TestCase):
    def test_seeded_recovery(self):
        r=simulate(100)
        self.assertEqual(r['rejoined']['available'],64)
        self.assertEqual(r['rejoined']['at_target'],64)
        self.assertFalse(r['archive_used'])
        self.assertEqual(r,simulate(100))
