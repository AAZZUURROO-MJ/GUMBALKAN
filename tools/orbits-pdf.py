#!/usr/bin/env python3
"""Převod PDF z časomíry MYLAPS Orbits na data pro přehrávač (race-replay/1).

Vstup jsou dvě PDF, která pořadatel po závodě rozesílá:
  1. výsledky seřazené podle počtu kol („Sorted on Laps“),
  2. časy kol všech týmů (sloupce Lap, Lap Tm, Diff, Time of Day).

Použití:
  python3 tools/orbits-pdf.py vysledky.pdf casy-kol.pdf races/muj-zavod.json --title "NÁZEV ZÁVODU"

Zastávky v boxech jsou v PDF označené písmenem p před číslem kola. Rozdíl mezi počtem záznamů a počtem kol
ve výsledcích se zapíše jako úprava počtu kol: násobky 15 jako penalizace za výměnu auta, ostatní jako korekce časomíry.
Potřebuje knihovnu pdfplumber (pip install pdfplumber)."""
import re,sys,json,argparse,collections
import pdfplumber
TM=re.compile(r'^\d+(:\d\d){0,2}\.\d{3}$')
def ms(s):
    v=0.0
    for x in s.split(':'): v=v*60+float(x)
    return int(round(v*1000))
def parse_results(path):
    txt='\n'.join(p.extract_text() or '' for p in pdfplumber.open(path).pages); res=[]; meta={}
    m=re.search(r'Race started at (\d+):(\d\d):(\d\d)',txt); meta['start']='%02d:%s:%s'%(int(m.group(1)),m.group(2),m.group(3)) if m else None
    m=re.search(r'(\d\d)\.(\d\d)\.(\d{4}) \d\d:\d\d',txt); meta['date']='%s-%s-%s'%(m.group(3),m.group(2),m.group(1)) if m else None
    m=re.search(r'^(Závod .*?)\s+\d\d\.\d\d\.\d{4}',txt,re.M); meta['session']=m.group(1) if m else 'Závod'
    for ln in txt.split('\n'):
        m=re.match(r'^(\d+|DNF|DNS|DQ|NC)\s+(\d+)\s+(.*)$',ln)
        if not m: continue
        pos,no,rest=m.groups(); tk=rest.split(); times=[]
        while tk and TM.match(tk[-1]): times.insert(0,tk.pop())
        laps=None
        if times and tk and tk[-1].isdigit(): laps=int(tk.pop())
        if pos.isdigit() and (laps is None or len(times)!=2): continue      # not a result row (e.g. the summary line)
        res.append({'pos':pos,'no':no,'name':' '.join(tk),'laps':laps or 0,'best':ms(times[0]) if len(times)==2 else None,'total':ms(times[-1]) if len(times)==2 else None})
    return res,meta
def parse_laps(path):
    """{číslo: [(číslo kola, zastávka, čas kola v ms, čas dne v ms), …]}; stránka má tři sloupce, čte se po sloupcích"""
    teams=collections.OrderedDict(); cur=None; junk=[]
    for pg in pdfplumber.open(path).pages:
        ws=pg.extract_words(); head=[w['top'] for w in ws if w['text']=='Diff']
        if not head: continue
        ws=[w for w in ws if w['top']>max(head)+4]
        for lo,hi in ((0,205),(205,405),(405,10000)):
            col=sorted((w for w in ws if lo<=w['x0']<hi),key=lambda w:w['top']); rows=[]
            for w in col:
                if rows and w['top']-rows[-1][0]<3: rows[-1][1].append(w)
                else: rows.append([w['top'],[w]])
            for _,r in rows:
                tx=[w['text'] for w in sorted(r,key=lambda w:w['x0'])]
                m=re.match(r'^\((\d+)\)$',tx[0])
                if m: cur=m.group(1); teams.setdefault(cur,[]); continue
                m=re.match(r'^(p?)(\d+)$',tx[0])
                if m and cur and len(tx)>=3 and TM.match(tx[1]) and re.match(r'^\d+:\d\d:\d\d\.\d{3}$',tx[-1]):
                    teams[cur].append((int(m.group(2)),bool(m.group(1)),ms(tx[1]),ms(tx[-1])))
                elif not re.match(r'^(Chief|www|Licensed|Printed|Orbits|Page)',tx[0]) and not (len(tx)>2 and tx[-1]=='z.s.'): junk.append(' '.join(tx))
    return teams,junk
