import unittest,hashlib
from catalogue_search import search
def record(i,title,region='USA',revision='0',platform='Test'):
    h=hashlib.sha256(str(i).encode()).hexdigest()
    return dict(id=h,game=dict(title=title,platform=platform,region=region,revision=revision),file=dict(sha256=h,size=i+1,chunks=[h]),rights='authorized')
class SearchTests(unittest.TestCase):
    def test_filters_and_pagination(self):
        records=[record(1,'Alpha'),record(2,'alpha','Japan'),record(3,'Beta'),record(4,'Gamma',platform='Other')]
        a=search(records,limit=1)
        self.assertEqual((a['total'],a['pages'],a['matching_releases']),(3,3,4))
        self.assertEqual(len(a['releases']),2)
        self.assertTrue(all('manifests' not in c for c in a['contents'].values()))
        self.assertEqual(search(records,region='japan')['matching_releases'],1)
        self.assertEqual(search(records,q='ALPHA',platform='test')['total'],1)
        self.assertEqual(search(records,page=99,limit=1)['page'],3)
        self.assertEqual(search(records,q='missing')['total'],0)
        for kw in ({'limit':101},{'page':0},{'sort':'bad'}):
            with self.assertRaises(ValueError):search(records,**kw)
