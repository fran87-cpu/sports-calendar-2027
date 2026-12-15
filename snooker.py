"""WST calendar: explicit dated blocks only, no inferred seasons or dates."""
import re
from datetime import datetime
from lxml import html
import pandas as pd
URL='https://www.wst.tv/tournaments/'
COLS='sport tour category name start end surface phase status source reference'.split()
DATE=re.compile(r'\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) (\d{1,2} [A-Za-z]{3})(?: (\d{4}))?\s*[-–]\s*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) (\d{1,2} [A-Za-z]{3}) (\d{4})\b')
def row(name,a,b):
 return dict(zip(COLS,['Snooker','WST','WST event',name,a,b,'','Qualifying' if re.search(r'\bqualifiers?\b',name,re.I) else 'Main draw','Published window',URL,URL]))
def parse(body):
 root=html.fromstring(body)
 for e in root.xpath('//script|//style|//noscript'):e.drop_tree()
 out=[]
 for e in root.xpath('//*[not(*)]'):
  m=DATE.fullmatch(' '.join(e.text_content().split()))
  if not m:continue
  a,ay,b,by=m.groups(); end=datetime.strptime(b+' '+by,'%d %b %Y').date(); start=datetime.strptime(a+' '+(ay or by),'%d %b %Y').date()
  if not ay and start>end:start=start.replace(year=start.year-1)
  if not 0<=(end-start).days<=45:continue
  for parent in list(e.iterancestors())[:5]:
   if len(DATE.findall(' '.join(' '.join(parent.itertext()).split())))!=1:break
   names=[' '.join(x.text_content().split()) for x in parent.xpath('.//h2|.//h3|.//h4|.//h5')]
   names=[n for n in names if re.search(r'\b20\d{2}\b',n) and not re.search(r'winner|season|^20\d{2}$',n,re.I)]
   if len(names)==1:
    n=names[0]
    if not re.search(r'q school|q tour|seniors|women|junior|amateur|potential event',n,re.I):out.append(row(n,str(start),str(end)))
    break
 return pd.DataFrame(out,columns=COLS).drop_duplicates()
def refresh(path,fetch):
 old=pd.read_csv(path,dtype=str).fillna(''); new=parse(fetch(URL))
 if new.empty:raise ValueError('No dated WST cards recognised; snapshot retained')
 # Exact published names only; ambiguous duplicates are flagged rather than overwritten.
 changes=[]; review=[]
 for _,r in new.iterrows():
  mask=old.name.eq(r['name']) & old.phase.eq(r.phase)
  if mask.sum()>1:review.append(r['name']);continue
  if mask.any():
   if old.loc[mask,['start','end']].iloc[0].tolist()!=[r.start,r.end]:old.loc[mask,COLS]=r[COLS].tolist();changes.append(r['name']+' updated')
  else:old=pd.concat([old,pd.DataFrame([r])],ignore_index=True);changes.append(r['name']+' added')
 if changes:old.to_csv(path,index=False)
 return changes,{'state':'official WST calendar checked','matched':len(new),'unmatched':review,'detail':'Missing events retained; sponsor-name changes may require review.'}
