"""Curated stage dates, reviewed 2026-12-15. No inferred qualifying dates."""
import pandas as pd
AO='https://ausopen.com/articles/news/australian-open-2027-dates-announced'
IW='https://bnpparibasopen.com/visit/faqs'
# Explicit official stage schedules only. AO opening week is not a qualifying schedule.
STAGES=[('Joint','Australian Open','2027-01-17','2027-01-31',None,None,AO),
 ('ATP','Indian Wells','2027-03-03','2027-03-14','2027-02-28','2027-03-02',IW),
 ('WTA','Indian Wells','2027-03-03','2027-03-14','2027-02-28','2027-03-02',IW)]
def apply_verified(df):
 changes=[]
 for tour,name,a,b,q1,q2,url in STAGES:
  mask=df.tour.eq(tour)&df.name.eq(name)&df.phase.isin(['Tournament window','Main draw'])
  if mask.sum()!=1:continue
  idx=df.index[mask][0]; base=df.loc[idx].to_dict()
  for phase,start,end in [('Main draw',a,b),('Qualifying',q1,q2)]:
   if not start:continue
   row=dict(base,phase=phase,start=start,end=end,status='Confirmed stage',source=url,reference=url)
   if phase=='Main draw': target=idx
   else:
    q=df.tour.eq(tour)&df.name.eq(name)&df.phase.eq(phase)
    if q.sum()>1:continue
    target=df.index[q][0] if q.any() else None
   if target is None:
    df=pd.concat([df,pd.DataFrame([row])],ignore_index=True);changes.append(f'{tour} {name}: confirmed {phase} added')
   elif any(df.loc[target,k]!=v for k,v in row.items()):
    df.loc[target,list(row)]=list(row.values());changes.append(f'{tour} {name}: confirmed {phase} updated')
 return df,changes
