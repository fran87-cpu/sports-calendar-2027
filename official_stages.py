"""Conservative official schedule extraction; no inferred qualifying dates."""
import re
from datetime import date
from lxml import html as lh
import pandas as pd
from verified import STAGES, apply_verified
SOURCES=[(t,n,u) for t,n,a,b,q,r,u in STAGES]+[('Joint','Roland Garros','https://www.rolandgarros.com/en-us/'),('ATP','Miami','https://www.miamiopen.com/tournament/schedule/'),('WTA','Miami','https://www.miamiopen.com/tournament/schedule/')]
# Candidate official entry pages; access and schedule availability checked at runtime.
for tours,name,url in [('ATP','Monte-Carlo','https://montecarlotennismasters.com/'),('ATP WTA','Madrid','https://mutuamadridopen.com/'),('ATP WTA','Rome','https://www.internazionalibnlditalia.com/'),('ATP','Toronto','https://nationalbankopen.com/'),('WTA','Montreal','https://nationalbankopen.com/'),('ATP WTA','Cincinnati','https://cincinnatiopen.com/'),('ATP','Shanghai','https://en.rolexshanghaimasters.com/'),('ATP','Paris','https://www.rolexparismasters.com/'),('WTA','Doha','https://www.qatartennis.org/'),('WTA','Dubai','https://dubaidutyfreetennischampionships.com/'),('WTA','Beijing','https://www.chinaopen.com/'),('WTA','Wuhan','https://www.wuhanopen.com/')]:
 for tour in tours.split(): SOURCES.append((tour,name,url))
MONTHS='January February March April May June July August September October November December'.split()
MON='(?:'+'|'.join(MONTHS+[m[:3] for m in MONTHS])+')'
D=r'\d{1,2}'; SEP=r'\s*(?:[-–—]|to)\s*'; Y=r'\s*,?\s*2027'
BAD=re.compile(r'provisional|tentative|subject to confirmation|estimated|\bTBC\b|\bTBD\b|\b202[0-689]\b|fan week|opening week|practice|doubles|junior|wheelchair|\bif\b|expected',re.I)
LABEL=r"(?:(ATP|WTA|Men['’]s|Women['’]s)\s+)?(qualifying|qualifications|main draw)"
def dates(raw,year=False):
 raw=' '.join(raw.split()).strip(' .:'); explicit=bool(re.search(r'\b2027\b',raw))
 if not (year or explicit) or BAD.search(raw):return None
 raw=re.sub(Y,'',raw).strip()
 patterns=[(rf'({MON})\s+({D}){SEP}({D})',lambda g:(g[0],g[1],g[0],g[2])),(rf'({D}){SEP}({D})\s+({MON})',lambda g:(g[2],g[0],g[2],g[1])),(rf'({MON})\s+({D}){SEP}({MON})\s+({D})',lambda g:g),(rf'({D})\s+({MON}){SEP}({D})\s+({MON})',lambda g:(g[1],g[0],g[3],g[2])),(rf'({MON})\s+({D})',lambda g:(g[0],g[1],g[0],g[1])),(rf'({D})\s+({MON})',lambda g:(g[1],g[0],g[1],g[0]))]
 for pat,convert in patterns:
  m=re.fullmatch(pat,raw,re.I)
  if m:
   m1,d1,m2,d2=convert(m.groups())
   try:return tuple(str(date(2027,[x[:3].lower() for x in MONTHS].index(m[:3].lower())+1,int(d))) for m,d in [(m1,d1),(m2,d2)])
   except ValueError:return None
 return None
