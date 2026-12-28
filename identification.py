"""Offline binary fingerprints and conservative format identification."""
import hashlib,zlib
from pathlib import Path

def identify(path):
    with open(path,'rb') as f:
        return fingerprint_blocks(iter(lambda:f.read(1024*1024),b''))

def fingerprint_blocks(blocks):
    sha=hashlib.sha256();sha1=hashlib.sha1();md5=hashlib.md5(usedforsecurity=False);crc=0;size=0;header=bytearray()
    for block in blocks:
        if len(header)<65536:header.extend(block[:65536-len(header)])
        sha.update(block);sha1.update(block);md5.update(block);crc=zlib.crc32(block,crc);size+=len(block)
    candidates=[]
    if header.startswith(b'NES\x1a'):candidates.append('NES iNES')
    if header[:4] in (bytes.fromhex('80371240'),bytes.fromhex('37804012'),bytes.fromhex('40123780')):candidates.append('Nintendo 64')
    if header[0x100:0x104]==b'SEGA':candidates.append('Sega Mega Drive')
    if header[0x104:0x10c]==bytes.fromhex('ceed6666cc0d000b'):candidates.append('Game Boy')
    if header[4:12]==bytes.fromhex('24ffae51699aa221'):candidates.append('Game Boy Advance')
    if header[:4]==b'FDS\x1a':candidates.append('Famicom Disk System')
    if header[:4]==b'GBS\x01':candidates.append('Game Boy Sound System')
    if header[0x7ff0:0x7ff8]==b'TMR SEGA' or header[0x3ff0:0x3ff8]==b'TMR SEGA' or header[0x1ff0:0x1ff8]==b'TMR SEGA':candidates.append('Sega Master System / Game Gear')
    if header[0x8001:0x8006]==b'CD001':candidates.append('ISO 9660 disc image')
    return dict(size=size,sha256=sha.hexdigest(),sha1=sha1.hexdigest(),md5=md5.hexdigest(),crc32=format(crc,'08x'),format_candidates=candidates,verification='unverified')

def match(fingerprint,references):
    """Match local reference claims; no authenticity or rights inference."""
    matches=[]
    for entry in references:
        if entry.get('size')!=fingerprint['size']:continue
        keys=[k for k in ('sha256','sha1','md5','crc32') if k in entry]
        if not keys or any(entry[k]!=fingerprint[k] for k in keys):continue
        strength='sha256' if 'sha256' in keys else 'legacy-hash' if 'sha1' in keys or 'md5' in keys else 'crc-only'
        matches.append(dict(reference=entry,strength=strength))
    return dict(matches=matches,status='reference-match' if matches else 'unknown',authenticity='unverified')
