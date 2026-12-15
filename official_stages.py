"""Strict official-page reader. Ambiguous text is never promoted to confirmed dates."""
import re
from datetime import date
from html.parser import HTMLParser
from verified import STAGES, apply_verified

# Each page is scoped to the listed tournament. Shared pages require explicit tour labels.
SOURCES=[('Joint','Australian Open',STAGES[0][-1]),('ATP','Indian Wells',STAGES[1][-1]),('WTA','Indian Wells',STAGES[2][-1]),('ATP','Auckland',STAGES[3][-1]),('WTA','Auckland',STAGES[4][-1]),('Joint','Wimbledon',STAGES[5][-1]),('Joint','US Open',STAGES[6][-1]),('Joint','Roland Garros','https://www.rolandgarros.com/en-us/'),('ATP','Miami','https://www.miamiopen.com/tournament/schedule/'),('WTA','Miami','https://www.miamiopen.com/tournament/schedule/')]
class Blocks(HTMLParser):
 def __init__(self):super().__init__();self.parts=[];self.buf=[];self.skip=0
 def flush(self):
  if self.buf:self.parts.append(' '.join(' '.join(self.buf).split()));self.buf=[]
 def handle_starttag(self,tag,attrs):
  if tag in ('script','style'):self.skip+=1
  if tag in ('p','li','tr','h1','h2','h3','div','br'):self.flush()
 def handle_endtag(self,tag):
  if tag in ('script','style'):self.skip=max(0,self.skip-1)
  if tag in ('p','li','tr','h1','h2','h3','div'):self.flush()
 def handle_data(self,data):
  if not self.skip and data.strip():self.buf.append(data.strip())
MONTHS='January February March April May June July August September October November December'.split()
MON='|'.join(MONTHS+[m[:3] for m in MONTHS]); DATE=rf'(?:\d{{1,2}}\s+(?:{MON})|(?:{MON})\s+\d{{1,2}})'
# Require two complete dates with explicit year on both, or a single explicit dated day.
PAT=re.compile(rf'(?P<a>{DATE})\s*,?\s*2027(?:\s*(?:to|[-–—])\s*(?P<b>{DATE})\s*,?\s*2027)?',re.I)
def parse_date(s):
 p=s.split(); d,m=(p[0],p[1]) if p[0].isdigit() else (p[1],p[0]);return date(2027,[x[:3].lower() for x in MONTHS].index(m[:3].lower())+1,int(d))
def extract(html,tour):
 p=Blocks();p.feed(html);p.flush();out={}
 for line in p.parts:
  if len(line)>240 or re.search(r'provisional|tentative|subject to confirmation|estimated|TBC|TBD|202[0-689]|fan week|opening week|tickets|practice|doubles|junior|wheelchair',line,re.I):continue
  # Only accept a standalone stage label followed by dates; no prose inference.
  m=re.fullmatch(r'(?:(ATP|WTA|Men\u2019s|Women\u2019s|Men\'s|Women\'s)\s+)?(qualifying|qualifications|main draw)\s*[:–—-]?\s*(.+)',line,re.I)
  if not m:continue
  label,phase,raw=m.groups(); mapped={'atp':'ATP','wta':'WTA',"men's":'ATP',"women's":'WTA'}.get((label or '').lower().replace('’',"'"))
  if tour!='Joint' and mapped!=tour:continue
  if tour=='Joint' and label:continue
  hit=PAT.fullmatch(raw.strip())
  if not hit:continue
  try:a=parse_date(hit['a']);b=parse_date(hit['b'] or hit['a'])
  except ValueError:continue
  phase='Qualifying' if phase.lower()!='main draw' else 'Main draw'
  if not 0<=(b-a).days<=(7 if phase=='Qualifying' else 16):continue
  out.setdefault(phase,set()).add((str(a),str(b)))
 return out

def refresh(df,fetch):
 cache={}; details=[]; changes=[]; applied=0
 for tour,name,url in SOURCES:
  if url not in cache:
   try:cache[url]=(fetch(url),None)
   except Exception as e:cache[url]=(None,str(e)[:160])
  html,error=cache[url]; info={'tour':tour,'name':name,'url':url};details.append(info)
  if error:info.update(state='unavailable',detail=error);continue
  found=extract(html,tour); info['state']='no unambiguous explicit dates'
  base=df.tour.eq(tour)&df.name.eq(name)&df.phase.isin(['Tournament window','Main draw'])
  if base.sum()!=1:info['state']='review: tournament identity';continue
  idx=df.index[base][0];row=df.loc[idx]; md=found.get('Main draw',set());q=found.get('Qualifying',set())
  if len(md)>1 or len(q)>1:info['state']='review: conflicting dates';continue
  if row.status=='Confirmed stage':
   a,b=row.start,row.end
   if md and next(iter(md))!=(a,b):info['state']='review: conflicts with confirmed main draw';continue
  elif md:a,b=next(iter(md))
  else:info['state']='review: main draw not confirmed';continue
  if abs((date.fromisoformat(a)-date.fromisoformat(row.start)).days)>14:info['state']='review: date shift';continue
  q1,q2=next(iter(q)) if q else (None,None)
  if q1 and not (0<=(date.fromisoformat(a)-date.fromisoformat(q1)).days<=10 and q2<=a):info['state']='review: qualifying chronology';continue
  existing=df[df.tour.eq(tour)&df.name.eq(name)&df.phase.eq('Qualifying')]
  if q1 and len(existing) and (len(existing)!=1 or tuple(existing[['start','end']].iloc[0])!=(q1,q2)):info['state']='review: conflicts with confirmed qualifying';continue
  # Do not rewrite already confirmed records or their source on each run.
  if row.status=='Confirmed stage' and (not q1 or len(existing)):info['state']='confirmed snapshot retained';continue
  df,c=apply_verified(df,[(tour,name,a,b,q1,q2,url)]);changes.extend(c);applied+=len(c);info['state']='applied' if c else 'unchanged'
 return df,changes,{'state':'official pages checked; strict extraction','matched':applied,'detail':f'{len(cache)} unique pages attempted; {sum(e is None for _,e in cache.values())} accessible. New or changed stage records: {applied}.','checks':details}
