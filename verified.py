"""Curated stage dates, reviewed 2026-12-15. No inferred qualifying dates."""
import pandas as pd
AO='https://ausopen.com/articles/news/australian-open-2027-dates-announced'
IW='https://bnpparibasopen.com/schedule/competition'
ASB='https://www.asbclassic.co.nz/en/information/frequently-asked-questions'
# Explicit official stage schedules only. AO opening week is not a qualifying schedule.
STAGES=[('Joint','Australian Open','2027-01-17','2027-01-31',None,None,AO),
 ('ATP','Indian Wells','2027-03-03','2027-03-14','2027-03-01','2027-03-02',IW),
 ('WTA','Indian Wells','2027-03-03','2027-03-14','2027-02-28','2027-03-02',IW),
 ('ATP','Auckland','2027-01-11','2027-01-16','2027-01-09','2027-01-10',ASB),
 ('WTA','Auckland','2027-01-04','2027-01-10','2027-01-02','2027-01-03',ASB),
 ('Joint','Wimbledon','2027-06-28','2027-07-11',None,None,'https://www.wimbledon.com/en_GB/atoz/dates.html'),
 ('Joint','US Open','2027-08-29','2027-09-12',None,None,'https://www.usopen.org/en_US/news/articles/2026-12-10/2027_us_open_tournament_dates_main_draw_fan_week_and_more.html')]
def apply_verified(df, stages=STAGES):
 changes=[]
 for tour,name,a,b,q1,q2,url in stages:
  mask=df.start.str[:4].eq(a[:4])&df.tour.eq(tour)&df.name.eq(name)&df.phase.isin(['Tournament window','Main draw'])
  if mask.sum()!=1:continue
  idx=df.index[mask][0]; base=df.loc[idx].to_dict()
  for phase,start,end in [('Main draw',a,b),('Qualifying',q1,q2)]:
   if not start:continue
   row=dict(base,phase=phase,start=start,end=end,status='Confirmed stage',source=url,reference=url)
   if phase=='Main draw': target=idx
   else:
    q=df.start.str[:4].eq(a[:4])&df.tour.eq(tour)&df.name.eq(name)&df.phase.eq(phase)
    if q.sum()>1:continue
    target=df.index[q][0] if q.any() else None
   if target is None:
    df=pd.concat([df,pd.DataFrame([row])],ignore_index=True);changes.append(f'{tour} {name}: confirmed {phase} added')
   elif any(df.loc[target,k]!=v for k,v in row.items()):
    df.loc[target,list(row)]=list(row.values());changes.append(f'{tour} {name}: confirmed {phase} updated')
 return df,changes
