import tempfile,unittest
from vault import Vault
from auth import challenge,sign_inventory,verify_inventory
class AuthTests(unittest.TestCase):
    def test_persistence_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d);n=challenge();p=sign_inventory(v,n)
            fp,_=verify_inventory(p,n)
            self.assertEqual(fp,verify_inventory(sign_inventory(Vault(d),n),n)[0])
            with self.assertRaises(ValueError):verify_inventory(p,challenge())
            with self.assertRaises(ValueError):verify_inventory(p,n,'0'*64)
            p['inventory']['free']+=1
            with self.assertRaises(ValueError):verify_inventory(p,n)
