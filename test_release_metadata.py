import unittest
from release_metadata import validate,resolve
A='a'*64;B='b'*64;C='c'*64
def claim(rid,parent=None,kind='rom-hack'):
    return validate(dict(version=1,release_id=rid,parent_release_id=parent,kind=kind,video_standard='not-applicable',languages=['en'],creator='Demo',release_version='1'))
class MetadataTests(unittest.TestCase):
    def test_ancestry(self):
        cat={'releases':{A:{},B:{},C:{}}}
        rows=[claim(B,A),claim(C,B)]
        self.assertEqual(resolve(cat,rows)['root_release_ids'][C],A)
        self.assertEqual(resolve(cat,rows),resolve(cat,list(reversed(rows))))
    def test_conflict_and_cycle(self):
        cat={'releases':{A:{},B:{},C:{}}}
        self.assertEqual(resolve(cat,[claim(B,A),claim(B,C)])['conflicts'],[B])
        self.assertEqual(resolve(cat,[claim(A,B),claim(B,A)])['cycles'],[A,B])
        self.assertIsNone(resolve(cat,[claim(A,B),claim(B,A)])['root_release_ids'][A])
    def test_unknown(self):
        c=claim(B,A)
        self.assertEqual(resolve({'releases':{B:{}}},[c])['unresolved'],[c['id']])
        with self.assertRaises(ValueError):claim(A,A)
