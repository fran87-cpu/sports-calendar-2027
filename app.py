from pathlib import Path
from datetime import date,timedelta
import calendar as cal
import json
import pandas as pd
import streamlit as st
from streamlit_calendar import calendar
st.set_page_config(page_title='Sports Calendar',layout='wide')

ROOT=Path(__file__).parent
cols='sport tour category name start end surface phase status source reference'.split()
extra={'ATP':['ATP Challenger 175']}
colors={'WST event':'#15803d','Grand Slam':'#b45309','ATP 1000':'#2563eb','ATP 500':'#0284c7','ATP 250':'#0f766e','WTA 1000':'#9333ea','WTA 500':'#be185d','WTA 250':'#a21caf','Team event':'#4d7c0f','ATP Finals':'#b91c1c','WTA Finals':'#b91c1c'}
def load(file):
 df=pd.read_csv(file,dtype=str).fillna('')
 if not set(cols)<=set(df):raise ValueError('Missing required CSV columns: '+', '.join(set(cols)-set(df)))
 for c in ['start','end']:df[c]=pd.to_datetime(df[c],format='%Y-%m-%d',errors='raise')
 if (df.end<df.start).any():raise ValueError('End date precedes start date')
 return df[cols]
df=load(ROOT/'tennis_2027.csv')
if (ROOT/'snooker.csv').exists():df=pd.concat([df,load(ROOT/'snooker.csv')],ignore_index=True)
with st.sidebar:
 st.header('Filters')
 upload=st.file_uploader('Add tournament CSV',type='csv')
 if upload:
  try:df=pd.concat([df,load(upload)],ignore_index=True).drop_duplicates(['sport','tour','category','name','start','phase'],keep='last')
  except Exception as e:st.error(str(e))
 allowed={'ATP 1000','ATP 500','ATP 250','ATP Finals','ATP Challenger 175','WTA 1000','WTA 500','WTA 250','WTA Finals','Grand Slam','Team event','WST event'}
 df=df[df.category.isin(allowed)].copy()
 sports=st.multiselect('Sport',sorted(df.sport.unique()),default=sorted(df.sport.unique()))
 tours=st.multiselect('Tour',sorted(set(df.tour)|set(extra)),default=sorted(df.tour.unique()))
 cats=sorted(set(df.category)|{c for cs in extra.values() for c in cs})
 selected=st.multiselect('Category (empty = all)',cats)
 search=st.text_input('Tournament search')
 published=st.checkbox('Published windows and confirmed stages only')
 stages=st.multiselect('Tournament stage',['Qualifying','Main draw','Tournament window'],default=['Qualifying','Main draw','Tournament window'])
 teams=st.checkbox('Include team events',value=False)
 view=st.radio('View',['Monthly','Weekly','Daily','Yearly','List'])
 years=sorted(set(df.start.dt.year)|{date.today().year,date.today().year+1})
 default=date.today().year if date.today().year in set(df.start.dt.year) else min(set(df.start.dt.year),default=date.today().year)
 year=st.selectbox('Year',years,index=years.index(default))
 day=st.date_input('Go to date',date.today() if year==date.today().year else date(year,1,1),min_value=date(year,1,1),max_value=date(year,12,31),key=f'date-{year}')
st.title(f'{year} Sports Calendar · V2.0')
df=df[(df.start.dt.year<=year)&(df.end.dt.year>=year)].copy() 
filtered=df[df.sport.isin(sports)&df.tour.isin(tours)].copy()
filtered=filtered[filtered.phase.isin(stages)]
if not teams:filtered=filtered[filtered.category.ne('Team event')]
if selected:filtered=filtered[filtered.category.isin(selected)]
if search:filtered=filtered[filtered.name.str.contains(search,case=False,regex=False)]
filtered=filtered[(filtered.phase.ne('Qualifying'))|filtered.status.eq('Confirmed stage')|((filtered.tour=='WST')&filtered.status.eq('Published window'))]
if published:filtered=filtered[filtered.status.isin(['Published window','Confirmed stage'])]
st.caption(f'{len(filtered)} matching tournament records · dates inclusive')
st.info('Estimated dates are marked *. Challenger 175 coverage remains partial; empty days do not prove no events are scheduled.')
status=json.loads((ROOT/'update_status.json').read_text())
with st.sidebar.expander('Data status',expanded=True):
 st.caption('Last attempt: '+str(status.get('last_attempt') or 'Not run yet'))
 for name,info in status.get('sources',{}).items():
  st.write(name+': '+info['state'])
  if info.get('last_success'):st.caption('Last successful check: '+info['last_success'])
  if info.get('detail'):st.caption(info['detail'])
  if info.get('watchlist'):st.caption(info['watchlist'])
  if 'main_draw_count' in info:st.caption(f"Confirmed main draws: {info['main_draw_count']}")
  if info.get('category_counts'):st.write(info['category_counts'])
  if 'matched' in info:st.caption(f"Matched: {info['matched']}")
