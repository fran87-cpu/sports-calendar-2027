"""Conservative daily refresh. Unmatched records are reported, never deleted."""
import csv, json, re, unicodedata, io
from pathlib import Path
from datetime import datetime, timezone, timedelta
import requests
import pandas as pd
ROOT=Path(__file__).parent
URL='https://www.tennismajors.com/atp/atp-and-wta-2027-calendars-all-the-tournaments-and-dates-of-the-season-868131.html'
CH='https://www.atptour.com/en/atp-challenger-tour/calendar?year=2027'
def norm(s):
 return re.sub(r'[^a-z0-9]','',unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower())
def fetch(url):
 r=requests.get(url,timeout=45,headers={'User-Agent':'SportsCalendar/1.1 (public calendar reader)'});r.raise_for_status();return r.text
def tables(html):return pd.read_html(io.StringIO(html))
def main():
 path=ROOT/'tennis_2027.csv'; df=pd.read_csv(path,dtype=str).fillna(''); archive=df[~df.start.str.startswith('2027-')].copy(); df=df[df.start.str.startswith('2027-')].copy(); changes=[]; report={}; now=datetime.now(timezone.utc).isoformat(); old=json.loads((ROOT/'update_status.json').read_text()) if (ROOT/'update_status.json').exists() else {}; history=old.get('history',[])
 try:
  candidates=[t for t in tables(fetch(URL)) if {'Player','Start','Category','Surface'}<=set(t.columns)]
  if len(candidates)!=2:raise ValueError('Expected two calendar tables')
  for tour,t in zip(['ATP','WTA'],candidates):
   proposed=[]; unmatched=[]; seen=set()
   for idx,row in df[df.tour.eq(tour)&df.category.ne('ATP Challenger 175')&df.phase.eq('Tournament window')].iterrows():
    name=row['name']; alias={'London Queens':'Queens Club','ATP Finals Turin':'Nitto ATP Finals Turin','Next Gen ATP Finals (week)':'Next Gen ATP Finals','WTA Finals Charlotte (week)':'WTA Finals','Paris':'Paris Masters'}.get(name,name)
    matches=[]
    for j,r in t.iterrows():
     cat=norm(r['Category']); expected=norm(row['category'].replace(tour+' ','')); cat={'masters1000':'1000'}.get(cat,cat)
     if (cat==expected or (row['category']==tour+' Finals' and 'finals' in cat)) and norm(alias) in norm(r['Player']):matches.append((j,r))
    if len(matches)!=1 or matches[0][0] in seen:unmatched.append(name);continue
    j,r=matches[0];seen.add(j)
    raw=str(r['Start']).strip()
    if not re.fullmatch(r'[A-Za-z]{3} \d{1,2}',raw):continue
    start=datetime.strptime(raw+' 2027','%b %d %Y').date(); previous=datetime.fromisoformat(row['start']).date()
    if start!=previous:proposed.append((idx,start,previous))
   if len(seen)<0.8*len(df[df.tour.eq(tour)&df.category.ne('ATP Challenger 175')&df.phase.eq('Tournament window')]):report[tour]={'state':'rejected: insufficient matches','matched':len(seen),'unmatched':unmatched};continue
   if len(proposed)>5:report[tour]={'state':'review: too many date changes','unmatched':unmatched};continue
   for idx,start,previous in proposed:
    row=df.loc[idx]; duration=datetime.fromisoformat(row['end']).date()-previous
    if row['status']=='Published window' or abs((start-previous).days)>14:unmatched.append(row['name']+' (date change needs review)');continue
    df.loc[idx,['start','end','status','reference']]=[str(start),str(start+duration),'Estimated end',URL];changes.append(f'{tour} {row["name"]}: {previous} → {start} (end estimated)')
   report[tour]={'state':'checked secondary source','matched':len(seen),'unmatched':unmatched,'last_success':now}
 except Exception as e:
  for tour in ['ATP','WTA']:report.setdefault(tour,{'state':'failed; retained snapshot','detail':str(e)[:300]})
 try:
  from challenger import read_challengers, FALLBACK
  found, total = read_challengers(fetch(FALLBACK))
  for name,a,b,surface in found:
   mask=df.category.eq('ATP Challenger 175') & df.name.map(norm).eq(norm(name)) & df.phase.eq('Tournament window')
   if mask.sum()>1:continue
   row=dict(sport='Tennis',tour='ATP',category='ATP Challenger 175',name=name,start=a,end=b,surface=surface,phase='Tournament window',status='Secondary window; stage unverified',source=FALLBACK,reference=FALLBACK)
   if mask.any():
    if df.loc[mask,['start','end']].iloc[0].tolist()!=[a,b]:
     changes.append(f'Challenger 175 {name}: dates updated');df.loc[mask,list(row)]=list(row.values())
   else:df=pd.concat([df,pd.DataFrame([row])],ignore_index=True);changes.append(f'Challenger 175 {name}: added')
  report['Challenger 175']={'state':'secondary calendar checked; partial coverage','last_success':now,'matched':len(found),'category_counts':__import__('challenger').last_counts,'detail':f'{total} dated 2027 Challenger rows inspected; {len(found)} explicitly classified 175. Missing events are not deleted.'}
 except Exception as e:report['Challenger 175']={'state':'unverified; retained snapshot','detail':str(e)[:300]}
 for k,v in report.items():
  if 'last_success' not in v and old.get('sources',{}).get(k,{}).get('last_success'):v['last_success']=old['sources'][k]['last_success']
 from verified import apply_verified
 df, verified_changes = apply_verified(df)
 changes.extend(verified_changes)
 from official_stages import refresh
 df, official_changes, report['Official stage discovery'] = refresh(df,fetch)
 changes.extend(official_changes)
 report['Challenger 175']['watchlist']='Bordeaux: 10–16 May 2027 announced; 2027 category pending verification. https://tournoi-primrosebordeaux.com/'
 report['Verified stages']={'state':'curated official schedules applied','matched':int(df.phase.eq('Qualifying').sum()),'main_draw_count':int((df.phase.eq('Main draw')&df.status.eq('Confirmed stage')).sum()),'detail':'Matched counts qualifying records; curated dates plus strict official-page discovery.'}
 df=pd.concat([df,archive],ignore_index=True)
 from future_calendar import refresh_year
 current=datetime.now(timezone.utc).year
 for year in sorted({current,current+1}-{2027}):
  mask=df.start.str.startswith(str(year)+'-'); part=df[mask].copy(); rest=df[~mask].copy()
  part,c,r=refresh_year(part,fetch,year); changes.extend(c);report.update(r)
  try:
   found,total=read_challengers(fetch(FALLBACK),year)
   for name,a,b,surface in found:
    m=part.category.eq('ATP Challenger 175')&part.name.map(norm).eq(norm(name))&part.phase.eq('Tournament window')
    row=dict(sport='Tennis',tour='ATP',category='ATP Challenger 175',name=name,start=a,end=b,surface=surface,phase='Tournament window',status='Secondary window; stage unverified',source=FALLBACK,reference=FALLBACK)
    if not m.any():part=pd.concat([part,pd.DataFrame([row])],ignore_index=True);changes.append(f'{year} Challenger 175 {name}: added')
    elif m.sum()==1 and part.loc[m,['start','end']].iloc[0].tolist()!=[a,b]:part.loc[m,list(row)]=list(row.values());changes.append(f'{year} Challenger 175 {name}: updated')
   report[f'Challenger 175 {year}']={'state':'secondary calendar checked','matched':len(found)}
  except Exception as e:report[f'Challenger 175 {year}']={'state':'pending; retained snapshot','detail':str(e)[:200]}
  part,c,r=refresh(part,fetch,year=year);changes.extend(c);report[f'Official stages {year}']=r
  df=pd.concat([rest,part],ignore_index=True)
 if changes:df.to_csv(path,index=False)
 try:
  from snooker import refresh as refresh_snooker
  c,report['WST']=refresh_snooker(ROOT/'snooker.csv',fetch);changes.extend(c)
  report['WST']['last_success']=now
 except Exception as e:report['WST']={'state':'pending; retained snapshot','detail':str(e)[:300]}
 if changes:history.append({'at':now,'changes':changes})
 (ROOT/'update_status.json').write_text(json.dumps({'last_attempt':now,'sources':report,'history':history[-100:]},indent=2,ensure_ascii=False)+'\n')
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()
