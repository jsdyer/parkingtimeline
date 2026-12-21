"""Make a proposed, dated Plateau edition. Never promote downloads automatically."""
import argparse
from collections import defaultdict
import csv
from datetime import date
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
AREA = 'Le Plateau-Mont-Royal'
SOURCES = {
    'signs': ('stationnement-sur-rue-signalisation-courant', '7f1d4ae9-1a12-46d7-953e-6b9c18c78680'),
    'streets': ('geobase', '9d3d60d8-4e7f-493e-8d6a-dcd040319d8d'),
}
DAYS = {'LUNDI': '1', 'MARDI': '2', 'MAR': '2', 'MERCREDI':'3', 'JEUDI':'4',
        'VENDREDI':'5','LUN AU VEN':'12345','LUN A VEN':'12345','LUNDI AU VENDREDI':'12345',
        'MAR JEU':'24','MARDI JEUDI':'24','LUNDI JEUDI':'14','LUNDI MERCREDI':'13','MARDI VENDREDI':'25'}
PERMITS = {'R-PD','R-PF','R-PF-2S','R-PG','R-PJ','R-PK','R-QG','R-QG-2S','R-RA','R-RC-2S','R-RL'}
HOURS = re.compile(r'(\d{1,2})H(\d\d)?-(\d{1,2})H(\d\d)?')


def interpret(code, raw):
    """Read only the literal bilingual schedule subset. No free-text inference."""
    text=' '.join(raw.upper().replace('À','A').replace('.','').split())
    if text[:3] not in ('\\P ', '\\A '):
        return None
    kind='stop' if text[1]=='A' else 'park'
    text=text[3:]
    if code in PERMITS and kind=='park' and text.endswith(('EXCEPTE S3R','EXCEPTE S3R (2 SECTEURS)')):
        kind='permit'
        text=text.split(' EXCEPTE')[0].replace('(EN TOUT TEMPS)','EN TOUT TEMPS')
        if text=='9-23H':
            text='9H-23H'
    elif not code.startswith(('SD-', 'SU-', 'SV-', 'SB-') if kind=='park' else ('AV-', 'AD-')):
        return None
    season=text.endswith(' 1 AVRIL AU 1 DEC')
    if season:
        text=text.removesuffix(' 1 AVRIL AU 1 DEC')
    days='1234567'
    for suffix in sorted(DAYS, key=len, reverse=True):
        if text.endswith(' '+suffix):
            text=text.removesuffix(' '+suffix)
            days=DAYS[suffix]
            break
    windows=[]
    if text=='EN TOUT TEMPS':
        windows=[[0,1440]]
    else:
        parts=text.replace(' ET ',' ').split()
        if len(parts) not in (1,2):
            return None
        for part in parts:
            match=HOURS.fullmatch(part)
            if not match:
                return None
            a,b,c,d=(int(v or 0) for v in match.groups())
            start,stop=a*60+b,c*60+d
            if b>=60 or d>=60 or not 0<=start<stop<=1440:
                return None
            windows.append([start,stop])
    return dict(kind=kind,days=days,season=season,hours=windows)


def download(dest):
    for name, (slug,ident) in SOURCES.items():
        with urlopen('https://donnees.montreal.ca/api/3/action/package_show?id='+slug,timeout=45) as r:
            data=json.load(r)['result']
        (dest/(name+'.json')).write_text(json.dumps({'result':data}))
        res=resource(data,ident)
        with urlopen(res['url'],timeout=90) as r:
            b=r.read(80_000_000)
        (dest/(name+'.raw')).write_bytes(b)


def resource(data,ident):
    resource,=[r for r in data['resources'] if r['id']==ident]
    if not resource['url'].startswith('https://donnees.montreal.ca/dataset/') or 'Attribution 4.0' not in data['license_title']:
        raise ValueError('Review publisher or licence change')
    return resource


def sources(dest):
    results={}
    for name,(_,ident) in SOURCES.items():
        res=resource(json.loads((dest/(name+'.json')).read_text())['result'], ident)
        raw=(dest/(name+'.raw')).read_bytes()
        if len(raw)!=res['size']:
            raise ValueError('Review truncated or updated download')
        results[name]=dict(date=date.fromisoformat(res['last_modified'][:10]).isoformat(),url=res['url'],sha256=sha256(raw).hexdigest())
    return results


def coords(x,y):
    if not -74<x<-73 or not 45<y<46:
        raise ValueError('Unexpected location')
    return round(x*1e6),round(y*1e6)