with st.expander('Calendar change log / review queue'):
 for item in reversed(status.get('history',[])):st.write(item['at'],item['changes'])
 for name,info in status.get('sources',{}).items():
  if info.get('unmatched'):st.write(name+' — review:',info['unmatched'])
  if info.get('checks'):st.dataframe(pd.DataFrame(info['checks']),hide_index=True)

def label(r):
 return f'{r.name} ({r.category}) · '+{'Qualifying':'Q','Main draw':'MD'}.get(r.phase,'Window')
def event_color(r):
 return '#64748b' if r.phase=='Qualifying' else colors.get(r.category,'#475569')
st.caption('Q = qualifying (grey) · MD = main draw (category colour) · Window = stage dates not verified')
def active(a,b):return filtered[(filtered.start<=pd.Timestamp(b))&(filtered.end>=pd.Timestamp(a))].sort_values(['start','category','name'])
def daily(a,b):
 for i in range((b-a).days+1):
  dt=a+timedelta(days=i); st.markdown('**'+dt.strftime('%A, %d %B')+'**')
  subset=active(dt,dt)
  if subset.empty:st.caption('No matching records')
  for r in subset.itertuples():st.markdown(f':{ "blue" if r.tour=="ATP" else "violet" if r.tour=="WTA" else "orange" }[{label(r)}]'+(' · estimated/provisional' if r.status not in ['Published window','Confirmed stage'] else ''))
if view in ['Monthly','Weekly']:
 events=[dict(title=label(r)+(' *' if r.status not in ['Published window','Confirmed stage'] else ''),start=r.start.date().isoformat(),end=(r.end+pd.Timedelta(days=1)).date().isoformat(),allDay=True,backgroundColor=event_color(r),borderColor=event_color(r),extendedProps={'status':r.status,'source':r.source,'phase':r.phase}) for r in filtered.itertuples()]
 result=calendar(events=events,options={'initialView':'dayGridMonth' if view=='Monthly' else 'dayGridWeek','initialDate':day.isoformat(),'firstDay':1,'height':'auto','headerToolbar':{'left':'prev,next today','center':'title','right':'dayGridMonth,dayGridWeek'},'dayMaxEvents':False},key=f'{view}-{day}')
 if result.get('eventClick'):
  e=result['eventClick']['event'];st.write(e.get('title'));st.write(e.get('extendedProps',{}))
 if view=='Weekly':
  monday=day-timedelta(days=day.weekday());st.subheader('Daily breakdown for selected week');daily(monday,monday+timedelta(days=6))
elif view=='Daily':daily(day,day)
elif view=='Yearly':
 for m in range(1,13):
  a=date(year,m,1);b=date(year,m,cal.monthrange(year,m)[1]);sub=active(a,b)
  with st.expander(f'{a:%B} — {len(sub)} events'):st.dataframe(sub[['name','category','start','end','phase','status']],hide_index=True)
else:st.dataframe(filtered,hide_index=True)
st.download_button('Download filtered CSV',filtered.to_csv(index=False,date_format='%Y-%m-%d'),f'sports_calendar_{year}.csv','text/csv')
with st.expander('Coverage and official sources'):
 st.write(df.groupby(['tour','category']).size().rename('Records'))
 st.markdown('Daily GitHub refresh uses a secondary main-tour calendar and checks a secondary Challenger calendar. [ATP Challenger](https://www.atptour.com/en/atp-challenger-tour) · [WTA](https://www.wtatennis.com/tournaments) · [ITF](https://www.itftennis.com/en/tournament-calendar/) · [UTR](https://www.utrsports.net/) · [Billie Jean King Cup](https://www.billiejeankingcup.com/)')
 st.download_button('Blank import template',','.join(cols)+'\n','import_template.csv','text/csv')
