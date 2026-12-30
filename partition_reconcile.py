"""Persistent round-robin partition inspection; full reconciliation remains authoritative."""
import time
from vault import valid_hash,CHUNK
from locking import storage_lock
from chunk_inventory import init
from storage_audit import stamp

def step(v,stop,budget=32):
    if type(budget) is not int or not 1<=budget<=256:raise ValueError('partition budget')
    done=0
    for _ in range(budget):
        if stop.is_set():break
        with storage_lock(v.root/'storage.lock'):
            with v.conn() as c:
                c.execute('BEGIN IMMEDIATE');init(c)
                c.execute('CREATE TABLE IF NOT EXISTS partition_cursor(slot INTEGER PRIMARY KEY,next INTEGER NOT NULL)')
                c.execute('CREATE TABLE IF NOT EXISTS partition_checks(prefix TEXT PRIMARY KEY,checked INTEGER NOT NULL,files INTEGER NOT NULL,bytes INTEGER NOT NULL)')
                c.execute('CREATE TABLE IF NOT EXISTS storage_audit(hash TEXT PRIMARY KEY,size INTEGER,mtime INTEGER,ctime INTEGER,inode TEXT,device TEXT,verified INTEGER)')
                row=c.execute('SELECT next FROM partition_cursor WHERE slot=1').fetchone()
                n=row[0] if row else 0
                prefix=format(n,'04x')
                directory=v.chunks.root/prefix[:2]/prefix[2:]
                seen=set();used=0
                if directory.is_dir() and not directory.is_symlink():
                    for p in directory.iterdir():
                        if stop.is_set():return done
                        h=p.name
                        if not valid_hash(h) or not h.startswith(prefix):continue
                        seen.add(h)
                        try:
                            s=p.stat();used+=s.st_size
                            if v.chunks/h!=p:continue
                            old=c.execute('SELECT size,mtime,ctime,inode,device FROM storage_audit WHERE hash=?',(h,)).fetchone()
                            sig=(s.st_size,s.st_mtime_ns,s.st_ctime_ns,str(s.st_ino),str(s.st_dev))
                            if old==sig:continue
                            if not 0<s.st_size<=CHUNK or len(v.get(h))!=s.st_size or stamp(p.stat())!=stamp(s):raise ValueError('invalid segment')
                            c.execute('INSERT OR REPLACE INTO storage_audit VALUES (?,?,?,?,?,?,?)',(h,*sig,int(time.time())))
                            prev=c.execute('SELECT size FROM chunk_inventory WHERE hash=?',(h,)).fetchone()
                            if prev!=(s.st_size,):
                                c.execute('INSERT OR REPLACE INTO chunk_inventory VALUES (?,?)',(h,s.st_size))
                                c.execute('INSERT INTO chunk_changes(hash,size) VALUES (?,?)',(h,s.st_size))
                        except (OSError,ValueError):
                            c.execute('DELETE FROM storage_audit WHERE hash=?',(h,))
                            if c.execute('DELETE FROM chunk_inventory WHERE hash=?',(h,)).rowcount:c.execute('INSERT INTO chunk_changes(hash,size) VALUES (?,0)',(h,))
                for (h,) in c.execute('SELECT hash FROM chunk_inventory WHERE hash>=? AND hash<=?',(prefix+'0'*60,prefix+'f'*60)).fetchall():
                    if h not in seen and not (v.chunks/h).exists():
                        c.execute('DELETE FROM storage_audit WHERE hash=?',(h,))
                        c.execute('DELETE FROM chunk_inventory WHERE hash=?',(h,))
                        c.execute('INSERT INTO chunk_changes(hash,size) VALUES (?,0)',(h,))
                c.execute('INSERT OR REPLACE INTO partition_checks VALUES (?,?,?,?)',(prefix,int(time.time()),len(seen),used))
                c.execute('INSERT OR REPLACE INTO partition_cursor VALUES (1,?)',((n+1)%65536,))
        done+=1
    return done