def main():
    ap=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('results_pdf'); ap.add_argument('laps_pdf'); ap.add_argument('out_json'); ap.add_argument('--title',default='Závod'); ap.add_argument('--session')
    a=ap.parse_args()
    res,meta=parse_results(a.results_pdf); laps,junk=parse_laps(a.laps_pdf); start=ms(meta['start']); problems=['nepřečtený řádek: '+j for j in junk]; teams=[]
    for no in laps:
        if no not in {r['no'] for r in res}: problems.append('#%s má kola, ale není ve výsledcích'%no)
    for r in res:
        R=laps.get(r['no'],[]); cls=r['pos']
        t={'no':r['no'],'name':r['name'],'cls':cls,'officialLaps':r['laps'],'officialTotal':r['total'],'officialBest':r['best']}
        if not R:
            if r['laps']>2: problems.append('#%s: ve výsledcích %d kol, ale žádné časy kol'%(r['no'],r['laps']))
            t.update(laps=[],pitIn=[],startOffset=None); teams.append(t); continue
        L=[x[2] for x in R]
        if [x[0] for x in R]!=list(range(1,len(R)+1)): problems.append('#%s: čísla kol nejdou za sebou'%r['no'])
        if any(abs((b[3]-a_[3])-b[2])>2 for a_,b in zip(R,R[1:])): problems.append('#%s: časy kol nesedí s časy dne'%r['no'])
        if r['total'] and abs(R[-1][3]-start-r['total'])>1500: problems.append('#%s: poslední průjezd nesedí s celkovým časem'%r['no'])
        if r['best'] and min(L)!=r['best']: problems.append('#%s: nejlepší kolo nesedí'%r['no'])
        t.update(startOffset=max(0,R[0][3]-R[0][2]-start),laps=L,pitIn=[i for i,x in enumerate(R) if x[1]])
        d=r['laps']-len(L)
        if d:
            if d<0 and d%15==0:
                n=-d//15; order=sorted(sorted(range(len(L)),key=lambda i:-L[i])[:n])
                t['lapAdjust']=[{'afterRecord':i+1,'laps':-15,'reason':'Penalizace za výměnu auta','timeEstimated':True} for i in order]
            else:
                free=[i for i in range(len(L)) if i not in t['pitIn']] or list(range(len(L))); i=max(free,key=lambda i:L[i])
                t['lapAdjust']=[{'afterRecord':i+1,'laps':d,'reason':'Korekce časomíry o %+d %s'%(d,'kolo' if abs(d)==1 else 'kola' if abs(d)<5 else 'kol'),'timeEstimated':True}]
        if not cls.isdigit(): t['retired']=True
        teams.append(t)
    race={'format':'race-replay/1','event':a.title,'session':a.session or meta['session'],'date':meta['date'],'startTimeOfDay':meta['start'],
      'pitsGiven':True,'pitsIncomplete':True,'pitSource':'označeno časomírou (p u čísla kola); kola delší o více než 2 minuty bez označení se berou jako zastávka (odhad)','source':'Výsledky časomíry MYLAPS Orbits (PDF: výsledky a časy kol všech týmů)','teams':teams}
    json.dump(race,open(a.out_json,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
    print('%s: %d týmů, %d kol, start %s'%(a.out_json,len(teams),sum(len(t['laps']) for t in teams),meta['start']))
    for t in teams:
        if t.get('lapAdjust'): print('  úprava kol #%s %s: %s'%(t['no'],t['name'],[(x['afterRecord'],x['laps']) for x in t['lapAdjust']]))
    print('KONTROLA:', 'vše sedí s výsledkovou listinou' if not problems else '; '.join(problems))
    if problems: sys.exit(1)
if __name__=='__main__': main()
