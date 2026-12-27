"""Bounded offline Logiqx XML DAT import; references are untrusted claims."""
import hashlib,re,xml.etree.ElementTree as ET
MAX_BYTES=64*1024*1024
MAX_ENTRIES=500000
HASHES={'sha256':64,'sha1':40,'md5':32,'crc32':8}
def validate(entry):
    if not isinstance(entry,dict) or type(entry.get('size')) is not int or entry['size']<0:raise ValueError('reference size')
    keys=set(entry)&HASHES.keys()
    if not keys:raise ValueError('missing fingerprint')
    for k in keys:
        if not isinstance(entry[k],str) or not re.fullmatch('[0-9a-f]{'+str(HASHES[k])+'}',entry[k]):raise ValueError('invalid '+k)
    return entry
def load(path):
    with open(path,'rb') as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('DAT too large')
    # Restrict encoding and reject entity declarations before parsing.
    data=raw.decode('utf-8-sig')
    if re.search(r'<!ENTITY|<!DOCTYPE[^>]*\\[',data,re.I):raise ValueError('unsafe XML declaration')
    root=ET.fromstring(data)
    if root.tag!='datafile':raise ValueError('unsupported DAT format')
    header=root.find('header')
    source=dict(name=header.findtext('name','') if header is not None else '',version=header.findtext('version','') if header is not None else '',sha256=hashlib.sha256(raw).hexdigest())
    entries=[]
    for game in root:
        if game.tag not in ('game','machine'):continue
        for rom in game.findall('rom'):
            if rom.get('status')=='nodump':continue
            e=dict(title=game.get('name',''),description=game.findtext('description',''),filename=rom.get('name',''),source=source)
            for key in HASHES:
                value=rom.get('crc' if key=='crc32' else key)
                if value:e[key]=value.lower()
            if not set(e)&HASHES.keys():continue
            e['size']=int(rom.get('size','-1'))
            entries.append(validate(e))
            if len(entries)>MAX_ENTRIES:raise ValueError('too many references')
    return entries