def extract(html,tour,name=''):
 root=lh.fromstring(html); out={}; evidence=[]
 for node in root.xpath('//script|//style|//nav|//footer|//header'):node.drop_tree()
 # Year inheritance only from a nearby explicit schedule heading, not a copyright or page title.
 heading=''; table_rows={}
 for node in root.xpath('//h1|//h2|//h3|//h4|//p|//li|//tr'):
  line=' '.join(node.text_content().split()); tag=node.tag
  if tag.startswith('h'):
   heading=line;continue
  if node.xpath('ancestor::tr') or BAD.search(line) or len(line)>350:continue
  context=heading
  if BAD.search(context):continue
  year=bool(re.search(r'\b2027\b',context) and re.search(r'schedule|dates|programme|calendar',context,re.I))
  # Generic shared-site pages must identify the tour on the same row or heading.
  cells=[' '.join(c.text_content().split()) for c in node.xpath('./th|./td')]
  options=[line]
  if len(cells)==2:options+=[': '.join(cells),': '.join(cells[::-1])]
  for candidate in options:
   m=re.fullmatch(LABEL+r'\s*[:–—-]?\s*(.+)',candidate,re.I)
   if not m:continue
   label,phase,raw=m.groups(); mapped={'atp':'ATP','wta':'WTA',"men's":'ATP',"women's":'WTA'}.get((label or '').lower().replace('’',"'"))
   if not mapped:
    labels=set(re.findall(r"\b(?:ATP|WTA)\b",context.upper())); mapped=next(iter(labels)) if len(labels)==1 else None
   if (tour!='Joint' and mapped!=tour) or (tour=='Joint' and mapped):continue
   # Canada shares a site across two cities; require city in local evidence.
   if name in ('Toronto','Montreal') and name.lower() not in (context+' '+line).lower():continue
   pair=dates(raw,year)
   if not pair:continue
   phase='Main draw' if phase.lower()=='main draw' else 'Qualifying'; duration=(date.fromisoformat(pair[1])-date.fromisoformat(pair[0])).days
   if not 0<=duration<=(7 if phase=='Qualifying' else 16):continue
   out.setdefault(phase,set()).add(pair); item={'phase':phase,'dates':list(pair),'text':line,'heading':context}
   if item not in evidence:evidence.append(item)
 return out,evidence

def refresh(df,fetch):
 cache={}; details=[]; changes=[]
 for tour,name,url in SOURCES:
  info={'tour':tour,'name':name,'url':url};details.append(info)
  if url not in cache:
   try:cache[url]=(fetch(url),None)
   except Exception as e:cache[url]=(None,str(e)[:160])
  html,error=cache[url]
  if error:info.update(state='unavailable',detail=error);continue
  try:found,evidence=extract(html,tour,name)
  except Exception as e:info.update(state='review: parse error',detail=str(e)[:160]);continue
  info['evidence']=evidence; info['stage_results']={}
  base=df.tour.eq(tour)&df.name.eq(name)&df.phase.isin(['Tournament window','Main draw'])
  if base.sum()!=1:info['state']='review: tournament identity';continue
  row=df.loc[base].iloc[0].to_dict(); local=[]
  for phase in ['Main draw','Qualifying']:
   result=info['stage_results']; pairs=found.get(phase,set()); existing=df.tour.eq(tour)&df.name.eq(name)&df.phase.eq(phase)&df.status.eq('Confirmed stage')
   if not pairs:result[phase]='snapshot retained; not independently reconfirmed' if existing.any() else 'no explicit dates';continue
   if len(pairs)!=1 or existing.sum()>1:result[phase]='review: conflicting dates';continue
   a,b=next(iter(pairs))
   if existing.any():result[phase]='independently reconfirmed' if tuple(df.loc[existing,['start','end']].iloc[0])==(a,b) else 'review: conflicts with confirmed dates';continue
   anchor=date.fromisoformat(row['start']); delta=(date.fromisoformat(a)-anchor).days
   if abs(delta)>14 or (phase=='Qualifying' and (delta>0 or b>row['start'])):result[phase]='review: chronology';continue
   if phase=='Main draw':
    q=df[df.tour.eq(tour)&df.name.eq(name)&df.phase.eq('Qualifying')]
    if len(q) and any(q.end>a):result[phase]='review: qualifying chronology';continue
    df,c=apply_verified(df,[(tour,name,a,b,None,None,url)]);local.extend(c);row.update(start=a,end=b)
   else:
    if (df.tour.eq(tour)&df.name.eq(name)&df.phase.eq(phase)).any():result[phase]='review: existing unverified qualifying';continue
    df=pd.concat([df,pd.DataFrame([dict(row,phase=phase,start=a,end=b,status='Confirmed stage',source=url,reference=url)])],ignore_index=True);local.append(f'{tour} {name}: confirmed qualifying added')
   result[phase]='applied'
  changes.extend(local);info['state']='applied' if local else 'checked; see stage results'
 return df,changes,{'state':'official pages checked; conservative extraction','matched':len(changes),'detail':f'{len(cache)} unique pages attempted; {sum(e is None for _,e in cache.values())} accessible. New or changed stage records: {len(changes)}.','checks':details}
