import unittest
from policy import contribution,MIN_STORAGE,MIN_POPULATED,population_candidates,replica_target
class PolicyTests(unittest.TestCase):
    def test_small_catalogue(self):
        sizes={'a':10,'b':20}
        self.assertFalse(contribution(sizes,{'a':10},MIN_STORAGE)['eligible'])
        self.assertTrue(contribution(sizes,sizes,MIN_STORAGE)['eligible'])
        self.assertFalse(contribution(sizes,sizes,MIN_STORAGE-1)['eligible'])
    def test_large_catalogue(self):
        sizes={'a':MIN_STORAGE,'b':1}
        self.assertTrue(contribution(sizes,{'a':MIN_STORAGE},MIN_STORAGE)['eligible'])
        self.assertFalse(contribution(sizes,{'fake':MIN_STORAGE},MIN_STORAGE)['eligible'])
    def test_candidates(self):
        self.assertEqual(population_candidates({'a':1,'b':2},{'a':1},{'b':2}),['b'])
        self.assertEqual([replica_target(r) for r in ('healthy','at-risk','critical')],[10,15,20])

    def test_one_gb_threshold(self):
        sizes={'a':MIN_POPULATED,'b':MIN_POPULATED}
        self.assertTrue(contribution(sizes,{'a':MIN_POPULATED},MIN_STORAGE)['eligible'])
        self.assertFalse(contribution(sizes,{'a':MIN_POPULATED-1},MIN_STORAGE)['eligible'])
        self.assertFalse(contribution(sizes,{'a':MIN_POPULATED},MIN_STORAGE-1)['eligible'])
