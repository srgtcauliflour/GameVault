import tempfile,unittest
from pathlib import Path
from desktop_settings import defaults,load,save
from update_policy import decision
class UpdatePolicyTests(unittest.TestCase):
    def test_opt_out_persists(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'settings.json'
            self.assertTrue(load(p)['auto_update'])
            s=defaults();s['auto_update']=False;save(p,s)
            self.assertFalse(load(p)['auto_update'])
    def test_manual_and_transfer_protection(self):
        p=dict(version='1.0.0',published=10,deadline=20,drain_until=30)
        self.assertEqual(decision(p,'0.9.0',15,False)['action'],'manual')
        self.assertEqual(decision(p,'0.9.0',31,False)['compatibility'],'update-required')
        self.assertEqual(decision(p,'0.9.0',15,True,1,True)['action'],'wait-for-transfers')
        self.assertEqual(decision(p,'0.9.0',15)['action'],'prepare-package')
        self.assertEqual(decision(p,'0.9.0',15,True,0,True)['action'],'ready-to-install')
