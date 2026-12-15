"""Import only explicitly dated rows from year-specific official calendar tables.
Unsupported layouts fail closed; never copy last year's dates into a new season.
"""
import io,re
from datetime import date
import pandas as pd
SOURCES={'ATP':'https://www.atptour.com/en/tournaments?year={year}','WTA':'https://www.wtatennis.com/tournaments/{year}'}
def read_calendar(markup,tour,year,url):
 rows=[]
 for table in pd.read_html(io.StringIO(markup)):
  table.columns=[str(c).strip().lower() for c in table.columns]
  def col(*names):return next((n for n in names if n in table.columns),None)
  name=col('tournament','event','name'); cat=col('category','level'); start=col('start','start date'); end=col('end','end date')
  if not all([name,cat,start,end]):continue
  for _,r in table.iterrows():
   level=str(r[cat]).strip(); m=re.fullmatch(r'(?:(?:ATP|WTA)\s+)?(?:Masters\s+)?(250|500|1000|Finals)',level,re.I)
   category=tour+' '+m[1].title() if m else 'Grand Slam' if level.lower()=='grand slam' else None
   if not category:continue
   a,b=str(r[start]),str(r[end]);
   if not all(re.search(rf'\b{year}\b',s) and not re.search(r'\b20\d\d\b',s.replace(str(year),'')) for s in (a,b)):continue
   try:a,b=[pd.to_datetime(s,errors='raise').date() for s in (a,b)]
   except (ValueError,TypeError):continue
   if a.year!=year or b.year!=year or not 0<=(b-a).days<=21:continue
   n=str(r[name]).strip()
   if not n or n.lower()=='nan':continue
   rows.append(dict(sport='Tennis',tour='Joint' if category=='Grand Slam' else tour,category=category,name=n,start=str(a),end=str(b),surface=str(r.get('surface','')),phase='Tournament window',status='Published window',source=url,reference=url))
 if not rows:raise ValueError('No supported explicitly dated calendar rows; layout or publication pending')
 return rows

def refresh_year(df,fetch,year):
 changes=[]; report={}
 for tour,template in SOURCES.items():
  url=template.format(year=year)
  try:
   rows=read_calendar(fetch(url),tour,year,url)
   for row in rows:
    mask=df.tour.eq(row['tour'])&df.name.str.casefold().eq(row['name'].casefold())&df.category.eq(row['category'])&df.phase.isin(['Tournament window','Main draw'])
    if not mask.any():df=pd.concat([df,pd.DataFrame([row])],ignore_index=True);changes.append(f"{year} {row['name']}: published window added")
    elif mask.sum()==1 and df.loc[mask,'phase'].iloc[0]=='Tournament window' and df.loc[mask,['start','end']].iloc[0].tolist()!=[row['start'],row['end']]:
     df.loc[mask,list(row)]=list(row.values());changes.append(f"{year} {row['name']}: published window updated")
   report[f'{tour} {year}']={'state':'official calendar checked','matched':len(rows),'url':url}
  except Exception as e:report[f'{tour} {year}']={'state':'pending or unsupported; retained snapshot','detail':str(e)[:200],'url':url}
 return df,changes,report
