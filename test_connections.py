import sqlite3,tempfile,unittest
from pathlib import Path
from vault import Vault
class ConnectionTests(unittest.TestCase):
    def test_close_and_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d)
            with v.conn() as c:c.execute('CREATE TABLE demo(x)')
            with self.assertRaises(sqlite3.ProgrammingError):c.execute('SELECT 1')
            with self.assertRaises(RuntimeError):
                with v.conn() as c:
                    c.execute('INSERT INTO demo VALUES (1)')
                    raise RuntimeError('rollback')
            with v.conn() as c:self.assertEqual(c.execute('SELECT count(*) FROM demo').fetchone()[0],0)
            Path(v.db).unlink()
