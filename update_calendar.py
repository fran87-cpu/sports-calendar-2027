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
 path=ROOT/'tennis_2027.csv'; df=pd.read_csv(path,dtype=str).fillna(''); changes=[]; report={}; now=datetime.now(timezone.utc).isoformat(); old=json.loads((ROOT/'update_status.json').read_text()) if (ROOT/'update_status.json').exists() else {}; history=old.get('history',[])
 try:
  candidates=[t for t in tables(fetch(URL)) if {'Player','Start','Category','Surface'}<=set(t.columns)]
  if len(candidates)!=2:raise ValueError('Expected two calendar tables')
  for tour,t in zip(['ATP','WTA'],candidates):
   proposed=[]; unmatched=[]; seen=set()
   for idx,row in df[df.tour.eq(tour)].iterrows():
    name=row['name']; alias={'London Queens':'Queens Club','ATP Finals Turin':'ATP Finals','Next Gen ATP Finals (week)':'Next Gen ATP Finals','WTA Finals Charlotte (week)':'WTA Finals','Paris':'Paris Masters'}.get(name,name)
    matches=[]
    for j,r in t.iterrows():
     cat=norm(r['Category']); expected=norm(row['category'].replace(tour+' ','')); cat={'masters1000':'1000'}.get(cat,cat)
     if cat==expected and norm(alias) in norm(r['Player']):matches.append((j,r))
    if len(matches)!=1 or matches[0][0] in seen:unmatched.append(name);continue
    j,r=matches[0];seen.add(j)
    raw=str(r['Start']).strip()
    if not re.fullmatch(r'[A-Za-z]{3} \d{1,2}',raw):continue
    start=datetime.strptime(raw+' 2027','%b %d %Y').date(); previous=datetime.fromisoformat(row['start']).date()
    if start!=previous:proposed.append((idx,start,previous))
   if len(seen)<0.8*len(df[df.tour.eq(tour)]):report[tour]={'state':'rejected: insufficient matches','matched':len(seen),'unmatched':unmatched};continue
   if len(proposed)>5:report[tour]={'state':'review: too many date changes','unmatched':unmatched};continue
   for idx,start,previous in proposed:
    row=df.loc[idx]; duration=datetime.fromisoformat(row['end']).date()-previous
    if row['status']=='Published window' or abs((start-previous).days)>14:unmatched.append(row['name']+' (date change needs review)');continue
    df.loc[idx,['start','end','status','reference']]=[str(start),str(start+duration),'Estimated end',URL];changes.append(f'{tour} {row["name"]}: {previous} → {start} (end estimated)')
   report[tour]={'state':'checked secondary source','matched':len(seen),'unmatched':unmatched,'last_success':now}
 except Exception as e:
  for tour in ['ATP','WTA']:report.setdefault(tour,{'state':'failed; retained snapshot','detail':str(e)[:300]})
 try:
  html=fetch(CH); ts=tables(html); found=[]
  # Only accept explicitly dated, explicitly classified rows; no year inference.
  for t in ts:
   t.columns=[str(c).strip().lower() for c in t.columns]
   if not {'city','category','start','end'}<=set(t.columns):continue
   for _,r in t.iterrows():
    if norm(r['category']) not in {'challenger175','atpchallenger175','175'}:continue
    a,b=[datetime.strptime(str(r[c]),'%Y-%m-%d').date() for c in ['start','end']]
    if a.year!=2027 or not 0<=(b-a).days<=14:continue
    found.append((str(r['city']),str(a),str(b),str(r.get('surface',''))))
  if not found:raise ValueError('No explicitly dated 2027 Challenger 175 rows in supported table format; coverage unverified')
  for name,a,b,surface in found:
   mask=df.category.eq('ATP Challenger 175') & df.name.map(norm).eq(norm(name))
   if mask.sum()>1:continue
   row=dict(sport='Tennis',tour='ATP',category='ATP Challenger 175',name=name,start=a,end=b,surface=surface,phase='Tournament window',status='Published window',source=CH,reference=CH)
   if mask.any():
    if df.loc[mask,['start','end']].iloc[0].tolist()!=[a,b]:changes.append(f'Challenger 175 {name}: dates updated');df.loc[mask,list(row)]=list(row.values())
   else:df=pd.concat([df,pd.DataFrame([row])],ignore_index=True);changes.append(f'Challenger 175 {name}: added')
  report['Challenger 175']={'state':'checked','last_success':now,'matched':len(found)}
 except Exception as e:report['Challenger 175']={'state':'unverified; retained snapshot','detail':str(e)[:300]}
 for k,v in report.items():
  if 'last_success' not in v and old.get('sources',{}).get(k,{}).get('last_success'):v['last_success']=old['sources'][k]['last_success']
 if changes:df.to_csv(path,index=False);history.append({'at':now,'changes':changes})
 (ROOT/'update_status.json').write_text(json.dumps({'last_attempt':now,'sources':report,'history':history[-100:]},indent=2,ensure_ascii=False)+'\n')
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()
