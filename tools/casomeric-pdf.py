#!/usr/bin/env python3
"""Převod výsledků časomíry casomeric.cz (PDF) do formátu race-replay/1.

Potřebuje dva soubory z jednoho závodu:
  - výsledkovou listinu (zavod.pdf)
  - průjezdy podle čísel s časy kol (zavod_casy.pdf)

Použití:
  python3 tools/casomeric-pdf.py zavod.pdf zavod_casy.pdf races/muj-zavod.json \\
      --title "NÁZEV ZÁVODU" [--name 22="Celý název týmu" ...]

Co skript dělá:
  - přečte časy všech kol všech týmů a ověří je proti výsledkové listině
    (součet kol = celkový čas, čísla průjezdů jdou za sebou bez mezer),
  - první záznam týmu bere jako průjezd startovní čárou, ne jako kolo,
  - zastávky v boxech odvodí z časů kol: kolo o více než 60 s delší, než odpovídá
    tempu týmu a tomu, jak jelo ve stejné chvíli zbytek pole (PDF je neoznačuje),
  - rozdíl mezi počtem průjezdů a klasifikovanými koly zapíše jako penalizaci;
    kdy přesně platila, PDF neuvádí, takže ji umístí za nejdelší kolo týmu,
  - týmy, které dojely víc než 15 minut před vítězem, označí jako odstoupivší.

Vyžaduje: pdfplumber (pip install pdfplumber) a pdftotext (poppler).
"""
import sys, re, json, subprocess, collections, bisect, argparse, statistics as st
import pdfplumber

PIT_EXCESS_MS = 60000
names = {}
TIME=re.compile(r'^(?:(\d+):)?(?:(\d+):)?(\d+)\.(\d+)$')
def ms(s):
    m=TIME.match(s)
    if not m: return None
    a,b,sec,frac=m.groups()
    parts=[int(x) for x in (a,b) if x is not None]
    h,mi=(parts+[0,0])[:2] if len(parts)==2 else (0,(parts or [0])[0])
    return ((h*60+mi)*60+int(sec))*1000+round(int(frac)*1000/10**len(frac))
def parse_laps(path):
    teams=collections.OrderedDict(); cur=None; junk=[]
    with pdfplumber.open(path) as pdf:
        for pi,page in enumerate(pdf.pages):
            words=page.extract_words(keep_blank_chars=False,x_tolerance=1.5,y_tolerance=2)
            heads=sorted(w['x0'] for w in words if w['text']=='St.č.')
            if not heads: continue
            hy=max(w['bottom'] for w in words if w['text'] in ('St.No.','Pass','Lap','Time'))
            starts=[h-9 for h in heads]+[page.width+1]
            for ci in range(len(heads)):
                col=[w for w in words if starts[ci]<=w['x0']<starts[ci+1] and w['top']>hy+1]
                lines=collections.defaultdict(list)
                for w in col: lines[round(w['top']/3)].append(w)
                # merge neighbouring buckets
                keys=sorted(lines); merged=[]
                for k in keys:
                    if merged and k-merged[-1][0]<=1 and abs(min(x['top'] for x in lines[k])-min(x['top'] for x in merged[-1][1]))<2.5: merged[-1][1].extend(lines[k])
                    else: merged.append([k,list(lines[k])])
                for _,ws in merged:
                    ws.sort(key=lambda w:w['x0']); t=[w['text'] for w in ws]
                    star=False
                    if t and t[-1]=='*': star=True; t=t[:-1]
                    if len(t)==3 and t[0].isdigit() and t[1].isdigit() and ms(t[2]) is not None:
                        if cur is None: junk.append((pi+1,ci,t)); continue
                        teams[cur].append((int(t[0]),int(t[1]),ms(t[2]),star))
                    elif len(t)==1 and t[0].isdigit() and ws[0]['x0']<heads[ci]-2:
                        # start number: set alone, larger type, a few points left of the column
                        cur=t[0]; teams.setdefault(cur,[]); names.setdefault(cur,'')
                    elif cur is not None and not names.get(cur):
                        names[cur]=' '.join(t)      # team name line right under its start number
                    else: junk.append((pi+1,ci,t))
    return {k:v for k,v in teams.items() if not k.endswith('_name')},junk
def parse_results(path):
    txt=subprocess.run(['pdftotext','-layout',path,'-'],capture_output=True,text=True).stdout
    rows=[]; meta={}
    for line in txt.splitlines():
        m=re.match(r'^\s*(\d+|DNF|DNS|DSQ|NC|-)?\s+(\d+)\s+(.+?)\s{2,}(\d+)\s+(\d+:\d\d:\d\d\.\d+|\d+:\d\d\.\d+)\s+(.*)$',line)
        if m:
            pos,no,name,laps,total,rest=m.groups()
            best=re.findall(r'\d+:\d\d\.\d{3}',rest)
            rows.append({'pos':pos,'no':no,'name':name.strip(),'laps':int(laps),'total':ms(total),'best':ms(best[-1]) if best else None,'raw':line.strip()})
        m=re.search(r'Brno,\s*(\d+)\.\s*(\d+)\.\s*(\d{4})',line)
        if m: meta['date']='%s-%02d-%02d'%(m.group(3),int(m.group(2)),int(m.group(1)))
        m=re.match(r'^\s*(\d\d:\d\d:\d\d)\s+\d\d:\d\d\.\d+',line)
        if m: meta['start']=m.group(1)
    return rows,meta,txt
def refs(T):
    for no,X in T.items():
        L=X['laps']
        if not L: X['ref']=[]; continue
        med=st.median(L); base=[v for v in L if v<med*1.12] or L
        gm=st.median(base); X['pace']=gm
        r=[]
        for i in range(len(L)):
            w=[v for v in L[max(0,i-10):i+11] if v<gm*1.12]
            r.append(st.median(w) if len(w)>=4 else gm)
        X['ref']=r
