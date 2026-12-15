import re, io
from datetime import datetime
import pandas as pd
FALLBACK='https://www.workbenchsteve.com/protennis/calendar/atp-challenger/'
last_counts={}
def read_challengers(html,year=2027):
 last_counts.clear()
 found=[];total=0
 for t in pd.read_html(io.StringIO(html)):
  t.columns=[str(c).strip().lower() for c in t.columns]
  if not {'dates','tournament','level','surface'}<=set(t.columns):continue
  for _,r in t.iterrows():
   level=str(r['level']).strip()
   if not re.fullmatch(r'ATP Challenger (50|75|100|125|175)',level,re.I):continue
   raw=str(r['dates']).strip()
   m=re.fullmatch(r'(\d{1,2})(?: ([A-Za-z]{3}))? to (\d{1,2}) ([A-Za-z]{3}) ('+str(year)+')',raw)
   if not m:continue
   d,mon,e,emon,y=m.groups(); a=datetime.strptime(f'{d} {mon or emon} {y}','%d %b %Y').date();b=datetime.strptime(f'{e} {emon} {y}','%d %b %Y').date()
   if not 0<=(b-a).days<=14:continue
   total+=1
   last_counts[level]=last_counts.get(level,0)+1
   if level.lower()=='atp challenger 175':found.append((str(r['tournament']),str(a),str(b),str(r['surface'])))
 if not total:raise ValueError('No supported explicitly dated Challenger rows; snapshot retained')
 return found,total
