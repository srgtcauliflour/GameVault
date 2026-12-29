import unittest
from ledger_sync import validate_page
class LedgerIntegrityTests(unittest.TestCase):
    def test_page_bounds(self):
        epoch='a'*64
        p=dict(epoch=epoch,after=0,tip=2,more=True,rows=[[1,{'id':'b'*64}]])
        self.assertEqual(validate_page(p,'',0),0)
        for change in (dict(after=1),dict(tip=0),dict(more=False),dict(rows=[]),dict(rows=[[2,{'id':'b'*64}],[1,{'id':'c'*64}]])):
            with self.assertRaises(ValueError):validate_page(dict(p,**change),'',0)
        self.assertEqual(validate_page(p,epoch,99),0)
