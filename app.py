from pathlib import Path
from datetime import date,timedelta
import calendar as cal
import pandas as pd
import streamlit as st
from streamlit_calendar import calendar
st.set_page_config(page_title='2027 Sports Calendar',layout='wide')
st.title('2027 Sports Calendar')
ROOT=Path(__file__).parent
cols='sport tour category name start end surface phase status source reference'.split()
extra={'ATP':['ATP Challenger 175','ATP Challenger 125','ATP Challenger 100','ATP Challenger 75','ATP Challenger 50'],'WTA':['WTA 125'],'ITF':['ITF M15','ITF M25','ITF W15','ITF W35','ITF W50','ITF W75','ITF W100'],'UTR':['UTR Pro Men','UTR Pro Women']}
colors={'Grand Slam':'#b45309','ATP 1000':'#2563eb','ATP 500':'#0284c7','ATP 250':'#0f766e','WTA 1000':'#9333ea','WTA 500':'#be185d','WTA 250':'#a21caf','Team event':'#4d7c0f','ATP Finals':'#b91c1c','WTA Finals':'#b91c1c'}
def load(file):
 df=pd.read_csv(file,dtype=str).fillna('')
 if not set(cols)<=set(df):raise ValueError('Missing required CSV columns: '+', '.join(set(cols)-set(df)))
 for c in ['start','end']:df[c]=pd.to_datetime(df[c],format='%Y-%m-%d',errors='raise')
 if (df.end<df.start).any():raise ValueError('End date precedes start date')
 return df[cols]
df=load(ROOT/'tennis_2027.csv')
with st.sidebar:
 st.header('Filters')
 upload=st.file_uploader('Add tournament CSV',type='csv')
 if upload:
  try:df=pd.concat([df,load(upload)],ignore_index=True).drop_duplicates(['sport','tour','category','name','start','phase'],keep='last')
  except Exception as e:st.error(str(e))
 sports=st.multiselect('Sport',sorted(df.sport.unique()),default=['Tennis'])
 tours=st.multiselect('Tour',sorted(set(df.tour)|set(extra)),default=['ATP','WTA','Joint'])
 cats=sorted(set(df.category)|{c for cs in extra.values() for c in cs})
 selected=st.multiselect('Category (empty = all)',cats)
 search=st.text_input('Tournament search')
 published=st.checkbox('Published windows only')
 view=st.radio('View',['Monthly','Weekly','Daily','Yearly','List'])
 day=st.date_input('Go to date',date(2027,1,1),min_value=date(2027,1,1),max_value=date(2027,12,31))
filtered=df[df.sport.isin(sports)&df.tour.isin(tours)].copy()
if selected:filtered=filtered[filtered.category.isin(selected)]
if search:filtered=filtered[filtered.name.str.contains(search,case=False,regex=False)]
if published:filtered=filtered[filtered.status.eq('Published window')]
st.warning('Initial dataset: main tours and selected team events. Most end dates are estimated; lower tours are not yet populated. Qualifying dates are not inferred. Empty dates do not establish that no tennis is scheduled.')
st.caption(f'{len(filtered)} matching tournament records · dates inclusive · snapshot 15 December 2026')
def active(a,b):return filtered[(filtered.start<=pd.Timestamp(b))&(filtered.end>=pd.Timestamp(a))].sort_values(['start','category','name'])
def daily(a,b):
 for i in range((b-a).days+1):
  dt=a+timedelta(days=i); st.markdown('**'+dt.strftime('%A, %d %B')+'**')
  subset=active(dt,dt)
  if subset.empty:st.caption('No matching records')
  for r in subset.itertuples():st.markdown(f':{ "blue" if r.tour=="ATP" else "violet" if r.tour=="WTA" else "orange" }[{r.name} ({r.category})]'+(' · estimated/provisional' if r.status!='Published window' else ''))
if view in ['Monthly','Weekly']:
 events=[dict(title=f'{r.name} ({r.category})'+(' *' if r.status!='Published window' else ''),start=r.start.date().isoformat(),end=(r.end+pd.Timedelta(days=1)).date().isoformat(),allDay=True,backgroundColor=colors.get(r.category,'#64748b'),borderColor=colors.get(r.category,'#64748b'),extendedProps={'status':r.status,'source':r.source,'phase':r.phase}) for r in filtered.itertuples()]
 result=calendar(events=events,options={'initialView':'dayGridMonth' if view=='Monthly' else 'dayGridWeek','initialDate':day.isoformat(),'firstDay':1,'height':'auto','headerToolbar':{'left':'prev,next today','center':'title','right':'dayGridMonth,dayGridWeek'},'dayMaxEvents':False},key=f'{view}-{day}')
 if result.get('eventClick'):
  e=result['eventClick']['event'];st.write(e.get('title'));st.write(e.get('extendedProps',{}))
 if view=='Weekly':
  monday=day-timedelta(days=day.weekday());st.subheader('Daily breakdown for selected week');daily(monday,monday+timedelta(days=6))
elif view=='Daily':daily(day,day)
elif view=='Yearly':
 for m in range(1,13):
  a=date(2027,m,1);b=date(2027,m,cal.monthrange(2027,m)[1]);sub=active(a,b)
  with st.expander(f'{a:%B} — {len(sub)} events'):st.dataframe(sub[['name','category','start','end','status']],hide_index=True)
else:st.dataframe(filtered,hide_index=True)
st.download_button('Download filtered CSV',filtered.to_csv(index=False,date_format='%Y-%m-%d'),'sports_calendar_2027.csv','text/csv')
with st.expander('Coverage and official sources'):
 st.write(df.groupby(['tour','category']).size().rename('Records'))
 st.markdown('Lower-tour schedules can be added via CSV. No automatic scraping is enabled. [ATP Challenger](https://www.atptour.com/en/atp-challenger-tour) · [WTA](https://www.wtatennis.com/tournaments) · [ITF](https://www.itftennis.com/en/tournament-calendar/) · [UTR](https://www.utrsports.net/) · [Billie Jean King Cup](https://www.billiejeankingcup.com/)')
 st.download_button('Blank import template',','.join(cols)+'\n','import_template.csv','text/csv')
