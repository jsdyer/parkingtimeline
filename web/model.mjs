// All rule intervals are Montréal civil minutes. The time zone of the device is irrelevant.
const zone = new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Toronto',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
const minute=60_000;
const pad=n=>String(n).padStart(2,'0');
export const wall=t=>zone.format(t).replace(' ','T');
export const clock=m=>pad(Math.floor(m/60))+':'+pad(m%60);
function realTime(stamp) {
  const local=new Date(stamp).toISOString().slice(0,16);
  const found=[4,5].map(h=>stamp+h*3600000).filter(t=>wall(t)===local);
  return found.length===1 ? found[0] : null;
}
export function visit(time,stay,max=1440) {
  const stamp=Date.parse(time+'Z');
  if(!/^20[2-9]\d-\d\d-\d\dT\d\d:\d\d$/.test(time)|| !Number.isFinite(stamp) ||
     new Date(stamp).toISOString().slice(0,16)!==time || !Number.isInteger(stay)||stay<1||stay>max)return {error:'invalid'};
  const start=realTime(stamp), end=realTime(stamp+stay*minute);
  // Reject ambiguous wall times and windows that straddle a DST transition.
  if(start===null||end===null||end-start!==stay*minute)return {error:'dst'};
  return {start,end,stay,stamp};
}
function windows(rule,{stamp,stay}) {
  const intervals=[];
  const offset=(stamp/minute)%1440;
  for(let day=-1;day<=Math.ceil((offset+stay)/1440);day++){
    const base=day*1440-offset;
    const date=new Date(stamp+base*minute);
    const monthDay=(date.getUTCMonth()+1)*100+date.getUTCDate();
    if(!rule.days.includes(String(date.getUTCDay()||7))||(rule.season&&(monthDay<401||monthDay>1201)))continue;
    for(const [a,b] of rule.hours) {
      const from=Math.max(base+a,0);
      const to=Math.min(base+(b<=a?1440:0)+b,stay);
      if (to>from)intervals.push([from,to]);
    }
  }
  return intervals;
}
export const arrows={0:'none',2:'left',3:'right',8:'both'};
export function evaluate(signs,visit,side,permit,temporary,confirmed) {
  if(visit.error)return {error:visit.error};
  const rows=signs.map(s=>{
    const {rule,direction}=s;
    if(!rule||!['left','right','both','none'].includes(direction))return {...s,status:'unknown',intervals:[]};
    const opposite=['left','right'].includes(direction)&&direction!==side;
    if(opposite)return {...s,status:'opposite',intervals:[]};
    const intervals=windows(rule,visit);
    const status=rule.kind==='permit' && permit?'permit':intervals.length?'active':'outside';
    return {...s,status,intervals};
  });
  const timeline=rows.flatMap((r,i)=>r.status==='active'?r.intervals.map(([a,b])=>({a,b,i})):[]).sort((x,y)=>x.a-y.a);
  const blockers=rows.some(r=>r.status==='unknown') || rows.every(r=>r.status==='opposite');
  const review=temporary?'temporary':blockers?'unknown':!confirmed?'pending':'checked';
  return {rows,review,first:timeline[0]?.a,spans:timeline};
}
export function searchForm(value) {
  return String(value).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
    .replace(/[^a-z0-9]+/g,' ').trim();
}
export function makeIndex({poles,names}) {
  return poles.map(p=>({p,key:searchForm([p[0],names[p[3]]?.[0],names[p[4]]?.[0],...p[5].map(x=>x[0])].join(' '))}));
}
export function find(index,query) {
  const terms=searchForm(query).split(' ');
  const exact=index.find(({p})=>String(p[0])===query.trim());
  if(exact)return [exact.p];
  if(query.includes('-')){
    const code=query.toUpperCase().trim();
    const rows=index.filter(({p})=>p[5].some(([c])=>c===code));
    if(rows.length)return rows.map(({p})=>p);
  }
  return index.filter(x=>terms.every(t=>x.key.includes(t))).map(x=>x.p);
}
// A local reading is only a search aid. It never controls an interval or an arrow.
export function photoCodes(raw,codes) {
  const normalize=s=>searchForm(s).replace(/\b(?:lundi|lun)\b/g,'lun').replace(/\b(?:mardi|mar)\b/g,'mar')
      .replace(/\b(?:mercredi|mer)\b/g,'mer').replace(/\b(?:jeudi|jeu)\b/g,'jeu')
      .replace(/\b(?:vendredi|ven)\b/g,'ven').replace(/\b0(?=\d)/g,'').replace(/\s/g,'');
  const input=normalize(raw.replace(/(\d)\s*[:Hh]\s*00\b/g,'$1h'));
  if(input.length<4)return [];
  return Object.entries(codes).flatMap(([code,{label}])=>{
    const schedule=normalize(label.substring(3));
    const hours=schedule.match(/\d+h\d{0,2}?(?=\d{1,2}h)\d{1,2}h\d{0,2}/)?.[0];
    const full=schedule.length>=5 && input.includes(schedule);
    const score=full?4:input.length>=5 && schedule.includes(input)?3:hours && input.includes(hours)?2:0;
    return score?[[code,score]]:[];
  }).sort((a,b)=>b[1]-a[1]).map(([code])=>code);
}
function icsDate(t){return new Date(t).toISOString().replace(/[-:]/g,'').replace('.000','')}
export function reminder(visit,decision,lead,now,fr) {
  if(decision.review!=='checked'|| !decision.first || !Number.isInteger(lead)|| lead<=0)return null;
  const t=visit.start+decision.first*minute;
  if(t-lead*minute<=now)return null;
  const summary=fr?'Revoir les panneaux de stationnement':'Check the posted parking signs';
  return ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//CoolCode//Parking Timeline//EN','BEGIN:VEVENT',
    'UID:'+t+'-parkingtimeline@coolcode.ca','DTSTAMP:'+icsDate(Math.floor(now/1000)*1000),
    'DTSTART:'+icsDate(t),'DTEND:'+icsDate(t+5*minute),'SUMMARY:'+summary,
    'BEGIN:VALARM','ACTION:DISPLAY','DESCRIPTION:'+summary,'TRIGGER:-PT'+lead+'M',
    'END:VALARM','END:VEVENT','END:VCALENDAR',''].join('\r\n');
}
