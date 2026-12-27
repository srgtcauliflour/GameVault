import unittest
from catalogue import project
from vault import H
def record(i,region='USA',revision='1',data=b'a',title='Demo'):
    h=H(data)
    return dict(id=str(i),game=dict(title=title,platform='GBA',region=region,revision=revision),file=dict(sha256=h,size=len(data),chunks=[h]),rights='authorized')
class CatalogueTests(unittest.TestCase):
    def test_duplicates_and_regions(self):
        rows=[record(1),record(2,title=' DEMO '),record(3,region='Europe'),record(4,data=b'b'),record(5,revision='2')]
        p=project(rows)
        self.assertEqual(len(p['families']),1)
        self.assertEqual(len(p['releases']),4)
        self.assertEqual(len(p['contents']),2)
        self.assertEqual(p,project(reversed(rows)))
        self.assertEqual(sorted(len(r['record_ids']) for r in p['releases'].values()),[1,1,1,2])
    def test_manifest_conflict(self):
        a=record(1);b=record(2);b['file']['chunks']=[H(b'b')]
        self.assertTrue(project([a,b])['contents'][H(b'a')]['manifest_conflict'])