def distance(px,py,x,y,z,w):
    dx,dy=(z-x)*.078,(w-y)*.111
    ax,ay=(px-x)*.078,(py-y)*.111
    fraction=max(0,min(1,(ax*dx+ay*dy)/(dx*dx+dy*dy or 1)))
    return math.hypot(ax-fraction*dx,ay-fraction*dy)


def roads(path):
    names,lines,grid=[],[],defaultdict(list)
    features=json.loads(path.read_text())['features']
    for f in sorted(features,key=lambda t:t['properties']['ID_TRC']):
        p=f['properties']
        if AREA not in [p['ARR_GCH'],p['ARR_DRT']] or not p['ODONYME'] or not p['NOM_VOIE']:
            continue
        if f['geometry']['type']!='LineString':
            raise ValueError('Inspect changed street geometry')
        name=[p['ODONYME'].strip(),p['NOM_VOIE'].strip()]
        if name not in names:
            names.append(name)
        points=[coords(*pt) for pt in f['geometry']['coordinates']]
        idx=len(lines)
        lines.append([names.index(name),[v for point in points for v in point]])
        for (x,y),(z,w) in zip(points,points[1:]):
            for i in range(min(x,z)//2000,max(x,z)//2000+1):
                for j in range(min(y,w)//2000,max(y,w)//2000+1):
                    grid[i,j].append((idx,x,y,z,w))
    def closest(x,y):
        i,j=x//2000,y//2000
        nearby=sorted((distance(x,y,*segment),idx) for a in range(i-1,i+2) for b in range(j-1,j+2)
                      for idx,*segment in grid[a,b])
        if not nearby or nearby[0][0]>35:
            return -1,-1
        idx=lines[nearby[0][1]][0]
        cross=next((lines[k][0] for dist,k in nearby if dist<130 and lines[k][0]!=idx),-1)
        return idx,cross
    return names,lines,closest


def registry(path, closest, rules):
    groups=defaultdict(list)
    locations,descriptions={},{}
    ids=set()
    with path.open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            if row['NOM_ARROND']!=AREA or row['DESCRIPTION_REP']!='Réel' or row['PAS_SUR_RUE'] or row['DESCRIPTION_RAC']=='Enlever':
                continue
            pole=int(row['POTEAU_ID_POT'])
            pt=coords(float(row['Longitude']),float(row['Latitude']))
            code,raw=row['CODE_RPA'],row['DESCRIPTION_RPA']
            if descriptions.setdefault(code,raw)!=raw or locations.setdefault(pole,pt)!=pt:
                raise ValueError('Inconsistent code or pole location')
            uid=int(row['PANNEAU_ID_PAN'])
            if uid in ids:
                raise ValueError('Duplicate panel')
            ids.add(uid)
            groups[pole].append((int(row['POSITION_POP']),code,int(row['FLECHE_PAN']),uid))
    panels={}
    for code,raw in sorted(descriptions.items()):
        checked=rules.get(code)
        if checked and checked['label']!=raw:
            raise ValueError('Review changed wording for '+code)
        panels[code]=dict(label=raw,rule=checked and checked['rule'])
    poles=[]
    for pole,records in sorted(groups.items()):
        pt=locations[pole]
        poles.append([pole,*pt,*closest(*pt),[r[1:] for r in sorted(records,reverse=True)]])
    return panels,poles


def create(dest, reviewed):
    meta=sources(dest)
    names,lines,closest=roads(dest/'streets.raw')
    codes,poles=registry(dest/'signs.raw',closest,reviewed)
    if len(poles)<7000 or len(lines)<1300 or len(codes)<300:
        raise ValueError('Review coverage loss')
    return dict(area=AREA,sources=meta,names=names,lines=lines,codes=codes,poles=poles)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--download',action='store_true')
    parser.add_argument('--propose',action='store_true')
    args=parser.parse_args()
    args.folder.mkdir(exist_ok=True,parents=True)
    if args.download:
        download(args.folder)
    checked={} if args.propose else json.loads((ROOT/'scripts/checked.json').read_text())
    result=create(args.folder,checked)
    if args.propose:
        proposed={code:dict(label=data['label'],rule=rule) for code,data in result['codes'].items()
                  if (rule:=interpret(code,data['label']))}
        (args.folder/'proposed.json').write_text('{\n'+',\n'.join('  '+json.dumps(k)+': '+json.dumps(v,ensure_ascii=False) for k,v in proposed.items())+'\n}\n')
        print('Review',len(proposed),'codes')
    else:
        out=args.folder/(result['sources']['signs']['date']+'.json')
        out.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':'))+'\n')
        print(out,len(result['poles']),'poles')
