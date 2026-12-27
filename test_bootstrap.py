import unittest
from bootstrap import plan,readiness
class BootstrapTests(unittest.TestCase):
    def test_partition(self):
        sizes={'aa'+'0'*62:6,'ab'+'0'*62:6,'b'+'0'*63:4}
        p=plan(sizes,10)
        self.assertEqual([x['prefix'] for x in p],['aa','ab','b'])
        self.assertEqual(sum(x['bytes'] for x in p),16)
        self.assertRaises(ValueError,plan,sizes,5)
    def test_retirement(self):
        h='a'*64;now=86400
        rows=[dict(time=t,active=1000,ledger=h,segments=2,verified_at_target=2,replicas=10,archive_used=False) for t in range(0,now+1,300)]
        self.assertTrue(readiness(rows,h,2,now,days=1)['eligible_for_review'])
        rows[10]['active']=999
        self.assertFalse(readiness(rows,h,2,now,days=1)['eligible_for_review'])
        rows[10]['active']=1000;rows[10]['archive_used']=True
        self.assertFalse(readiness(rows,h,2,now,days=1)['eligible_for_review'])
        self.assertFalse(readiness([],h,2,now,days=1)['eligible_for_review'])
