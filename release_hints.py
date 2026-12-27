"""Conservative filename/title hints, never authoritative metadata."""
import re
REGIONS={'usa':'USA','europe':'Europe','japan':'Japan','world':'World','australia':'Australia','korea':'Korea','china':'China','brazil':'Brazil','asia':'Asia'}
def classify(title):
    tags=re.findall(r'\(([^()]*)\)|\[([^\[\]]*)\]',title)
    tokens=[(a or b).strip().casefold() for a,b in tags]
    regions=set();revisions=set();kinds=set();standards=set()
    for token in tokens:
        for part in token.split(','):
            if part.strip() in REGIONS:regions.add(REGIONS[part.strip()])
        if re.fullmatch(r'(rev(?:ision)?\s+[a-z0-9.]+|v\d+(?:\.\d+)+)',token):revisions.add(token)
        if token in ('proto','prototype','beta','alpha','demo'):kinds.add(token)
        if token in ('hack','rom hack'):kinds.add('rom-hack')
        if token.startswith(('translation','fan translation','t+')):kinds.add('fan-translation')
        if token in ('pal','ntsc','ntsc-u','ntsc-j'):standards.add(token.upper())
    return dict(regions=sorted(regions),revisions=sorted(revisions),release_types=sorted(kinds),video_standards=sorted(standards),confidence='label-hint')