def field_factor(T):
    # for each lap: median slowdown ratio of the other cars' laps running at the same time
    ev=[]
    for no,X in T.items():
        a=X['off']
        for i,v in enumerate(X['laps']):
            ev.append((a,a+v,v/X['ref'][i],no)); a+=v
    ev.sort()
    starts=[e[0] for e in ev]
    for no,X in T.items():
        a=X['off']; F=[]
        for i,v in enumerate(X['laps']):
            lo,hi=a,a+v
            # sample the field at three moments of a nominal-length lap from the lap start and from its end
            rs=[]
            for tm in (lo+0.25*min(v,X['ref'][i]), lo+0.75*min(v,X['ref'][i]), hi-0.5*X['ref'][i]):
                j=bisect.bisect_right(starts,tm)
                cur=[e[2] for e in ev[max(0,j-400):j] if e[1]>tm and e[3]!=no]
                if len(cur)>=5: rs.append(st.median(cur))
            F.append(max(1.0,min(rs)) if rs else 1.0)   # least-slow moment: a stop adds on top of whatever the field did
            a+=v
        X['F']=F

def main():
    ap=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('results_pdf'); ap.add_argument('laps_pdf'); ap.add_argument('out_json')
    ap.add_argument('--title',default='Závod'); ap.add_argument('--session',default='Závod')
    ap.add_argument('--name',action='append',default=[],metavar='ČÍSLO=NÁZEV',help='oprava názvu, který se ve výsledcích zalomil na dva řádky')
    ap.add_argument('--pit-excess',type=float,default=60,metavar='S',help='o kolik sekund musí být kolo delší než tempo týmu a pole, aby se bralo jako zastávka (krátké okruhy: 35)')
    ap.add_argument('--date',help='datum závodu RRRR-MM-DD, pokud se z PDF nepřečte')
    a=ap.parse_args()
    global PIT_EXCESS_MS; PIT_EXCESS_MS=int(a.pit_excess*1000)
    fix=dict(x.split('=',1) for x in a.name)
    res,meta,_=parse_results(a.results_pdf); laps,junk=parse_laps(a.laps_pdf)
    T={}
    for no,L in laps.items():
        t=[x[2] for x in L]; c=[]; acc=t[0]
        for v in t[1:]: acc+=v; c.append(acc)
        T[no]={'off':t[0],'laps':t[1:],'c':c}
    # checks against the results sheet
    problems=[]
    allp=[]
    for r in res:
        L=laps.get(r['no'],[])
        if [x[1] for x in L]!=list(range(1,len(L)+1)): problems.append('#%s: čísla kol nejdou za sebou'%r['no'])
        if L and abs(sum(x[2] for x in L)-r['total'])>600: problems.append('#%s: součet kol nesedí s celkovým časem o %d ms'%(r['no'],sum(x[2] for x in L)-r['total']))
    for no,L in laps.items():
        acc=0
        for p,l,t,_ in L: acc+=t; allp.append((p,acc))
    allp.sort()
    if [p for p,_ in allp]!=list(range(allp[0][0],allp[0][0]+len(allp))): problems.append('čísla průjezdů mají mezery nebo duplicity')
    if any(b[1]<a_[1]-15 for a_,b in zip(allp,allp[1:])): problems.append('pořadí průjezdů neodpovídá součtům časů')
    refs(T); field_factor(T)
    win=max((r['total'] for r in res if r['pos']=='1'),default=max(r['total'] for r in res))
    teams=[]
    for r in res:
        X=T.get(r['no'])
        t={'no':r['no'],'name':fix.get(r['no'],r['name']),'cls':r['pos'],'officialLaps':r['laps'],'officialTotal':r['total'],'officialBest':r['best']}
        if not X or not X['laps']:
            t.update(laps=[],pitIn=[],startOffset=None); teams.append(t); continue
        L=X['laps']
        t.update(startOffset=X['off'],laps=L,pitIn=[i for i,v in enumerate(L) if v-X['ref'][i]*X['F'][i]>PIT_EXCESS_MS])
        pen=len(L)-r['laps']
        if pen:
            n=max(1,round(pen/15)); order=sorted(sorted(range(len(L)),key=lambda i:-L[i])[:n])
            per=[-15]*n; per[-1]-=(pen-15*n)
            reason='Penalizace za výměnu auta' if pen%15==0 else 'Penalizace za výměnu auta (15 kol) a korekce časomíry o %+d kolo'%(15*n-pen)
            t['lapAdjust']=[{'afterRecord':max(i+1,min(len(L),15*(j+1)+1)),'laps':p,'reason':reason,'timeEstimated':True} for j,(i,p) in enumerate(zip(order,per))]
        if r['total']<win-900000: t['retired']=True
        teams.append(t)
    race={'format':'race-replay/1','event':a.title,'session':a.session,'date':a.date or meta.get('date'),'startTimeOfDay':meta.get('start'),
      'pitsGiven':True,'pitSource':'odvozeno z časů kol (kolo o více než %d s delší, než odpovídá tempu týmu a pole)'%a.pit_excess,
      'source':'Výsledky časomíry casomeric.cz (PDF: výsledky a průjezdy podle čísel)','teams':teams}
    json.dump(race,open(a.out_json,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
    print('%s: %d týmů, %d průjezdů, penalizace u %s, odstoupili %s'%(a.out_json,len(teams),len(allp),[t['no'] for t in teams if t.get('lapAdjust')],[t['no'] for t in teams if t.get('retired')]))
    print('KONTROLA:', 'vše sedí s výsledkovou listinou' if not problems else '; '.join(problems))
    if problems: sys.exit(1)

if __name__=='__main__':
    main()
